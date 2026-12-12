# Northwind 員工端（後端 FastAPI＋前端 Vue）

員工登入後查看所轄區域與承辦訂單、檢視訂單明細與物流歷程，並於庫存不足時向供應商發出補貨通知。
資料庫以 Neon 為主、本地 SQLite 為備援。API 規格見 [`02_api_doc.md`](../02_api_doc.md) 的「E. 員工端 API」。

## 架構

```
瀏覽器 ── employee.html（Vue 3＋Vue Router＋Bootstrap，05_frontend/src/employee）
   │  REST / JSON + JWT（/api/employee/...）
   ▼
FastAPI＋Uvicorn（06_backend/app）
   ├─ routers/     auth・me・orders・health（8 支 API）
   ├─ services.py  跨表 JOIN、金額與缺貨數量計算
   ├─ db/router.py DB Router：健康檢查，Neon 斷線自動切換 SQLite
   └─ db/sync.py   APScheduler 每小時 Neon → SQLite 全量同步（並回寫斷線期間的補貨通知）
   │
   ├─ Neon PostgreSQL（主）：16 張資料表
   └─ data/northwind_backup.db（SQLite 備援）
```

| 目錄 | 內容 |
| :--- | :--- |
| `03_db_seed_and_rules/northwind.sql` | Northwind 原始 14 張表與資料 |
| `03_db_seed_and_rules/employee_schema.sql` | 員工端新增：`employee_accounts`、`restock_notifications` |
| `06_backend/app/` | FastAPI 後端 |
| `06_backend/tests/` | API 自動化測試（純 SQLite，不連 Neon） |
| `05_frontend/employee.html`、`05_frontend/src/employee/` | 員工端前端（與顧客端 `index.html` 分開的獨立頁面） |

## 環境需求

- Python 3.10 以上（開發時用 3.14）
- Node.js 22.18 以上或 24.12 以上

## 安裝與啟動

### 1. 後端

```bash
cd 06_backend
python -m venv .venv
# Windows：.venv\Scripts\activate   macOS / Linux / Codespaces：source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # 填入 DATABASE_URL（Neon 連線字串）與 JWT_SECRET
python -m app.init_db --sync   # 建立員工端資料表（可重複執行）並同步一次到 SQLite
uvicorn app.main:app --reload --port 8000
```

Swagger 文件：<http://127.0.0.1:8000/api/employee/docs>

### 2. 前端

```bash
cd 05_frontend
npm install
npm run dev
```

員工端：<http://localhost:5173/employee.html>（開發時 `/api` 會由 Vite proxy 轉到 `127.0.0.1:8000`）

## 測試帳號

所有員工首次登入的密碼都是**生日（YYYYMMDD）**，登入後會被要求改密碼。

| 員工編號 | 姓名 | 首次登入密碼 | 有缺貨的未出貨訂單 |
| :---: | :--- | :---: | :---: |
| 1 | Nancy Davolio | 19481208 | 2 |
| 2 | Andrew Fuller | 19520219 | 2 |
| 3 | Janet Leverling | 19630830 | 0 |
| 4 | Margaret Peacock | 19370919 | 3 |
| 5 | Steven Buchanan | 19550304 | 0 |
| 6 | Michael Suyama | 19630702 | 1 |
| 7 | Robert King | 19600529 | 1 |
| 8 | Laura Callahan | 19580109 | 1 |
| 9 | Anne Dodsworth | 19660127 | 1 |

## 測試

### A. 自動化測試（不需要 Neon）

```bash
cd 06_backend
python -m pytest -v
```

共 13 個測試，涵蓋：首次登入強制改密碼、錯 5 次鎖定、新密碼不可為生日、未帶 token 回 401、
轄區分組、訂單篩選與分頁、缺貨數量計算、不能看別人的訂單、補貨通知（含重複發送與已出貨訂單）、健康檢查。

### B. 手動測試：網頁操作（建議用員工 4 Margaret）

1. 開 <http://localhost:5173/employee.html>，輸入 `4`／`19370919` 登入 → 應被導到「變更密碼」。
2. 新密碼輸入 `1937-09-19` → 應顯示「新密碼不可與生日相同」；改輸入如 `Margaret@2026` → 進入首頁。
3. 首頁左側應顯示轄區（依區域分組），上方四張統計卡；點「缺貨待補」只剩有缺貨的訂單（紅底）。
4. 點一筆缺貨訂單 → 看到客戶、物流商、物流歷程；明細中缺貨商品紅底並標出缺貨數量。
5. 勾選缺貨商品按「通知供應商補貨」→ 出現成功訊息，該列變成「已通知」。再進「補貨紀錄」應看到這筆通知（含客戶名稱、電話、地址）。
6. 右上角綠色徽章應顯示「資料庫：Neon」；登出後用錯誤密碼登入 5 次 → 第 5 次顯示帳號鎖定。

### C. 手動測試：Swagger

在 `/api/employee/docs` 依序呼叫 `POST /auth/login` → 複製 `access_token` → 按右上角 **Authorize** 貼上 →
`PUT /auth/password` → 其餘 API 即可直接試打。

### D. 備援切換測試（Neon → SQLite）

```bash
cd 06_backend
# 用一個連不上的 DATABASE_URL 啟動第二個後端，模擬 Neon 斷線（環境變數優先於 .env）
DATABASE_URL="postgresql://u:p@127.0.0.1:1/x" ENABLE_SCHEDULER=false uvicorn app.main:app --port 8001
# PowerShell：$env:DATABASE_URL="postgresql://u:p@127.0.0.1:1/x"; $env:ENABLE_SCHEDULER="false"; uvicorn app.main:app --port 8001
```

- `GET http://127.0.0.1:8001/api/employee/health` → `status: "degraded"`、`active_database: "sqlite"`。
- 仍可登入、查訂單；發出的補貨通知 `sync_status` 為 `pending`；變更密碼會回 `503`（避免下次同步時被覆蓋）。
- 關掉 8001 後，回到正常的後端執行 `python -c "from app.config import get_settings as g; from app.db.router import DBRouter as R; from app.db.sync import sync_now; s=g(); print(sync_now(R(s.database_url, s.sqlite_path)))"`，
  結果中的 `pushed_notifications` 為回寫到 Neon 的筆數。

### 重設測試資料

測完想讓所有員工回到「首次用生日登入」的狀態，在 Neon SQL Editor 執行：

```sql
TRUNCATE restock_notifications RESTART IDENTITY;
DELETE FROM employee_accounts;
```

## 部署（計畫書圖三）

1. `cd 05_frontend && npm run build`，把 `dist/` 放到 Nginx 網站目錄。
2. 後端用 `uvicorn app.main:app --host 127.0.0.1 --port 8000` 常駐執行。
3. Nginx 設定參考 [`deploy/nginx.conf`](deploy/nginx.conf)：靜態檔由 Nginx 提供，`/api/` 轉給 Uvicorn。

## 設計說明

- **帳號**：`employee_accounts` 不需預先建立，員工第一次登入時以生日自動建立（bcrypt 雜湊）。
- **JWT**：HS256，預設 60 分鐘到期；前端存在 localStorage，到期或收到 401 會導回登入頁。
- **權限**：所有訂單相關 API 都會檢查 `orders.employee_id` 是否為本人。
- **備援模式的限制**：可讀取與發送補貨通知；暫停變更密碼。登入失敗次數只記在 SQLite，下次同步時會以 Neon 為準。
- **補貨通知**：目前寫入 `restock_notifications` 作為通知紀錄，尚未串接 Email／簡訊實際寄給供應商。

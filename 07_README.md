# 07_README.md — Northwind B2B 批發採購與員工營運管理系統部署手冊

本系統整合 **Northwind B2B 企業批發採購前台（顧客端）** 與 **員工營運管理後台（員工端）**，採用前後端分離架構，以雲端 **Neon PostgreSQL** 為主資料庫，並搭配 **SQLite WAL** 本機自動備援機制。

---

## 1. 專案目錄結構

```text
2026-SoftEng-northwind/
├── 01_系統與資料庫設計規格書.pdf      # WBS、系統三層架構、17 表 ERD 與 3NF 規格
├── 02_api_doc.md                     # 顧客端（5 支）與員工端（12 支）RESTful API 規格
├── 03_db_seed_and_rules/             # 資料庫初始化與擴充腳本
│   ├── northwind.sql                 # Northwind 原始 14 表與測試資料
│   ├── employee_schema.sql           # 員工帳號與補貨通知表
│   ├── b2b_schema.sql                # B2B 擴充欄位、統編唯一索引、台灣 22 縣市與物流商
│   └── stock_schema.sql              # 下單扣庫存與供應商叫貨單
├── 04_查詢優化與安全防禦驗證報告.pdf   # B-Tree 索引 EXPLAIN 對比與安全攔截測試
├── 04_backend/                       # 顧客端後端（Node.js + Express，Port 3001）
├── 05_frontend/                      # 多頁前端（Vue 3 + Vite 8，Port 5173）
│   ├── index.html                    # 顧客端 B2B 採購前台
│   └── employee.html                 # 員工端營運管理後台
├── 06_backend/                       # 員工端後端（Python + FastAPI，Port 8000）
├── 07_README.md                      # 本部署手冊、測試帳密、團隊分工與 Git 截圖
├── 08_期末成果發表簡報.pdf            # 期末簡報（10 頁，另附 08_期末成果發表簡報.pptx）
├── 09_成果發表與Demo逐字稿.md         # 成果發表與實機 Live Demo 完整逐字稿
└── docs/images/                      # GitHub Commit 與 Contributors 協作截圖
```

---

## 2. 開發與執行環境版本

| 元件 | 建議／開發環境版本 | 備註 |
| :--- | :--- | :--- |
| **Node.js** | `22.18+` 或 `24.12+` | 驅動 `04_backend`（Express）與 `05_frontend`（Vite 8） |
| **Python** | `3.10+`（亦實測相容 `3.9.6`） | 驅動 `06_backend`（FastAPI / SQLAlchemy / PyJWT / bcrypt） |
| **前端框架** | Vue `3.5.42` + Vite `8.x` + Vue Router `5.x` + Bootstrap `5.3` | 多頁打包支援顧客端與員工端 |
| **主資料庫** | Neon Cloud PostgreSQL（PostgreSQL 16/18 相容） | 需啟用 SSL 連線 |
| **備援資料庫** | SQLite 3（WAL 模式） | 由 `06_backend` 自動建立與每小時同步 |

---

## 3. 資料庫初始化步驟

於 Neon SQL Editor（或 `psql`）依序執行 `03_db_seed_and_rules/` 下的 SQL 腳本：

1. `northwind.sql`（建立 Northwind 原始 14 張資料表與範例資料）
2. `employee_schema.sql`（建立 `employee_accounts`、`restock_notifications` 與索引）
3. `b2b_schema.sql`（擴充 B2B 欄位、`customers.tax_id` 唯一索引、新增台灣 22 縣市與負責員工對應）
4. `stock_schema.sql`（建立 `supply_requests` 與庫存扣減欄位）

亦可透過後端指令完成員工資料表建置與初次 SQLite 備援同步：

```bash
cd 06_backend
python3 -m app.init_db --sync
```

---

## 4. 環境變數設定與啟動指令

> ⚠️ **資安提醒**：請勿將包含真實資料庫密碼或 `JWT_SECRET` 的 `.env` 檔提交至 Git 或打包進繳交壓縮檔；請由各目錄內的 `.env.example` 複製後填寫。

### 步驟一：啟動顧客端後端（`04_backend`，Port `3001`）

```bash
cd 04_backend
cp .env.example .env      # 填入 DATABASE_URL（Neon 連線字串）與 PORT=3001
npm install
npm start                 # 啟動於 http://localhost:3001
```

健康檢查：`GET http://localhost:3001/api/health`

### 步驟二：啟動員工端後端（`06_backend`，Port `8000`）

```bash
cd 06_backend
python3 -m venv .venv
source .venv/bin/activate # Windows：.venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env      # 填入 DATABASE_URL 與 JWT_SECRET（可用 secrets.token_urlsafe(32) 產生）
python3 -m app.init_db --sync
python3 -m uvicorn app.main:app --reload --port 8000
```

* 健康檢查：`GET http://127.0.0.1:8000/api/employee/health`
* Swagger 互動文件：`http://127.0.0.1:8000/api/employee/docs`
* 執行自動化測試（純 SQLite，不需連 Neon）：
  ```bash
  cd 06_backend
  python3 -m pytest -v
  ```

### 步驟三：啟動前端開發伺服器（`05_frontend`，Port `5173`）

```bash
cd 05_frontend
npm install
npm run dev               # 啟動於 http://localhost:5173
```

* 顧客端 API 位置設定於 `05_frontend/src/api/client.js`（預設走相對路徑 `/api`，開發時由 `05_frontend/vite.config.js` 的 Proxy 自動轉發至 `http://127.0.0.1:3001`；亦可用環境變數 `VITE_API_BASE_URL` 覆寫）。
* 員工端 API 位置設定於 `05_frontend/src/employee/api.js`（預設 `/api/employee`，開發時由 `05_frontend/vite.config.js` 的 Proxy 自動轉發至 `http://127.0.0.1:8000`；正式部署可依 `06_backend/deploy/nginx.conf` 由 Nginx 轉發）。
* 若需透過 `ngrok` 對外提供遠端連線，因兩個後端皆已由 Vite Proxy 統一分流，僅需暴露前端單一通道：`ngrok http 5173`。

---

## 5. 系統存取網址與預設測試帳密

### 公開／本機測試網址

| 系統入口 | 本機開發網址 | 遠端展示存取方式（`ngrok http 5173`） |
| :--- | :--- | :--- |
| **顧客端 B2B 批發前台** | `http://localhost:5173/` | `https://<ngrok-domain>/` |
| **員工端營運管理後台** | `http://localhost:5173/employee.html` | `https://<ngrok-domain>/employee.html` |
| **員工端 Swagger API 文件** | `http://127.0.0.1:8000/api/employee/docs` | `https://<ngrok-domain>/api/employee/docs` |

> 顧客端右上角導覽列設有 **Employee Portal** 按鈕，可直接一鍵切換至員工端後台。

### A. 顧客端測試帳號（Email OTP 企業登入）

* **既有企業帳號預設值**：
  * 企業 Email：`buyer@northwind-dining.com.tw`
  * 演示驗證碼（OTP）：點選「Send 6-Digit Sign-In Code」後自動帶入 `842910`
  * 預設統編與公司：`24581930`（Northwind Dining Group Co., Ltd.）
* **未登入狀態**：歷史訂單頁面受登入保護而隱藏，登入後即可瀏覽訂單紀錄與一鍵重購。

### B. 員工端測試帳號（首次登入密碼為生日 `YYYYMMDD`）

首次登入後系統會強制導向「變更密碼」頁（新密碼至少 8 碼且不可與生日相同）；連續輸錯 5 次將鎖定 15 分鐘。

| 員工編號 | 姓名 | 首次登入密碼 | 負責台灣轄區範例 |
| :---: | :--- | :---: | :--- |
| `1` | Nancy Davolio | `19481208` | 花蓮縣 |
| `2` | Andrew Fuller | `19520219` | 台東縣 |
| `3` | Janet Leverling | `19630830` | 嘉義市／嘉義縣／台南市／高雄市／屏東縣 |
| `4` | Margaret Peacock | `19370919` | 澎湖縣（建議用於測試缺貨補貨流程） |
| `5` | Steven Buchanan | `19550304` | 金門縣／連江縣 |
| `6` | Michael Suyama | `19630702` | 苗栗縣／台中市／南投縣 |
| `7` | Robert King | `19600529` | 彰化縣／雲林縣 |
| `8` | Laura Callahan | `19580109` | 台北市／基隆市／宜蘭縣 |
| `9` | Anne Dodsworth | `19660127` | 新北市／桃園市／新竹市／新竹縣 |

---

## 6. 團隊分工與 Git 版本控制協作紀錄

### 團隊分工表

| 組員姓名（GitHub 帳號） | 主要負責模組與貢獻項目 | 分工比例 |
| :--- | :--- | :---: |
| **劉于琳** (`yulin021009-png`) | **顧客端全端負責（前端・後端・資料庫）**：B2B 批發採購前台（目錄／購物車／結帳／歷史訂單登入保護／員工後台入口）、`04_backend` Express API、顧客端 B2B 資料庫設計與串接、期末交付文件彙整 | `50%` |
| **劉俊廷** (`NADPH39`) | **員工端全端負責（前端・後端・資料庫）**：員工端管理後台（Vue 3 轄區／訂單／缺貨補貨／供應商叫貨）、`06_backend` FastAPI、JWT＋bcrypt 認證、員工端資料庫設計、Neon→SQLite 自動備援與 `pytest` 自動化測試 | `50%` |

### Git Commit 歷史協作紀錄摘要（截至 2026-12-15）

* GitHub 儲存庫：https://github.com/yulin021009-png/2026-SoftEng-northwind
* 團隊總計跨 `main`、`northwind_employee_side`、`feat/frontend-b2b-checkout`、`feat/catalog-stock` 四個分支完成 **35 筆 Commit** 與 **4 次 Pull Request 審查合併**：
  * `PR #1`（`40f4886`）：合併 `northwind_employee_side`（員工端 FastAPI＋Vue＋Neon/SQLite 備援系統）
  * `PR #2`（`f45745a`）：合併 `feat/frontend-b2b-checkout`（B2B 企業結帳、台灣縣市派單與 `b2b_schema.sql`）
  * `PR #3`（`b8e65a1`）：合併 `feat/catalog-stock`（下單 `FOR UPDATE` 扣庫存、低庫存自動叫貨與到貨補貨）
  * `PR #4`（`523155a`）：合併 `feat/frontend-b2b-checkout`（未登入隱藏歷史訂單、員工後台入口、Vite Proxy 與期末交付文件）
  * `cb549b7`：`feat: wire B2B shipper/required_date and polish final slides & demo script`

#### GitHub Commit 歷史紀錄截圖（`main` 分支）

![GitHub Commit 歷史紀錄](docs/images/git_commits.png)

#### GitHub Insights → Contributors 協作統計截圖

![GitHub Contributors 協作統計](docs/images/git_contributors.png)

---

## 7. 交付打包與資安合規檢核

本專案透過 `git archive` 依 `.gitignore` 規則產出乾淨壓縮檔（`第一組_Northwind_期末專案.zip`，`< 50MB`），已完成以下清理與資安檢查：

- [x] 已排除 `04_backend/node_modules/` 與 `05_frontend/node_modules/`
- [x] 已排除 `05_frontend/dist/`
- [x] 已排除 `06_backend/.venv/`、`__pycache__/`、`.pytest_cache/` 與 `06_backend/data/`
- [x] 已排除真實 `04_backend/.env` 與 `06_backend/.env`（僅保留 `.env.example` 設定範本）

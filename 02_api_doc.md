<img width="631" height="452" alt="image" src="https://github.com/user-attachments/assets/a58b35e3-0409-4d12-b35c-7aee2d8d7ab3" />

     
# 02_api_doc.md 

## 目錄
0. [資料庫 API 端點（Neon Data API）](#0-資料庫-api-端點neon-data-api)
E. [員工端 API（FastAPI，已實作）](#e-員工端-apifastapi已實作)
1. [RESTful 端點與認證標頭（範本）](#1-restful-端點與認證標頭範本)
2. [GraphQL Schema / 雲端函式說明（範本）](#2-graphql-schema--雲端函式說明範本)
3. [Request Payload 與狀態碼 JSON 範例（範本）](#3-request-payload-與狀態碼-json-範例範本)

---

## 0. 資料庫 API 端點（Neon Data API）

Northwind 資料庫託管於 Neon（PostgreSQL 18），`public` schema 共 16 張資料表：Northwind 原始 14 張（`03_db_seed_and_rules/northwind.sql`）＋員工端新增的 `employee_accounts`、`restock_notifications`（`03_db_seed_and_rules/employee_schema.sql`）。

> 員工端後端（FastAPI）依計畫書架構以 PostgreSQL 連線字串直接連線 Neon，**不經過** Data API；Data API 為前端直連資料庫的另一種途徑，保留供參考。

* **Base URL**：
  ```
  https://ep-noisy-darkness-bdvdqcmz.apirest.c-8.us-east-2.aws.neon.tech/northwind/rest/v1
  ```
* **協定**：PostgREST 相容的 RESTful API，每張資料表對應一個端點，例如 `GET {Base URL}/products`。
* **認證標頭**：所有請求皆須附上 JWT，未附 token 會回傳 `401`。
  ```http
  Authorization: Bearer <JWT>
  ```
* **查詢範例**：
  ```http
  GET {Base URL}/products?discontinued=eq.0&order=unit_price.desc
  GET {Base URL}/orders?employee_id=eq.5&select=order_id,order_date,customers(company_name)
  ```
* **命名慣例**：資料表與欄位皆為 snake_case（如 `order_details`、`product_id`）。
* ⚠️ 資料庫連線字串（含帳號密碼）請勿寫入 repo，請放在 `.env` 並由 `.gitignore` 排除。

---

## E. 員工端 API（FastAPI，已實作）

* **Base URL**：`/api/employee`（開發時為 `http://127.0.0.1:8000/api/employee`；加上前綴是為了與顧客端的 `/api/me/...` 區隔）
* **互動式文件（Swagger）**：`http://127.0.0.1:8000/api/employee/docs`
* **認證**：除 `POST /auth/login` 與 `GET /health` 外，皆須附上登入取得的 JWT：
  ```http
  Authorization: Bearer <access_token>
  ```
* 首次登入（`must_change_password: true`）時，除 `PUT /auth/password` 外其他端點一律回 `403`。

| 方法 | 端點 | 功能說明 |
| :--- | :--- | :--- |
| `POST` | `/auth/login` | 員工登入（employee_id＋密碼），回傳 JWT。首次登入密碼為生日 `YYYYMMDD`；連續錯 5 次鎖定 15 分鐘 |
| `PUT` | `/auth/password` | 變更密碼（首次登入強制；至少 8 字元、不可與生日相同） |
| `GET` | `/me/territories` | 查詢我管轄的轄區，依所屬區域分組 |
| `GET` | `/me/orders` | 查詢我承辦的訂單（`status`=all/pending/shipped、`shortage_only`、`page`、`page_size`），每筆附 `has_shortage` |
| `GET` | `/orders/{order_id}` | 核心：訂單明細＋客戶＋物流商＋物流歷程＋商品庫存與缺貨數量 |
| `POST` | `/orders/{order_id}/restock-notifications` | 核心：對缺貨商品發送補貨通知（附客戶名稱、電話、地址） |
| `GET` | `/restock-notifications` | 查詢我發出的補貨通知紀錄（可用 `order_id` 篩選） |
| `GET` | `/stock` | 商品庫存、叫貨箱數與未到貨的叫貨單（停售商品只列出叫貨中的） |
| `PUT` | `/stock/{product_id}` | 設定叫貨箱數，`{ "restock_qty": 20 }`（1～1000） |
| `POST` | `/stock/{product_id}/supply-requests` | 對低庫存商品手動叫貨（庫存足夠或已叫貨未到回 `409`） |
| `POST` | `/supply-requests/{request_id}/receive` | 到貨入庫，並依訂單先後補給等貨中的訂單 |
| `GET` | `/health` | Neon／SQLite 連線狀態與最後同步時間 |

**缺貨定義**：訂單尚未出貨（`shipped_date` 為 NULL），且明細的訂購數量 `quantity` 大於商品庫存 `units_in_stock`；缺貨數量 = `quantity − units_in_stock`。
B2B 訂單下單時即扣庫存，改以 `allocated_qty`（已配貨數量）計算：缺貨數量 = `quantity − allocated_qty`。

**自動叫貨**：B2B 下單後庫存低於 5 箱，且該商品沒有未到貨的叫貨單時，自動建立 `supply_requests`，數量為商品的 `restock_qty`。需先執行 `03_db_seed_and_rules/stock_schema.sql`。

### E-1. `POST /auth/login`

```json
// Request
{ "employee_id": 1, "password": "19481208" }

// 200 OK
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_at": "2026-12-11T14:41:55+00:00",
  "must_change_password": true,
  "employee": { "employee_id": 1, "first_name": "Nancy", "last_name": "Davolio", "title": "Sales Representative" }
}
```

| 狀態碼 | 情境 | 範例 `detail` |
| :--- | :--- | :--- |
| `401` | 員工編號或密碼錯誤 | `員工編號或密碼錯誤（再錯 4 次將鎖定帳號）` |
| `423` | 帳號鎖定中 | `帳號已鎖定，請於 15 分鐘後再試` |

### E-2. `PUT /auth/password`

```json
// Request
{ "old_password": "19481208", "new_password": "Nancy@2026" }
// 200 OK
{ "message": "密碼已更新", "must_change_password": false }
```
`400`：目前密碼錯誤／新密碼與生日相同／與舊密碼相同；`503`：備援模式下暫停變更密碼。

### E-3. `GET /me/orders?status=pending&shortage_only=true&page=1&page_size=20`

```json
{
  "items": [
    {
      "order_id": 11058, "order_date": "1998-04-29", "required_date": "1998-05-27", "shipped_date": null,
      "status": "pending", "customer_id": "BLAUS", "customer_name": "Blauer See Delikatessen",
      "shipper_name": "Federal Shipping", "item_count": 3, "subtotal": 858.0, "freight": 31.14,
      "total": 889.14, "shortage_count": 1, "has_shortage": true
    }
  ],
  "page": 1, "page_size": 20, "total": 1, "total_pages": 1,
  "summary": { "all": 43, "pending": 1, "shipped": 42, "shortage": 1 }
}
```

### E-4. `GET /orders/{order_id}`

```json
{
  "order_id": 11058, "status": "pending", "has_shortage": true, "is_late": false,
  "order_date": "1998-04-29", "required_date": "1998-05-27", "shipped_date": null,
  "customer": { "customer_id": "BLAUS", "company_name": "Blauer See Delikatessen", "contact_name": "Hanna Moos",
                "phone": "0621-08460", "address": "Forsterstr. 57, Mannheim, 68306, Germany" },
  "shipper": { "shipper_id": 3, "company_name": "Federal Shipping", "phone": "(503) 555-9931" },
  "shipping": { "ship_name": "Blauer See Delikatessen", "address": "Forsterstr. 57", "city": "Mannheim", "postal_code": "68306", "country": "Germany" },
  "timeline": [
    { "event": "訂單成立", "date": "1998-04-29", "done": true },
    { "event": "等待出貨", "date": null, "done": false },
    { "event": "要求到貨日", "date": "1998-05-27", "done": false }
  ],
  "items": [
    {
      "product_id": 60, "product_name": "Camembert Pierrot", "unit_price": 34.0, "quantity": 21, "discount": 0.0,
      "line_total": 714.0, "units_in_stock": 19, "units_on_order": 0, "reorder_level": 0, "discontinued": false,
      "shortfall_qty": 2, "is_shortage": true, "notified_at": null,
      "supplier": { "supplier_id": 28, "company_name": "Gai pâturage", "contact_name": "Eliane Noz", "phone": "38.76.98.06" }
    }
  ],
  "totals": { "subtotal": 858.0, "freight": 31.14, "total": 889.14 }
}
```
`403`：非本人承辦的訂單；`404`：訂單不存在。

### E-5. `POST /orders/{order_id}/restock-notifications`

```json
// Request（product_ids 可省略 = 通知此訂單所有缺貨且尚未通知的商品）
// quantities 為各商品的叫貨箱數，不可少於所有未出貨訂單的總缺貨量；省略則自動決定
{ "product_ids": [60], "quantities": { "60": 30 } }

// 201 Created
{
  "order_id": 11058,
  "created": [ { "notification_id": 1, "product_id": 60, "product_name": "Camembert Pierrot", "supplier": "Gai pâturage", "shortfall_qty": 2, "supply_qty": 30 } ],
  "skipped": [ { "product_id": 21, "reason": "庫存足夠" } ],
  "database": "neon",
  "sync_status": "synced"
}
```
`409`：訂單已出貨或沒有缺貨商品；`400`：`product_ids` 含不屬於此訂單的商品，或叫貨數量少於總缺貨量。同一訂單同一商品重複發送會列在 `skipped`（`已發送過補貨通知`）。
商品已有未到貨的叫貨單時，會把該叫貨單改為新的數量。
Neon 斷線時只記錄通知、不叫貨（`supply_qty` 為 `null`）；通知會寫入 SQLite，`sync_status` 為 `pending`，Neon 恢復後由同步排程回寫。

### E-6. `GET /health`

```json
{
  "status": "ok",
  "active_database": "neon",
  "neon": { "configured": true, "ok": true, "error": null, "last_check_at": "2026-12-11T13:41:38Z" },
  "sqlite": { "ready": true, "path": "northwind_backup.db", "last_sync_at": "2026-12-11T13:41:27Z" }
}
```
`status`：`ok`（正常）／`degraded`（使用 SQLite 備援）／`down`（兩者皆不可用）。

---

## 1. RESTful 端點與認證標頭（範本）

> ⚠️ 以下為結構範本，實際開發完成後請依真實路由替換。

| 模組 | HTTP Method | 端點路徑 | 認證標頭 | 功能說明 |
| :--- | :--- | :--- | :--- | :--- |
| 認證 | `POST` | `/api/v1/auth/login` | 無（或 `Authorization: Bearer <temp_token>`） | 帳號登入與 TOTP 驗證 |
| 商品 | `GET` | `/api/v1/products` | `Authorization: Bearer <token>` | 取得商品列表 |
| 訂單 | `POST` | `/api/v1/orders` | `Authorization: Bearer <token>` | 建立 B2B 採購訂單 |

---

## 2. GraphQL Schema / 雲端函式說明（範本）

---

## 3. Request Payload 與狀態碼 JSON 範例（範本）

> ⚠️ 以下為單一端點標準格式範本，後續新增其他端點時請複製此區塊修改。

### 範例端點：`POST /api/v1/orders`
* **認證標頭**：
  ```http
  Authorization: Bearer <token>
### Request Payload（範本）

```json
{
  "customer_id": "ALFKI",
  "items": [
    {
      "product_id": 1,
      "quantity": 10
    }
  ]
}

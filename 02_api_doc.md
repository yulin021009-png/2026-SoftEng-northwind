<img width="631" height="452" alt="image" src="https://github.com/user-attachments/assets/a58b35e3-0409-4d12-b35c-7aee2d8d7ab3" />

# 02_api_doc.md — Northwind B2B 與員工端 RESTful API 規格書

## 目錄

0. [資料庫與架構總覽（Neon PostgreSQL）](#0-資料庫與架構總覽neon-postgresql)
1. [顧客端 B2B API（Node.js / Express，Port 3001）](#1-顧客端-b2b-apinodejs--expressport-3001)
2. [員工端管理 API（Python / FastAPI，Port 8000）](#2-員工端管理-apipython--fastapiport-8000)
3. [共通狀態碼與錯誤回傳規範](#3-共通狀態碼與錯誤回傳規範)

---

## 0. 資料庫與架構總覽（Neon PostgreSQL）

Northwind 資料庫託管於 **Neon（PostgreSQL）**，`public` schema 共計 **17 張資料表**：

* **Northwind 原始 14 張表**（`03_db_seed_and_rules/northwind.sql`）
* **B2B 顧客端擴充欄位與台灣 22 縣市轄區**（`03_db_seed_and_rules/b2b_schema.sql`）：於 `products` 新增 `sku`、`temp_zone`；於 `orders` 新增 `status`、`po_number`、`payment_method`、`invoice_type`、`grand_total`；於 `customers` 新增唯一索引欄位 `tax_id`
* **員工端新增 2 張表**（`03_db_seed_and_rules/employee_schema.sql`）：`employee_accounts`、`restock_notifications`
* **庫存扣減與叫貨管理擴充**（`03_db_seed_and_rules/stock_schema.sql`）：於 `products` 新增 `restock_qty`、於 `order_details` 新增 `allocated_qty`，並新增 `supply_requests` 資料表

> **前後端分離原則**：前端（Vue 3）不直連資料庫；顧客端請求經由 `04_backend`（Express，Port `3001`），員工端請求經由 `06_backend`（FastAPI，Port `8000`，開發時由 Vite Proxy `/api` 轉發，部署時由 Nginx 反向代理）。所有連線字串與金鑰皆透過 `.env` 注入並由 `.gitignore` 排除。

### 補充：Neon Data API（PostgREST 介面參考）

* **協定**：PostgREST 相容 RESTful API，所有請求須攜帶 `Authorization: Bearer <JWT>`，未帶 Token 一律回傳 `401 Unauthorized`。
* **命名慣例**：資料表與欄位均採 `snake_case`（如 `order_details`、`product_id`）。

---

## 1. 顧客端 B2B API（Node.js / Express，Port 3001）

* **Base URL**：`http://localhost:3001/api`（可由前端環境變數 `VITE_API_BASE_URL` 覆寫）
* **資料格式**：Request 與 Response 皆為 `application/json`
* **CORS**：已於 Express 啟用 `cors()` 跨來源存取設定

| 方法 | 端點 | 功能說明 |
| :--- | :--- | :--- |
| `GET` | `/api/health` | 檢查 Neon 資料庫連線與商品總數 |
| `GET` | `/api/products` | 取得 B2B 批發商品目錄（含即時庫存、溫層、SKU、分類） |
| `GET` | `/api/representatives/{territoryId}` | 依台灣送貨縣市代碼查詢該區負責業務員姓名、職稱與公司分機 |
| `POST` | `/api/orders` | 建立 B2B 採購訂單（自動依縣市派單、悲觀鎖 `FOR UPDATE` 扣庫存、低庫存自動叫貨） |
| `GET` | `/api/orders` | 查詢最近 50 筆採購訂單與其商品明細 |

### 1-1. `GET /api/health`

```json
// 200 OK
{
  "ok": true,
  "dbTime": "2026-12-12T12:00:00.123Z",
  "productCount": 77
}
```

### 1-2. `GET /api/products`

回傳商品清單（依 `product_id` 升冪排序，保留顯示指定停售展示商品，其餘停售商品過濾）。

```json
// 200 OK
{
  "ok": true,
  "data": [
    {
      "id": "NW-PRD-1",
      "productId": 1,
      "sku": "SKU-00001",
      "name": "Chai",
      "category": "Beverages",
      "categoryId": 1,
      "tempZone": "ambient",
      "unitPrice": 18,
      "stock": 39,
      "spec": "10 boxes x 20 bags",
      "discontinued": false
    }
  ]
}
```

### 1-3. `GET /api/representatives/{territoryId}`

依台灣縣市代碼（如 `TW-TPE`、`TW-TXG`、`TW-KHH`）查詢轄區負責業務員；基於隱私僅公開公司分機，不暴露住家電話。

```json
// 200 OK — GET /api/representatives/TW-TPE
{
  "ok": true,
  "data": {
    "name": "Laura Callahan",
    "title": "Inside Sales Coordinator",
    "extension": "2344",
    "county": "Taipei City"
  }
}

// 404 Not Found
{
  "ok": false,
  "error": "No representative found for this county."
}
```

### 1-4. `POST /api/orders`

建立 B2B 採購單，交易內具備以下防呆與併發控制機制：

1. **欄位驗證**：檢查買方資訊、8 碼統一編號格式（`/^\d{8}$/`）、非空商品清單、合法台灣縣市代碼，並阻擋已停售商品下單。
2. **交易與併發鎖定**：
   * 使用 `BEGIN` 開啟資料庫交易，搭配 `pg_advisory_xact_lock(hashtext('b2b_create_order'))` 確保並發下單時 `order_id` 與新客戶編號（`T0001` 起）不重複。
   * 商品依 `product_id` 排序後逐筆執行 `SELECT ... FROM products WHERE product_id = $1 FOR UPDATE` 悲觀行鎖，避免死鎖並防止高併發超賣；若超出庫存訂購超過 10 箱上限則回傳 `400` 並 `ROLLBACK`。
3. **自動派單與自動叫貨**：依 `territoryId` 寫入 `orders.employee_id` 對應負責業務員；若扣庫存後低於 5 箱，自動建立 `supply_requests` 叫貨單。

```json
// Request Header
// Content-Type: application/json

// Request Body
{
  "companyName": "Northwind Dining Group Co., Ltd.",
  "taxId": "24581930",
  "contactName": "Lin Procurement",
  "phone": "02-2700-8899",
  "territoryId": "TW-TPE",
  "address": "7F, No. 188, Sec. 4, Xinyi Rd., Da'an Dist., Taipei City",
  "poNumber": "PO-2026-001",
  "shippingTitle": "Ambient Commercial Freight (HCT Logistics)",
  "shippingFee": 0,
  "paymentMethodId": "gateway-card",
  "paymentTitle": "Third-Party Commercial Payment Gateway (Corporate Card / Online Transfer)",
  "invoiceType": "triplicate",
  "items": [
    {
      "id": "NW-PRD-1",
      "productId": 1,
      "sku": "SKU-00001",
      "name": "Chai",
      "unitPrice": 18,
      "qty": 5
    }
  ],
  "totalBoxes": 5,
  "grandTotal": 95
}

// 201 Created
{
  "ok": true,
  "data": {
    "orderId": 11078,
    "orderNo": "NW-00011078",
    "status": "PENDING_PAYMENT",
    "submittedAt": "12/12/2026, 8:00:00 PM",
    "paidAt": null,
    "companyName": "Northwind Dining Group Co., Ltd.",
    "taxId": "24581930",
    "contactName": "Lin Procurement",
    "phone": "02-2700-8899",
    "address": "7F, No. 188, Sec. 4, Xinyi Rd., Da'an Dist., Taipei City",
    "county": "Taipei City",
    "poNumber": "PO-2026-001",
    "shippingTitle": "Ambient Commercial Freight (HCT Logistics)",
    "shippingFee": 0,
    "paymentMethodId": "gateway-card",
    "paymentTitle": "Third-Party Commercial Payment Gateway (Corporate Card / Online Transfer)",
    "virtualAccount": "808-9527-00011078",
    "bnplCreditLimit": "NT$ 300,000 (Instant Approved Limit)",
    "gatewayTradeNo": "GW0001107888",
    "items": [
      {
        "id": "NW-PRD-1",
        "productId": 1,
        "sku": "SKU-00001",
        "name": "Chai",
        "unitPrice": 18,
        "qty": 5
      }
    ],
    "totalBoxes": 5,
    "grandTotal": 95
  }
}
```

| 狀態碼 | 情境 | 回傳範例 |
| :---: | :--- | :--- |
| `400` | 缺少必填欄位／統編非 8 碼／縣市不支援／含停售商品／超出庫存逾 10 箱 | `{ "ok": false, "error": "Tax ID must be an 8-digit number." }` |
| `500` | 資料庫寫入失敗（已自動 `ROLLBACK`） | `{ "ok": false, "error": "Database error message" }` |

### 1-5. `GET /api/orders`

查詢最近 50 筆訂單，批次撈取對應的 `order_details` 與 `products`（以 `ANY($1::smallint[])` 避免 N+1 查詢）。

```json
// 200 OK
{
  "ok": true,
  "data": [
    {
      "orderId": 11078,
      "orderNo": "NW-00011078",
      "status": "PENDING_PAYMENT",
      "submittedAt": "12/12/2026",
      "companyName": "Northwind Dining Group Co., Ltd.",
      "taxId": "24581930",
      "poNumber": "PO-2026-001",
      "shippingTitle": "Ambient Commercial Freight (HCT Logistics)",
      "paymentMethodId": "gateway-card",
      "paymentTitle": "Third-Party Commercial Payment Gateway (Corporate Card / Online Transfer)",
      "totalBoxes": 5,
      "grandTotal": 95,
      "items": [
        {
          "id": "NW-PRD-1",
          "productId": 1,
          "sku": "SKU-00001",
          "name": "Chai",
          "spec": "10 boxes x 20 bags",
          "tempZone": "ambient",
          "tempLabel": "Ambient",
          "unitPrice": 18,
          "qty": 5
        }
      ]
    }
  ]
}
```

---

## 2. 員工端管理 API（Python / FastAPI，Port 8000）

* **Base URL**：`/api/employee`（本機為 `http://127.0.0.1:8000/api/employee`，前端透過 Vite Proxy `/api` 或 Nginx 轉發）
* **互動式文件（OpenAPI / Swagger UI）**：`http://127.0.0.1:8000/api/employee/docs`
* **認證標頭**：除 `POST /auth/login` 與 `GET /health` 外，皆須附上 JWT Bearer Token；未攜帶或無效一律回傳 `401 Unauthorized`：
  ```http
  Authorization: Bearer <access_token>
  ```
* **首次登入強制變更密碼**：若 `must_change_password: true`，除 `PUT /auth/password` 外，其餘受保護端點皆回傳 `403 Forbidden`。

| 方法 | 端點 | 認證 | 功能說明 |
| :--- | :--- | :---: | :--- |
| `POST` | `/auth/login` | 無 | 員工登入（`employee_id`＋密碼），回傳 JWT。首次登入密碼為生日 `YYYYMMDD`；連續錯 5 次鎖定 15 分鐘 |
| `PUT` | `/auth/password` | Bearer JWT | 變更密碼（首次登入強制；至少 8 字元、不可與生日或舊密碼相同） |
| `GET` | `/me/territories` | Active JWT | 查詢本人管轄的轄區，依所屬區域（Region）分組 |
| `GET` | `/me/orders` | Active JWT | 查詢本人承辦的訂單列表（支援 `status`、`shortage_only`、`page`、`page_size` 分頁篩選），附 `has_shortage` |
| `GET` | `/orders/{order_id}` | Active JWT | 查詢訂單明細＋客戶＋物流商＋物流歷程＋商品庫存與缺貨數量（限本人承辦訂單） |
| `POST` | `/orders/{order_id}/restock-notifications` | Active JWT | 對缺貨商品發送補貨通知（附客戶名稱、電話、地址）並設定叫貨箱數 |
| `GET` | `/restock-notifications` | Active JWT | 查詢本人發出的補貨通知紀錄（可用 `order_id` 篩選） |
| `GET` | `/stock` | Active JWT | 查詢商品庫存、低庫存警示、叫貨箱數與未到貨叫貨單 |
| `PUT` | `/stock/{product_id}` | Active JWT | 設定商品的預設叫貨箱數（`1`～`1000`） |
| `POST` | `/stock/{product_id}/supply-requests` | Active JWT | 對低於門檻（5 箱）的商品手動建立供應商叫貨單 |
| `POST` | `/supply-requests/{request_id}/receive` | Active JWT | 供應商到貨入庫，並依訂單先後優先補給等貨中的未出貨訂單 |
| `GET` | `/health` | 無 | 查詢 Neon 主資料庫與 SQLite 備援資料庫連線狀態與最後同步時間 |

**缺貨定義**：訂單尚未出貨（`shipped_date IS NULL`）時，若為舊訂單（`allocated_qty IS NULL`），缺貨數 = `max(0, quantity − units_in_stock)`；若為已扣庫存的 B2B 訂單，缺貨數 = `max(0, quantity − allocated_qty)`。

### 2-1. `POST /api/employee/auth/login`

```json
// Request
{ "employee_id": 1, "password": "19481208" }

// 200 OK
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_at": "2026-12-12T13:00:00+00:00",
  "must_change_password": true,
  "employee": {
    "employee_id": 1,
    "first_name": "Nancy",
    "last_name": "Davolio",
    "title": "Sales Representative"
  }
}
```

| 狀態碼 | 情境 | 回傳範例 |
| :---: | :--- | :--- |
| `401` | 員工編號不存在或密碼錯誤 | `{ "detail": "員工編號或密碼錯誤（再錯 4 次將鎖定帳號）" }` |
| `422` | 欄位型別不符（如 `employee_id <= 0` 或缺漏欄位） | `{ "detail": [{ "type": "missing", "loc": ["body", "password"], "msg": "Field required" }] }` |
| `423` | 連續錯誤 5 次，帳號鎖定 15 分鐘 | `{ "detail": "帳號已鎖定，請於 15 分鐘後再試" }` |

### 2-2. `PUT /api/employee/auth/password`

```json
// Request Header: Authorization: Bearer <access_token>
// Request Body
{ "old_password": "19481208", "new_password": "Nancy@2026" }

// 200 OK
{ "message": "密碼已更新", "must_change_password": false }
```

| 狀態碼 | 情境 | 回傳範例 |
| :---: | :--- | :--- |
| `400` | 目前密碼錯誤／新密碼與舊密碼相同／新密碼與生日各種格式相同 | `{ "detail": "新密碼不可與生日相同" }` |
| `401` | 未攜帶 Token 或 Token 無效／逾時 | `{ "detail": "登入已失效，請重新登入" }` |
| `503` | Neon 斷線進入 SQLite 備援模式時暫停修改密碼 | `{ "detail": "目前使用備援資料庫，暫時無法變更密碼" }` |

### 2-3. `GET /api/employee/me/territories`

```json
// 200 OK
{
  "employee": {
    "employee_id": 8,
    "first_name": "Laura",
    "last_name": "Callahan",
    "title": "Inside Sales Coordinator"
  },
  "territory_count": 7,
  "regions": [
    {
      "region_id": 3,
      "region_description": "Northern",
      "territories": [
        { "territory_id": "TW-TPE", "territory_description": "Taipei City" },
        { "territory_id": "TW-KEE", "territory_description": "Keelung City" }
      ]
    }
  ]
}
```

### 2-4. `GET /api/employee/me/orders`

查詢參數：`status`（`all` / `pending` / `shipped`，預設 `all`）、`shortage_only`（`true` / `false`）、`page`（`>= 1`）、`page_size`（`1`～`100`，預設 `20`）。

```json
// 200 OK — GET /api/employee/me/orders?status=pending&shortage_only=true&page=1&page_size=20
{
  "items": [
    {
      "order_id": 11058,
      "order_date": "1998-04-29",
      "required_date": "1998-05-27",
      "shipped_date": null,
      "status": "pending",
      "customer_id": "BLAUS",
      "customer_name": "Blauer See Delikatessen",
      "shipper_name": "Federal Shipping",
      "item_count": 3,
      "subtotal": 858.0,
      "freight": 31.14,
      "total": 889.14,
      "shortage_count": 1,
      "has_shortage": true
    }
  ],
  "page": 1,
  "page_size": 20,
  "total": 1,
  "total_pages": 1,
  "summary": { "all": 43, "pending": 1, "shipped": 42, "shortage": 1 }
}
```

### 2-5. `GET /api/employee/orders/{order_id}`

```json
// 200 OK
{
  "order_id": 11058,
  "status": "pending",
  "has_shortage": true,
  "is_late": false,
  "order_date": "1998-04-29",
  "required_date": "1998-05-27",
  "shipped_date": null,
  "customer": {
    "customer_id": "BLAUS",
    "company_name": "Blauer See Delikatessen",
    "contact_name": "Hanna Moos",
    "phone": "0621-08460",
    "address": "Forsterstr. 57, Mannheim, 68306, Germany"
  },
  "shipper": {
    "shipper_id": 3,
    "company_name": "Federal Shipping",
    "phone": "(503) 555-9931"
  },
  "shipping": {
    "ship_name": "Blauer See Delikatessen",
    "address": "Forsterstr. 57",
    "city": "Mannheim",
    "postal_code": "68306",
    "country": "Germany"
  },
  "timeline": [
    { "event": "訂單成立", "date": "1998-04-29", "done": true },
    { "event": "等待出貨", "date": null, "done": false },
    { "event": "要求到貨日", "date": "1998-05-27", "done": false }
  ],
  "items": [
    {
      "product_id": 60,
      "product_name": "Camembert Pierrot",
      "unit_price": 34.0,
      "quantity": 21,
      "discount": 0.0,
      "line_total": 714.0,
      "units_in_stock": 19,
      "units_on_order": 0,
      "reorder_level": 0,
      "discontinued": false,
      "shortfall_qty": 2,
      "is_shortage": true,
      "notified_at": null,
      "supplier": {
        "supplier_id": 28,
        "company_name": "Gai pâturage",
        "contact_name": "Eliane Noz",
        "phone": "38.76.98.06"
      }
    }
  ],
  "totals": { "subtotal": 858.0, "freight": 31.14, "total": 889.14 }
}
```

| 狀態碼 | 情境 | 回傳範例 |
| :---: | :--- | :--- |
| `401` | 未攜帶或無效 Token | `{ "detail": "登入已失效，請重新登入" }` |
| `403` | 越權查詢非本人承辦的訂單（或尚未完成首次變更密碼） | `{ "detail": "這不是您承辦的訂單" }` |
| `404` | 訂單編號不存在 | `{ "detail": "找不到訂單 99999" }` |

### 2-6. `POST /api/employee/orders/{order_id}/restock-notifications`

```json
// Request（product_ids 省略則通知該訂單全部缺貨且尚未通知之商品；quantities 為選填叫貨箱數）
{ "product_ids": [60], "quantities": { "60": 30 } }

// 201 Created
{
  "order_id": 11058,
  "created": [
    {
      "notification_id": 1,
      "product_id": 60,
      "product_name": "Camembert Pierrot",
      "supplier": "Gai pâturage",
      "shortfall_qty": 2,
      "supply_qty": 30
    }
  ],
  "skipped": [
    { "product_id": 21, "reason": "庫存足夠" }
  ],
  "database": "neon",
  "sync_status": "synced"
}
```

* `400`：`product_ids` 含非該訂單商品，或指定 `quantities` 少於所有未出貨訂單的總缺貨量。
* `409`：訂單已出貨，或此訂單沒有缺貨商品。
* 備援模式：Neon 斷線時寫入 SQLite（`sync_status = "pending"`、`supply_qty = null`），待 Neon 恢復後由同步排程自動回寫。

### 2-7. `GET /api/employee/restock-notifications`

查詢參數：`order_id`（選填，篩選單筆訂單）。

```json
// 200 OK
{
  "items": [
    {
      "notification_id": 1,
      "order_id": 11058,
      "product_id": 60,
      "product_name": "Camembert Pierrot",
      "supplier_id": 28,
      "supplier_name": "Gai pâturage",
      "supplier_phone": "38.76.98.06",
      "ordered_qty": 21,
      "stock_qty": 19,
      "shortfall_qty": 2,
      "customer_name": "Blauer See Delikatessen",
      "contact_name": "Hanna Moos",
      "customer_phone": "0621-08460",
      "customer_address": "Forsterstr. 57, Mannheim, 68306, Germany",
      "status": "sent",
      "sync_status": "synced",
      "created_at": "2026-12-12T12:00:00Z"
    }
  ],
  "total": 1,
  "database": "neon"
}
```

### 2-8. 庫存與供應商叫貨端點（`/stock` & `/supply-requests`）

* **`GET /api/employee/stock`**：回傳 `low_stock` 門檻（`5`）及所有在售（或叫貨中）商品之庫存、`restock_qty`、供應商聯絡方式與 `open_request`。
* **`PUT /api/employee/stock/{product_id}`**：Body `{ "restock_qty": 20 }`（範圍 `1`～`1000`），成功回 `200 OK`，商品不存在回 `404`，備援模式回 `503`。
* **`POST /api/employee/stock/{product_id}/supply-requests`**：對低於門檻之商品手動叫貨，成功回 `201 Created`；若庫存充足、已有未到貨叫貨單或已停售回 `409 Conflict`。
* **`POST /api/employee/supply-requests/{request_id}/receive`**：標記叫貨單到貨入庫，並依訂單成立先後優先補給缺貨訂單；找不到叫貨單回 `404`，已入庫回 `409`。

### 2-9. `GET /api/employee/health`

```json
// 200 OK
{
  "status": "ok",
  "active_database": "neon",
  "neon": {
    "configured": true,
    "ok": true,
    "error": null,
    "last_check_at": "2026-12-12T12:04:14Z"
  },
  "sqlite": {
    "ready": true,
    "path": "northwind_backup.db",
    "last_sync_at": "2026-12-12T12:00:00Z"
  }
}
```

`status` 可能值：`ok`（正常）／`degraded`（自動切換至 SQLite 備援）／`down`（主備皆無法連線）。

---

## 3. 共通狀態碼與錯誤回傳規範

| HTTP 狀態碼 | 意義 | 觸發情境 |
| :---: | :--- | :--- |
| `200 OK` | 請求成功 | 查詢、登入、密碼變更、到貨入庫成功 |
| `201 Created` | 資源建立成功 | 建立採購訂單、建立補貨通知、建立叫貨單 |
| `400 Bad Request` | 請求參數或業務規則錯誤 | 統編格式錯、停售商品下單、新密碼與生日相同、叫貨數量不足 |
| `401 Unauthorized` | 未通過身分驗證 | 未帶 JWT、Token 過期／簽章無效、登入帳密錯誤 |
| `403 Forbidden` | 權限不足 | 查詢他人訂單、首次登入尚未改密碼即存取業務 API |
| `404 Not Found` | 資源不存在 | 訂單／商品／叫貨單／轄區代表不存在 |
| `409 Conflict` | 資源狀態衝突 | 已出貨訂單發補貨通知、重複叫貨或重複入庫 |
| `422 Unprocessable Entity` | FastAPI Pydantic 驗證失敗 | 缺少必填欄位或欄位型別不符 |
| `423 Locked` | 帳號鎖定 | 連續密碼錯誤 5 次，鎖定 15 分鐘 |
| `503 Service Unavailable` | 服務暫時受限 | 資料庫主備皆離線，或備援模式下停用寫入型操作（如改密碼／庫存異動） |

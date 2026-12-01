<img width="631" height="452" alt="image" src="https://github.com/user-attachments/assets/a58b35e3-0409-4d12-b35c-7aee2d8d7ab3" />

     
# 02_api_doc.md 

## 目錄
1. [RESTful 端點與認證標頭（範本）](#1-restful-端點與認證標頭範本)
2. [GraphQL Schema / 雲端函式說明（範本）](#2-graphql-schema--雲端函式說明範本)
3. [Request Payload 與狀態碼 JSON 範例（範本）](#3-request-payload-與狀態碼-json-範例範本)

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

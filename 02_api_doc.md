<img width="631" height="452" alt="image" src="https://github.com/user-attachments/assets/a58b35e3-0409-4d12-b35c-7aee2d8d7ab3" />

     
# 02_api_doc.md — Northwind B2B API 規格（範例版）

## 目錄
1. RESTful 端點（範本）
2. GraphQL Schema / 雲端函式說明（範本）
3. 認證標頭（範本）
4. Request Payload 與狀態碼 JSON 回傳範例（範本）

---

## 1. RESTful 端點（範本）
* `GET /api/v1/products`（範例）
* `POST /api/v1/orders`（範例）
* `POST /api/v1/auth/login`（範例）

---

## 2. GraphQL Schema / 雲端函式說明（範本）
* 本專案採 FastAPI RESTful 架構，不使用 GraphQL 與雲端函式（Swagger UI 截圖與規格匯出待補）。

---

## 3. 認證標頭（範本）
* `Authorization: Bearer <token>`（範例）

---

## 4. Request Payload 與狀態碼 JSON 回傳範例（範本）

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

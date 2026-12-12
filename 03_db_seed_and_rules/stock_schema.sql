-- =============================================================
-- 下單扣庫存與自動叫貨（PostgreSQL / Neon），04_backend 與 06_backend 共用
-- 可重複執行，不會刪除或修改既有資料。
-- 重新匯入 northwind.sql 會重建 products、order_details，之後需再執行本檔。
-- =============================================================

-- 庫存低於 5 箱時，向供應商叫貨的箱數（員工後台可逐一商品設定）
ALTER TABLE products
    ADD COLUMN IF NOT EXISTS restock_qty smallint NOT NULL DEFAULT 20 CHECK (restock_qty > 0);

-- 下單時已從庫存扣給這筆明細的數量；缺貨數量 = quantity - allocated_qty。
-- NULL 表示下單時未扣庫存的舊訂單，仍以 quantity 與現有庫存比較。
ALTER TABLE order_details
    ADD COLUMN IF NOT EXISTS allocated_qty smallint;

CREATE TABLE IF NOT EXISTS supply_requests (
    request_id  serial      PRIMARY KEY,
    product_id  smallint    NOT NULL REFERENCES products (product_id),
    supplier_id smallint    NOT NULL REFERENCES suppliers (supplier_id),
    quantity    smallint    NOT NULL CHECK (quantity > 0),
    status      varchar(10) NOT NULL DEFAULT 'ordered',   -- ordered：已叫貨；received：已到貨
    created_at  timestamp   NOT NULL DEFAULT (now() AT TIME ZONE 'utc'),
    received_at timestamp,
    received_by smallint    REFERENCES employees (employee_id)
);

-- 同一商品同時只能有一筆未到貨的叫貨單
CREATE UNIQUE INDEX IF NOT EXISTS uq_supply_requests_open
    ON supply_requests (product_id) WHERE status = 'ordered';

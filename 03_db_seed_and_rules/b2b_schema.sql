-- =============================================================
-- B2B 顧客端新增欄位（PostgreSQL / Neon）
-- 於 Northwind 原始的 products、orders 補上 04_backend 用到的欄位，不新增資料表。
-- 可重複執行（IF NOT EXISTS），不會刪除或修改任何既有資料；
-- 欄位若已存在則略過，不會變更其型別。
-- 執行順序：northwind.sql → employee_schema.sql → b2b_schema.sql
-- 注意：重新匯入 northwind.sql 會重建資料表，之後需再執行本檔。
-- =============================================================

ALTER TABLE products
    ADD COLUMN IF NOT EXISTS sku       varchar(30),   -- NULL 時後端以 SKU-<product_id> 顯示
    ADD COLUMN IF NOT EXISTS temp_zone varchar(10);   -- ambient / chilled / frozen；NULL 視為 ambient

-- 既有訂單的新欄位皆為 NULL。
ALTER TABLE orders
    ADD COLUMN IF NOT EXISTS status         varchar(30),    -- 付款狀態，如 PENDING_PAYMENT；是否出貨仍以 shipped_date 為準
    ADD COLUMN IF NOT EXISTS po_number      text,           -- 買方採購單號（選填）
    ADD COLUMN IF NOT EXISTS payment_method varchar(30),    -- gateway-card / virtual-account / b2b-bnpl
    ADD COLUMN IF NOT EXISTS invoice_type   varchar(20),    -- 發票類型，如 triplicate（三聯式）
    ADD COLUMN IF NOT EXISTS grand_total    numeric(12, 2); -- 含稅、運費與折扣後總額（NT$）

-- =============================================================
-- B2B 顧客端新增欄位與台灣轄區（PostgreSQL / Neon）
-- 於 Northwind 原始的 products、orders、customers 補上 04_backend 用到的欄位，不新增資料表；
-- 並在 territories、employee_territories 新增台灣縣市與負責員工。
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

-- 統一編號：下單時用來對應客戶。Northwind 原有客戶為 NULL。
ALTER TABLE customers
    ADD COLUMN IF NOT EXISTS tax_id varchar(8);
CREATE UNIQUE INDEX IF NOT EXISTS uq_customers_tax_id ON customers (tax_id);

-- 台灣縣市轄區。代碼須與 05_frontend/src/data/counties.js 一致。
-- 名稱會寫入 orders.ship_city，故不可超過 15 字元。
-- region_id：1 Eastern、2 Western、3 Northern、4 Southern
INSERT INTO territories (territory_id, territory_description, region_id) VALUES
    ('TW-TPE', 'Taipei City',     3),
    ('TW-NWT', 'New Taipei City', 3),
    ('TW-KEE', 'Keelung City',    3),
    ('TW-TAO', 'Taoyuan City',    3),
    ('TW-HSZ', 'Hsinchu City',    3),
    ('TW-HSQ', 'Hsinchu County',  3),
    ('TW-ILA', 'Yilan County',    3),
    ('TW-MIA', 'Miaoli County',   2),
    ('TW-TXG', 'Taichung City',   2),
    ('TW-CHA', 'Changhua County', 2),
    ('TW-NAN', 'Nantou County',   2),
    ('TW-YUN', 'Yunlin County',   2),
    ('TW-CYI', 'Chiayi City',     4),
    ('TW-CYQ', 'Chiayi County',   4),
    ('TW-TNN', 'Tainan City',     4),
    ('TW-KHH', 'Kaohsiung City',  4),
    ('TW-PIF', 'Pingtung County', 4),
    ('TW-HUA', 'Hualien County',  1),
    ('TW-TTT', 'Taitung County',  1),
    ('TW-PEN', 'Penghu County',   1),
    ('TW-KIN', 'Kinmen County',   1),
    ('TW-LIE', 'Matsu',           1)
ON CONFLICT (territory_id) DO NOTHING;

-- 各縣市負責員工。已有負責員工的縣市會略過，重複執行不會蓋掉之後的調整。
INSERT INTO employee_territories (employee_id, territory_id)
SELECT v.employee_id, v.territory_id
FROM (VALUES
    (8::smallint, 'TW-TPE'), (8, 'TW-KEE'), (8, 'TW-ILA'),
    (9, 'TW-NWT'), (9, 'TW-TAO'), (9, 'TW-HSZ'), (9, 'TW-HSQ'),
    (6, 'TW-MIA'), (6, 'TW-TXG'), (6, 'TW-NAN'),
    (7, 'TW-CHA'), (7, 'TW-YUN'),
    (3, 'TW-CYI'), (3, 'TW-CYQ'), (3, 'TW-TNN'), (3, 'TW-KHH'), (3, 'TW-PIF'),
    (1, 'TW-HUA'),
    (2, 'TW-TTT'),
    (4, 'TW-PEN'),
    (5, 'TW-KIN'), (5, 'TW-LIE')
) AS v (employee_id, territory_id)
WHERE NOT EXISTS (
    SELECT 1 FROM employee_territories et WHERE et.territory_id = v.territory_id
);

-- B2B 顧客端配送方式對應物流商（下單時寫入 orders.ship_via，供員工端顯示物流商與聯絡電話）
INSERT INTO shippers (shipper_id, company_name, phone) VALUES
    (7, 'HCT Logistics (Ambient)', '02-412-8866'),
    (8, 'Northwind Express Van',   '02-2700-8800'),
    (9, 'Northwind Cold-Chain',    '02-2700-8818')
ON CONFLICT (shipper_id) DO NOTHING;

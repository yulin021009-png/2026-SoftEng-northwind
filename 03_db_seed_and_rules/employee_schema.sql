-- =============================================================
-- 員工端新增資料表（PostgreSQL / Neon）
-- 於 Northwind 原始 14 張表之外新增 2 張，合計 16 張。
-- 可重複執行（IF NOT EXISTS），不會刪除任何既有資料。
-- 執行方式：cd 06_backend && python -m app.init_db
-- =============================================================

-- 員工登入帳號：首次登入密碼為生日（YYYYMMDD），登入後強制變更。
CREATE TABLE IF NOT EXISTS employee_accounts (
    employee_id          smallint     PRIMARY KEY
                                      REFERENCES employees (employee_id) ON DELETE CASCADE,
    password_hash        varchar(255) NOT NULL,
    must_change_password boolean      NOT NULL DEFAULT true,
    failed_attempts      smallint     NOT NULL DEFAULT 0,
    locked_until         timestamp,               -- UTC；連續失敗 5 次後鎖定
    last_login_at        timestamp                -- UTC
);

-- 補貨通知：員工針對「未出貨且庫存不足」的訂單商品通知供應商補貨。
CREATE TABLE IF NOT EXISTS restock_notifications (
    notification_id  serial       PRIMARY KEY,
    order_id         smallint     NOT NULL REFERENCES orders (order_id),
    product_id       smallint     NOT NULL REFERENCES products (product_id),
    supplier_id      smallint     NOT NULL REFERENCES suppliers (supplier_id),
    employee_id      smallint     NOT NULL REFERENCES employees (employee_id),
    ordered_qty      smallint     NOT NULL,
    stock_qty        smallint     NOT NULL,
    shortfall_qty    smallint     NOT NULL CHECK (shortfall_qty > 0),
    customer_name    varchar(40)  NOT NULL,
    contact_name     varchar(30),
    customer_phone   varchar(24),
    customer_address varchar(120) NOT NULL,
    status           varchar(12)  NOT NULL DEFAULT 'sent',
    -- synced：已寫入 Neon；pending：Neon 斷線時寫入 SQLite 備援，待恢復後回寫
    sync_status      varchar(10)  NOT NULL DEFAULT 'synced',
    created_at       timestamp    NOT NULL DEFAULT (now() AT TIME ZONE 'utc')
);

CREATE INDEX IF NOT EXISTS idx_restock_employee_created
    ON restock_notifications (employee_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_restock_order_product
    ON restock_notifications (order_id, product_id);

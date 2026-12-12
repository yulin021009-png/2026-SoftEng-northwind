-- SQLite 備援資料庫結構（由 DB Router 啟動時自動建立）。
-- 只收錄員工端用到的資料表與欄位；資料由同步排程每小時從 Neon 全量複製。
-- 日期 / 時間以 ISO 8601 文字儲存。

CREATE TABLE IF NOT EXISTS sync_meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS region (
    region_id          INTEGER PRIMARY KEY,
    region_description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS territories (
    territory_id          TEXT PRIMARY KEY,
    territory_description TEXT NOT NULL,
    region_id             INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS employees (
    employee_id INTEGER PRIMARY KEY,
    last_name   TEXT NOT NULL,
    first_name  TEXT NOT NULL,
    title       TEXT,
    birth_date  TEXT,
    hire_date   TEXT,
    reports_to  INTEGER
);

CREATE TABLE IF NOT EXISTS employee_territories (
    employee_id  INTEGER NOT NULL,
    territory_id TEXT NOT NULL,
    PRIMARY KEY (employee_id, territory_id)
);

CREATE TABLE IF NOT EXISTS employee_accounts (
    employee_id          INTEGER PRIMARY KEY,
    password_hash        TEXT NOT NULL,
    must_change_password INTEGER NOT NULL DEFAULT 1,
    failed_attempts      INTEGER NOT NULL DEFAULT 0,
    locked_until         TEXT,
    last_login_at        TEXT
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id  TEXT PRIMARY KEY,
    company_name TEXT NOT NULL,
    contact_name TEXT,
    address      TEXT,
    city         TEXT,
    postal_code  TEXT,
    country      TEXT,
    phone        TEXT
);

CREATE TABLE IF NOT EXISTS shippers (
    shipper_id   INTEGER PRIMARY KEY,
    company_name TEXT NOT NULL,
    phone        TEXT
);

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id  INTEGER PRIMARY KEY,
    company_name TEXT NOT NULL,
    contact_name TEXT,
    phone        TEXT
);

CREATE TABLE IF NOT EXISTS categories (
    category_id   INTEGER PRIMARY KEY,
    category_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    product_id     INTEGER PRIMARY KEY,
    product_name   TEXT NOT NULL,
    supplier_id    INTEGER,
    category_id    INTEGER,
    unit_price     REAL,
    units_in_stock INTEGER,
    units_on_order INTEGER,
    reorder_level  INTEGER,
    discontinued   INTEGER NOT NULL,
    restock_qty    INTEGER NOT NULL DEFAULT 20
);

CREATE TABLE IF NOT EXISTS orders (
    order_id         INTEGER PRIMARY KEY,
    customer_id      TEXT,
    employee_id      INTEGER,
    order_date       TEXT,
    required_date    TEXT,
    shipped_date     TEXT,
    ship_via         INTEGER,
    freight          REAL,
    ship_name        TEXT,
    ship_address     TEXT,
    ship_city        TEXT,
    ship_postal_code TEXT,
    ship_country     TEXT
);
CREATE INDEX IF NOT EXISTS idx_orders_employee ON orders (employee_id);

CREATE TABLE IF NOT EXISTS order_details (
    order_id   INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    quantity   INTEGER NOT NULL,
    discount   REAL NOT NULL,
    allocated_qty INTEGER,
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE IF NOT EXISTS supply_requests (
    request_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id  INTEGER NOT NULL,
    supplier_id INTEGER NOT NULL,
    quantity    INTEGER NOT NULL,
    status      TEXT NOT NULL DEFAULT 'ordered',
    created_at  TEXT NOT NULL,
    received_at TEXT,
    received_by INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_supply_requests_open ON supply_requests (product_id) WHERE status = 'ordered';

CREATE TABLE IF NOT EXISTS restock_notifications (
    notification_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id         INTEGER NOT NULL,
    product_id       INTEGER NOT NULL,
    supplier_id      INTEGER NOT NULL,
    employee_id      INTEGER NOT NULL,
    ordered_qty      INTEGER NOT NULL,
    stock_qty        INTEGER NOT NULL,
    shortfall_qty    INTEGER NOT NULL,
    customer_name    TEXT NOT NULL,
    contact_name     TEXT,
    customer_phone   TEXT,
    customer_address TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'sent',
    sync_status      TEXT NOT NULL DEFAULT 'synced',
    created_at       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_restock_employee_created ON restock_notifications (employee_id, created_at);

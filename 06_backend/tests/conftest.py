"""測試使用純 SQLite（不連 Neon），每個測試一個全新的資料庫。"""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

API = "/api/employee"

FIXTURE_SQL = """
INSERT INTO region VALUES (1, 'Eastern'), (3, 'Northern');
INSERT INTO territories VALUES ('01581', 'Westboro', 1), ('48304', 'Bloomfield Hills', 3);
INSERT INTO employees VALUES
  (1, 'Davolio', 'Nancy', 'Sales Representative', '1948-12-08', '1992-05-01', 2),
  (2, 'Fuller', 'Andrew', 'Vice President, Sales', '1952-02-19', '1992-08-14', NULL);
INSERT INTO employee_territories VALUES (1, '01581'), (1, '48304');
INSERT INTO customers VALUES
  ('ALFKI', 'Alfreds Futterkiste', 'Maria Anders', 'Obere Str. 57', 'Berlin', '12209', 'Germany', '030-0074321');
INSERT INTO shippers VALUES (1, 'Speedy Express', '(503) 555-9831');
INSERT INTO suppliers VALUES (1, 'Exotic Liquids', 'Charlotte Cooper', '(171) 555-2222');
INSERT INTO categories VALUES (1, 'Beverages');
INSERT INTO products (product_id, product_name, supplier_id, category_id, unit_price, units_in_stock,
  units_on_order, reorder_level, discontinued) VALUES
  (1, 'Chai', 1, 1, 18, 39, 0, 10, 0),
  (2, 'Chang', 1, 1, 19, 5, 40, 25, 0);
INSERT INTO orders VALUES
  (100, 'ALFKI', 1, '1998-05-01', '1998-05-29', NULL, 1, 10.5, 'Alfreds', 'Obere Str. 57', 'Berlin', '12209', 'Germany'),
  (101, 'ALFKI', 1, '1998-01-01', '1998-01-29', '1998-01-05', 1, 5, 'Alfreds', 'Obere Str. 57', 'Berlin', '12209', 'Germany'),
  (200, 'ALFKI', 2, '1998-02-01', '1998-02-28', NULL, 1, 1, 'Alfreds', 'Obere Str. 57', 'Berlin', '12209', 'Germany');
INSERT INTO order_details (order_id, product_id, unit_price, quantity, discount) VALUES
  (100, 1, 18, 10, 0), (100, 2, 19, 20, 0.1),
  (101, 2, 19, 50, 0),
  (200, 2, 19, 30, 0);
INSERT INTO sync_meta VALUES ('last_sync_at', '2026-01-01 00:00:00');
"""


@pytest.fixture
def client(tmp_path):
    db_path = tmp_path / "test.db"
    settings = Settings(
        _env_file=None,
        database_url="",
        sqlite_path=str(db_path),
        jwt_secret="test-secret-for-pytest-only-0123456789",
        enable_scheduler=False,
    )
    app = create_app(settings)
    conn = sqlite3.connect(db_path)
    conn.executescript(FIXTURE_SQL)
    conn.commit()
    conn.close()
    with TestClient(app) as c:
        yield c


def login(client, employee_id=1, password="19481208"):
    return client.post(f"{API}/auth/login", json={"employee_id": employee_id, "password": password})


@pytest.fixture
def token(client):
    """已登入且已變更密碼的員工 1。"""
    t = login(client).json()["access_token"]
    r = client.put(
        f"{API}/auth/password",
        json={"old_password": "19481208", "new_password": "Nancy@2026"},
        headers={"Authorization": f"Bearer {t}"},
    )
    assert r.status_code == 200
    return t


def auth(token):
    return {"Authorization": f"Bearer {token}"}

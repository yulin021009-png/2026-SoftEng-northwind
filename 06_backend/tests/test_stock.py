import sqlite3

from app.db.router import DBRouter
from conftest import API, auth


def run_sql(client, sql):
    conn = sqlite3.connect(client.app.state.db.sqlite_path)
    conn.executescript(sql)
    conn.commit()
    conn.close()


def stock_item(client, token, product_id):
    body = client.get(f"{API}/stock", headers=auth(token)).json()
    return {i["product_id"]: i for i in body["items"]}[product_id]


def test_allocated_order_is_not_short_after_stock_is_deducted(client, token):
    # 庫存 17 訂 10：已扣庫存剩 7，不應誤判為缺貨
    run_sql(client, "UPDATE products SET units_in_stock = 7 WHERE product_id = 1;"
                    "UPDATE order_details SET allocated_qty = 10 WHERE order_id = 100 AND product_id = 1;")
    items = {i["product_id"]: i for i in client.get(f"{API}/orders/100", headers=auth(token)).json()["items"]}
    assert items[1]["shortfall_qty"] == 0


def test_supply_request_uses_configured_quantity(client, token):
    url = f"{API}/stock/2"
    assert client.put(url, json={"restock_qty": 0}, headers=auth(token)).status_code == 422
    assert client.put(url, json={"restock_qty": 30}, headers=auth(token)).status_code == 200
    # 庫存剛好 5 箱，未低於門檻
    assert client.post(f"{url}/supply-requests", headers=auth(token)).status_code == 409

    run_sql(client, "UPDATE products SET units_in_stock = 4 WHERE product_id = 2;")
    r = client.post(f"{url}/supply-requests", headers=auth(token))
    assert r.status_code == 201 and r.json()["quantity"] == 30
    assert stock_item(client, token, 2)["open_request"]["quantity"] == 30
    # 未到貨前不重複叫貨
    assert client.post(f"{url}/supply-requests", headers=auth(token)).status_code == 409


def test_receive_fills_waiting_orders_then_reorders_if_still_low(client, token):
    # 訂單 100 訂 20 配到 5；訂單 200 訂 30 配到 0；庫存 0
    run_sql(client, "UPDATE products SET units_in_stock = 0, restock_qty = 20 WHERE product_id = 2;"
                    "UPDATE order_details SET allocated_qty = 5 WHERE order_id = 100 AND product_id = 2;"
                    "UPDATE order_details SET allocated_qty = 0 WHERE order_id = 200 AND product_id = 2;")
    req = client.post(f"{API}/stock/2/supply-requests", headers=auth(token)).json()
    url = f"{API}/supply-requests/{req['request_id']}/receive"
    body = client.post(url, headers=auth(token)).json()
    assert body["allocated"] == [{"order_id": 100, "quantity": 15}, {"order_id": 200, "quantity": 5}]
    assert body["units_in_stock"] == 0
    assert body["next_request"]["quantity"] == 20

    # 重複按到貨不會再次入庫
    assert client.post(url, headers=auth(token)).status_code == 409
    assert stock_item(client, token, 2)["units_in_stock"] == 0
    items = {i["product_id"]: i for i in client.get(f"{API}/orders/100", headers=auth(token)).json()["items"]}
    assert items[2]["is_shortage"] is False


def test_stock_requires_login(client):
    assert client.get(f"{API}/stock").status_code == 401


def test_existing_sqlite_backup_gets_new_columns(tmp_path):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE products (product_id INTEGER PRIMARY KEY);"
        "CREATE TABLE order_details (order_id INTEGER, product_id INTEGER);"
    )
    conn.close()
    DBRouter("", str(path))
    DBRouter("", str(path))  # 重複啟動不應出錯
    conn = sqlite3.connect(path)
    assert "restock_qty" in [r[1] for r in conn.execute("PRAGMA table_info(products)")]
    assert "allocated_qty" in [r[1] for r in conn.execute("PRAGMA table_info(order_details)")]
    conn.close()


def test_notification_quantity_must_cover_all_orders(client, token):
    # 訂單 100 訂 20、訂單 200（其他員工）訂 30，庫存 5 → 總缺貨 45
    item = {i["product_id"]: i for i in client.get(f"{API}/orders/100", headers=auth(token)).json()["items"]}[2]
    assert item["shortfall_qty"] == 15 and item["total_shortage_qty"] == 45

    url = f"{API}/orders/100/restock-notifications"
    r = client.post(url, json={"product_ids": [2], "quantities": {"2": 44}}, headers=auth(token))
    assert r.status_code == 400 and "45" in r.json()["detail"]
    # 失敗時通知與叫貨都不應留下
    assert client.get(f"{API}/restock-notifications", headers=auth(token)).json()["total"] == 0
    assert stock_item(client, token, 2)["open_request"] is None

    r = client.post(url, json={"product_ids": [2], "quantities": {"2": 60}}, headers=auth(token))
    assert r.status_code == 201 and r.json()["created"][0]["supply_qty"] == 60
    req = stock_item(client, token, 2)["open_request"]
    assert req["quantity"] == 60

    # 到貨後補齊所有訂單，剩下 60 - 45 = 15 箱
    body = client.post(f"{API}/supply-requests/{req['request_id']}/receive", headers=auth(token)).json()
    assert body["units_in_stock"] == 15
    assert body["allocated"] == [{"order_id": 100, "quantity": 20}, {"order_id": 200, "quantity": 30}]


def test_notification_updates_existing_supply_request(client, token):
    run_sql(client, "UPDATE products SET units_in_stock = 0, units_on_order = 0 WHERE product_id = 2;")
    client.post(f"{API}/stock/2/supply-requests", headers=auth(token))  # 自動叫貨 20，少於總缺貨 50
    r = client.post(f"{API}/orders/100/restock-notifications", headers=auth(token))
    assert r.json()["created"][0]["supply_qty"] == 50
    assert stock_item(client, token, 2)["open_request"]["quantity"] == 50
    item = {i["product_id"]: i for i in client.get(f"{API}/orders/100", headers=auth(token)).json()["items"]}[2]
    assert item["units_on_order"] == 50

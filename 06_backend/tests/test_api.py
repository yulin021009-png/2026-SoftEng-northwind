from conftest import API, auth, login


# ---------- 認證 ----------
def test_first_login_with_birthday_requires_password_change(client):
    r = login(client)
    assert r.status_code == 200
    body = r.json()
    assert body["must_change_password"] is True
    assert body["employee"]["first_name"] == "Nancy"

    r = client.get(f"{API}/me/orders", headers=auth(body["access_token"]))
    assert r.status_code == 403


def test_wrong_password_and_lockout_after_five_failures(client):
    for remaining in (4, 3, 2, 1):
        r = login(client, password="bad")
        assert r.status_code == 401
        assert f"再錯 {remaining} 次" in r.json()["detail"]
    r = login(client, password="bad")
    assert r.status_code == 423
    # 鎖定期間即使密碼正確也無法登入
    assert login(client).status_code == 423


def test_unknown_employee(client):
    assert login(client, employee_id=999).status_code == 401


def test_new_password_cannot_be_birthday(client):
    t = login(client).json()["access_token"]
    for pw in ("1948-12-08", "1948/12/08"):
        r = client.put(f"{API}/auth/password", json={"old_password": "19481208", "new_password": pw}, headers=auth(t))
        assert r.status_code == 400
        assert "生日" in r.json()["detail"]


def test_change_password_then_login_with_new_password(client, token):
    assert login(client).status_code == 401  # 生日不能再用
    r = login(client, password="Nancy@2026")
    assert r.status_code == 200
    assert r.json()["must_change_password"] is False


def test_requires_token(client):
    assert client.get(f"{API}/me/orders").status_code == 401
    assert client.get(f"{API}/me/orders", headers=auth("garbage")).status_code == 401


# ---------- 轄區與訂單 ----------
def test_my_territories_grouped_by_region(client, token):
    body = client.get(f"{API}/me/territories", headers=auth(token)).json()
    assert body["territory_count"] == 2
    assert [r["region_description"] for r in body["regions"]] == ["Eastern", "Northern"]


def test_my_orders_with_shortage_flag_and_filters(client, token):
    body = client.get(f"{API}/me/orders", headers=auth(token)).json()
    assert body["summary"] == {"all": 2, "pending": 1, "shipped": 1, "shortage": 1}
    ids = [o["order_id"] for o in body["items"]]
    assert ids == [100, 101]  # 依下單日新到舊；不含其他員工的訂單 200
    pending = body["items"][0]
    assert pending["has_shortage"] is True and pending["shortage_count"] == 1
    # 已出貨訂單即使數量超過庫存也不算缺貨
    assert body["items"][1]["has_shortage"] is False

    body = client.get(f"{API}/me/orders?status=shipped", headers=auth(token)).json()
    assert [o["order_id"] for o in body["items"]] == [101]
    body = client.get(f"{API}/me/orders?shortage_only=true", headers=auth(token)).json()
    assert [o["order_id"] for o in body["items"]] == [100]
    body = client.get(f"{API}/me/orders?page=2&page_size=1", headers=auth(token)).json()
    assert [o["order_id"] for o in body["items"]] == [101] and body["total_pages"] == 2


def test_order_detail_computes_shortfall(client, token):
    body = client.get(f"{API}/orders/100", headers=auth(token)).json()
    assert body["status"] == "pending"
    assert body["customer"]["company_name"] == "Alfreds Futterkiste"
    assert body["shipper"]["company_name"] == "Speedy Express"
    items = {i["product_id"]: i for i in body["items"]}
    assert items[1]["shortfall_qty"] == 0
    assert items[2]["shortfall_qty"] == 15  # 訂 20、庫存 5
    assert body["totals"] == {"subtotal": 522.0, "freight": 10.5, "total": 532.5}


def test_cannot_view_other_employees_order(client, token):
    assert client.get(f"{API}/orders/200", headers=auth(token)).status_code == 403
    assert client.get(f"{API}/orders/99999", headers=auth(token)).status_code == 404


# ---------- 補貨通知 ----------
def test_restock_notification_flow(client, token):
    r = client.post(f"{API}/orders/100/restock-notifications", headers=auth(token))
    assert r.status_code == 201
    body = r.json()
    assert [c["product_id"] for c in body["created"]] == [2]
    assert body["created"][0]["shortfall_qty"] == 15
    assert {"product_id": 1, "reason": "庫存足夠"} in body["skipped"]

    # 重複發送會被略過
    body = client.post(f"{API}/orders/100/restock-notifications", headers=auth(token)).json()
    assert body["created"] == []

    rows = client.get(f"{API}/restock-notifications", headers=auth(token)).json()
    assert rows["total"] == 1
    n = rows["items"][0]
    assert n["customer_name"] == "Alfreds Futterkiste"
    assert n["customer_phone"] == "030-0074321"
    assert n["customer_address"] == "Obere Str. 57, Berlin, 12209, Germany"
    assert n["supplier_name"] == "Exotic Liquids"

    detail = client.get(f"{API}/orders/100", headers=auth(token)).json()
    assert {i["product_id"]: i for i in detail["items"]}[2]["notified_at"] is not None


def test_restock_rejected_for_shipped_or_foreign_order(client, token):
    assert client.post(f"{API}/orders/101/restock-notifications", headers=auth(token)).status_code == 409
    assert client.post(f"{API}/orders/200/restock-notifications", headers=auth(token)).status_code == 403
    r = client.post(f"{API}/orders/100/restock-notifications", json={"product_ids": [77]}, headers=auth(token))
    assert r.status_code == 400


# ---------- 健康檢查 ----------
def test_health(client):
    body = client.get(f"{API}/health").json()
    assert body["status"] == "ok"
    assert body["active_database"] == "sqlite"
    assert body["neon"]["configured"] is False
    assert body["sqlite"]["ready"] is True

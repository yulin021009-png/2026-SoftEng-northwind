"""庫存：低庫存叫貨、到貨入庫與配貨。

04_backend 下單時也會扣庫存並自動叫貨（04_backend/index.js），兩邊的 LOW_STOCK 需一致。
"""

from __future__ import annotations

from .db.router import DB, utcnow

# 庫存低於此數量（箱）時叫貨
LOW_STOCK = 5


def _lock_product(db: DB, product_id: int) -> None:
    """先鎖定商品列，與 B2B 下單採相同的鎖定順序（商品 → 叫貨單），避免死結。"""
    db.execute("UPDATE products SET units_in_stock = units_in_stock WHERE product_id = :id", id=product_id)


def request_supply(db: DB, product_id: int) -> dict | None:
    """庫存低於 LOW_STOCK 且沒有未到貨的叫貨單時，向供應商叫貨 restock_qty 箱；否則回傳 None。"""
    _lock_product(db, product_id)
    row = db.one(
        """
        INSERT INTO supply_requests (product_id, supplier_id, quantity, status, created_at)
        SELECT product_id, supplier_id, restock_qty, 'ordered', :now
        FROM products
        WHERE product_id = :id AND COALESCE(units_in_stock, 0) < :low
          AND discontinued = 0 AND supplier_id IS NOT NULL
        ON CONFLICT DO NOTHING
        RETURNING request_id, quantity
        """,
        id=product_id, low=LOW_STOCK, now=db.ts(utcnow()),
    )
    if row:
        db.execute(
            "UPDATE products SET units_on_order = COALESCE(units_on_order, 0) + :qty WHERE product_id = :id",
            qty=row["quantity"], id=product_id,
        )
    return row


def total_shortage(db: DB, product_id: int) -> int:
    """所有未出貨訂單尚未配到的數量，扣掉現有庫存後仍不足的部分。"""
    outstanding = db.scalar(
        """
        SELECT SUM(d.quantity - COALESCE(d.allocated_qty, 0))
        FROM order_details d
        JOIN orders o ON o.order_id = d.order_id
        WHERE d.product_id = :id AND o.shipped_date IS NULL
        """,
        id=product_id,
    )
    stock = db.scalar("SELECT units_in_stock FROM products WHERE product_id = :id", id=product_id)
    return max(0, int(outstanding or 0) - int(stock or 0))


class SupplyTooSmall(Exception):
    """叫貨數量不足以補齊所有訂單的缺貨。"""

    def __init__(self, minimum: int):
        self.minimum = minimum


def set_supply(db: DB, product_id: int, quantity: int | None) -> int:
    """員工指定叫貨數量：已有未到貨的叫貨單則改為此數量，否則新增。回傳實際叫貨數量。

    quantity 為 None 時，取總缺貨量、叫貨箱數與既有叫貨數量中的最大值。
    """
    _lock_product(db, product_id)
    minimum = total_shortage(db, product_id)
    current = db.one(
        "SELECT request_id, quantity FROM supply_requests WHERE product_id = :id AND status = 'ordered'",
        id=product_id,
    )
    previous = current["quantity"] if current else 0
    if quantity is None:
        default = db.scalar("SELECT restock_qty FROM products WHERE product_id = :id", id=product_id)
        quantity = max(minimum, default, previous)
    if quantity < minimum:
        raise SupplyTooSmall(minimum)

    if current:
        db.execute(
            "UPDATE supply_requests SET quantity = :qty WHERE request_id = :id",
            qty=quantity, id=current["request_id"],
        )
    else:
        db.execute(
            """
            INSERT INTO supply_requests (product_id, supplier_id, quantity, status, created_at)
            SELECT product_id, supplier_id, :qty, 'ordered', :now FROM products WHERE product_id = :id
            """,
            qty=quantity, id=product_id, now=db.ts(utcnow()),
        )
    db.execute(
        "UPDATE products SET units_on_order = COALESCE(units_on_order, 0) + :delta WHERE product_id = :id",
        delta=quantity - previous, id=product_id,
    )
    return quantity


def receive_supply(db: DB, request_id: int, product_id: int, employee_id: int) -> dict | None:
    """到貨入庫，並依訂單先後補給等貨中的訂單。叫貨單已處理過則回傳 None。"""
    _lock_product(db, product_id)
    req = db.one(
        """
        UPDATE supply_requests SET status = 'received', received_at = :now, received_by = :emp
        WHERE request_id = :id AND status = 'ordered'
        RETURNING quantity
        """,
        id=request_id, emp=employee_id, now=db.ts(utcnow()),
    )
    if req is None:
        return None

    qty = req["quantity"]
    available = int(db.scalar("SELECT units_in_stock FROM products WHERE product_id = :id", id=product_id) or 0) + qty
    waiting = db.all(
        """
        SELECT d.order_id, d.quantity - COALESCE(d.allocated_qty, 0) AS missing
        FROM order_details d
        JOIN orders o ON o.order_id = d.order_id
        WHERE d.product_id = :id AND o.shipped_date IS NULL AND COALESCE(d.allocated_qty, 0) < d.quantity
        ORDER BY d.order_id
        """,
        id=product_id,
    )
    allocated = []
    for w in waiting:
        give = min(available, int(w["missing"]))
        if give <= 0:
            break
        db.execute(
            "UPDATE order_details SET allocated_qty = COALESCE(allocated_qty, 0) + :give "
            "WHERE order_id = :order_id AND product_id = :id",
            give=give, order_id=w["order_id"], id=product_id,
        )
        available -= give
        allocated.append({"order_id": w["order_id"], "quantity": give})

    db.execute(
        """
        UPDATE products
        SET units_in_stock = :stock,
            units_on_order = CASE WHEN units_on_order > :qty THEN units_on_order - :qty ELSE 0 END
        WHERE product_id = :id
        """,
        stock=available, qty=qty, id=product_id,
    )
    # 補完等貨訂單後仍低於門檻時，自動再叫一次
    return {
        "received_qty": qty,
        "units_in_stock": available,
        "allocated": allocated,
        "next_request": request_supply(db, product_id),
    }

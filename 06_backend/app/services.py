"""跨表查詢與計算：訂單列表、訂單明細、缺貨數量。"""

from __future__ import annotations

from typing import Any

from .db.router import DB, to_date, to_datetime
from .stock import total_shortage


def iso(value: Any) -> str | None:
    d = to_date(value)
    return d.isoformat() if d else None


def iso_dt(value: Any) -> str | None:
    d = to_datetime(value)
    return d.isoformat() + "Z" if d else None


def clean(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


def money(value: Any) -> float:
    return round(float(value or 0), 2)


def order_status(shipped_date: Any) -> str:
    return "pending" if shipped_date in (None, "") else "shipped"


def shortfall(quantity: int, stock: int | None, status: str, allocated: int | None) -> int:
    """缺貨數量：未出貨訂單中尚未配到貨的部分。

    B2B 訂單下單時已扣庫存，以配貨數量 allocated 計算；舊訂單（None）則與現有庫存比較。
    """
    if status != "pending":
        return 0
    return max(0, int(quantity) - int((stock or 0) if allocated is None else allocated))


def list_employee_orders(db: DB, employee_id: int) -> list[dict]:
    rows = db.all(
        """
        SELECT o.order_id, o.order_date, o.required_date, o.shipped_date, o.freight,
               o.customer_id, c.company_name AS customer_name, s.company_name AS shipper_name,
               d.product_id, d.unit_price, d.quantity, d.discount, d.allocated_qty, p.units_in_stock
        FROM orders o
        LEFT JOIN customers c ON c.customer_id = o.customer_id
        LEFT JOIN shippers s ON s.shipper_id = o.ship_via
        LEFT JOIN order_details d ON d.order_id = o.order_id
        LEFT JOIN products p ON p.product_id = d.product_id
        WHERE o.employee_id = :id
        """,
        id=employee_id,
    )
    orders: dict[int, dict] = {}
    for r in rows:
        o = orders.get(r["order_id"])
        if o is None:
            status = order_status(r["shipped_date"])
            o = orders[r["order_id"]] = {
                "order_id": r["order_id"],
                "order_date": iso(r["order_date"]),
                "required_date": iso(r["required_date"]),
                "shipped_date": iso(r["shipped_date"]),
                "status": status,
                "customer_id": clean(r["customer_id"]),
                "customer_name": clean(r["customer_name"]),
                "shipper_name": clean(r["shipper_name"]),
                "item_count": 0,
                "subtotal": 0.0,
                "freight": money(r["freight"]),
                "shortage_count": 0,
            }
        if r["product_id"] is not None:
            o["item_count"] += 1
            o["subtotal"] += float(r["unit_price"]) * int(r["quantity"]) * (1 - float(r["discount"]))
            if shortfall(r["quantity"], r["units_in_stock"], o["status"], r["allocated_qty"]) > 0:
                o["shortage_count"] += 1

    result = []
    for o in orders.values():
        o["subtotal"] = money(o["subtotal"])
        o["total"] = money(o["subtotal"] + o["freight"])
        o["has_shortage"] = o["shortage_count"] > 0
        result.append(o)
    result.sort(key=lambda o: (o["order_date"] or "", o["order_id"]), reverse=True)
    return result


def get_order_header(db: DB, order_id: int) -> dict | None:
    return db.one(
        """
        SELECT o.order_id, o.employee_id, o.order_date, o.required_date, o.shipped_date, o.freight,
               o.ship_name, o.ship_address, o.ship_city, o.ship_postal_code, o.ship_country,
               c.customer_id, c.company_name, c.contact_name, c.phone AS customer_phone,
               c.address AS customer_address, c.city AS customer_city,
               c.postal_code AS customer_postal_code, c.country AS customer_country,
               s.shipper_id, s.company_name AS shipper_name, s.phone AS shipper_phone
        FROM orders o
        LEFT JOIN customers c ON c.customer_id = o.customer_id
        LEFT JOIN shippers s ON s.shipper_id = o.ship_via
        WHERE o.order_id = :id
        """,
        id=order_id,
    )


def get_order_items(db: DB, order_id: int, status: str) -> list[dict]:
    rows = db.all(
        """
        SELECT d.product_id, p.product_name, d.unit_price, d.quantity, d.discount, d.allocated_qty,
               p.units_in_stock, p.units_on_order, p.reorder_level, p.discontinued, p.restock_qty,
               (SELECT r.quantity FROM supply_requests r
                 WHERE r.product_id = d.product_id AND r.status = 'ordered') AS open_request_qty,
               sp.supplier_id, sp.company_name AS supplier_name,
               sp.contact_name AS supplier_contact, sp.phone AS supplier_phone,
               (SELECT MAX(rn.created_at) FROM restock_notifications rn
                 WHERE rn.order_id = d.order_id AND rn.product_id = d.product_id) AS notified_at
        FROM order_details d
        JOIN products p ON p.product_id = d.product_id
        LEFT JOIN suppliers sp ON sp.supplier_id = p.supplier_id
        WHERE d.order_id = :id
        ORDER BY d.product_id
        """,
        id=order_id,
    )
    items = []
    for r in rows:
        line_total = float(r["unit_price"]) * int(r["quantity"]) * (1 - float(r["discount"]))
        short = shortfall(r["quantity"], r["units_in_stock"], status, r["allocated_qty"])
        items.append({
            "product_id": r["product_id"],
            "product_name": clean(r["product_name"]),
            "unit_price": money(r["unit_price"]),
            "quantity": int(r["quantity"]),
            "allocated_qty": r["allocated_qty"],
            "discount": round(float(r["discount"]), 2),
            "line_total": money(line_total),
            "units_in_stock": int(r["units_in_stock"] or 0),
            "units_on_order": int(r["units_on_order"] or 0),
            "reorder_level": int(r["reorder_level"] or 0),
            "discontinued": bool(r["discontinued"]),
            "shortfall_qty": short,
            "is_shortage": short > 0,
            "total_shortage_qty": total_shortage(db, r["product_id"]) if short > 0 else 0,
            "restock_qty": r["restock_qty"],
            "open_request_qty": r["open_request_qty"],
            "notified_at": iso_dt(r["notified_at"]),
            "supplier": None if r["supplier_id"] is None else {
                "supplier_id": r["supplier_id"],
                "company_name": clean(r["supplier_name"]),
                "contact_name": clean(r["supplier_contact"]),
                "phone": clean(r["supplier_phone"]),
            },
        })
    return items


def customer_address(h: dict) -> str:
    parts = [h.get("customer_address"), h.get("customer_city"), h.get("customer_postal_code"), h.get("customer_country")]
    return ", ".join(clean(p) for p in parts if p)[:120]

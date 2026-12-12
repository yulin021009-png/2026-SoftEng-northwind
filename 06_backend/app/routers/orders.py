from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from ..db.router import DB, utcnow
from ..deps import get_db, require_active_employee
from ..services import (
    clean,
    customer_address,
    get_order_header,
    get_order_items,
    iso,
    iso_dt,
    money,
    order_status,
)
from ..stock import SupplyTooSmall, set_supply

router = APIRouter(tags=["訂單與補貨"])


def _load_own_order(db: DB, order_id: int, employee_id: int) -> dict:
    header = get_order_header(db, order_id)
    if header is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"找不到訂單 {order_id}")
    if header["employee_id"] != employee_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "這不是您承辦的訂單")
    return header


@router.get("/orders/{order_id}", summary="訂單明細＋客戶＋物流商＋商品庫存與缺貨數量")
def order_detail(order_id: int, emp: dict = Depends(require_active_employee), db: DB = Depends(get_db)):
    h = _load_own_order(db, order_id, emp["employee_id"])
    st = order_status(h["shipped_date"])
    items = get_order_items(db, order_id, st)
    subtotal = money(sum(i["line_total"] for i in items))
    freight = money(h["freight"])
    shipping = {
        "ship_name": clean(h["ship_name"]),
        "address": clean(h["ship_address"]),
        "city": clean(h["ship_city"]),
        "postal_code": clean(h["ship_postal_code"]),
        "country": clean(h["ship_country"]),
    }

    # 物流歷程：由訂單日期欄位推導
    timeline = [{"event": "訂單成立", "date": iso(h["order_date"]), "done": True}]
    if st == "shipped":
        timeline.append({"event": f"已交由 {clean(h['shipper_name']) or '物流商'} 出貨", "date": iso(h["shipped_date"]), "done": True})
    else:
        timeline.append({"event": "等待出貨", "date": None, "done": False})
    timeline.append({"event": "要求到貨日", "date": iso(h["required_date"]), "done": st == "shipped"})

    return {
        "order_id": h["order_id"],
        "status": st,
        "order_date": iso(h["order_date"]),
        "required_date": iso(h["required_date"]),
        "shipped_date": iso(h["shipped_date"]),
        "is_late": bool(h["shipped_date"] and h["required_date"] and iso(h["shipped_date"]) > iso(h["required_date"])),
        "customer": {
            "customer_id": clean(h["customer_id"]),
            "company_name": clean(h["company_name"]),
            "contact_name": clean(h["contact_name"]),
            "phone": clean(h["customer_phone"]),
            "address": customer_address(h),
        },
        "shipper": None if h["shipper_id"] is None else {
            "shipper_id": h["shipper_id"],
            "company_name": clean(h["shipper_name"]),
            "phone": clean(h["shipper_phone"]),
        },
        "shipping": shipping,
        "timeline": timeline,
        "items": items,
        "totals": {"subtotal": subtotal, "freight": freight, "total": money(subtotal + freight)},
        "has_shortage": any(i["is_shortage"] for i in items),
    }


class RestockIn(BaseModel):
    product_ids: list[int] | None = Field(
        None, description="要通知補貨的商品；省略則通知此訂單所有缺貨且尚未通知的商品"
    )
    quantities: dict[int, Annotated[int, Field(ge=1, le=10000)]] = Field(
        default_factory=dict,
        description="各商品的叫貨數量（product_id → 箱數），不可少於所有未出貨訂單的總缺貨量；省略則自動決定",
    )


@router.post(
    "/orders/{order_id}/restock-notifications",
    status_code=status.HTTP_201_CREATED,
    summary="對缺貨商品發送補貨通知（附客戶名稱、電話、地址）",
)
def create_restock_notifications(
    order_id: int,
    body: RestockIn | None = None,
    emp: dict = Depends(require_active_employee),
    db: DB = Depends(get_db),
):
    h = _load_own_order(db, order_id, emp["employee_id"])
    st = order_status(h["shipped_date"])
    if st != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "此訂單已出貨，不需補貨")

    items = get_order_items(db, order_id, st)
    wanted = set(body.product_ids) if body and body.product_ids else None
    if wanted is not None:
        unknown = wanted - {i["product_id"] for i in items}
        if unknown:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"商品 {sorted(unknown)} 不在此訂單中")

    candidates = [i for i in items if wanted is None or i["product_id"] in wanted]
    created, skipped = [], []
    now = utcnow()
    for item in candidates:
        if not item["is_shortage"]:
            skipped.append({"product_id": item["product_id"], "reason": "庫存足夠"})
            continue
        if item["notified_at"]:
            skipped.append({"product_id": item["product_id"], "reason": "已發送過補貨通知"})
            continue
        if item["supplier"] is None:
            skipped.append({"product_id": item["product_id"], "reason": "商品沒有供應商資料"})
            continue
        # 備援模式下庫存異動不會回寫 Neon，只記錄通知、不叫貨
        supply_qty = None
        if not db.failover:
            try:
                supply_qty = set_supply(
                    db, item["product_id"], body.quantities.get(item["product_id"]) if body else None
                )
            except SupplyTooSmall as exc:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST,
                    f"{item['product_name']} 至少要補 {exc.minimum} 箱，才能滿足所有未出貨訂單",
                ) from None
        row = db.one(
            """
            INSERT INTO restock_notifications (
                order_id, product_id, supplier_id, employee_id, ordered_qty, stock_qty, shortfall_qty,
                customer_name, contact_name, customer_phone, customer_address, status, sync_status, created_at
            ) VALUES (
                :order_id, :product_id, :supplier_id, :employee_id, :ordered_qty, :stock_qty, :shortfall_qty,
                :customer_name, :contact_name, :customer_phone, :customer_address, 'sent', :sync_status, :created_at
            )
            RETURNING notification_id
            """,
            order_id=order_id,
            product_id=item["product_id"],
            supplier_id=item["supplier"]["supplier_id"],
            employee_id=emp["employee_id"],
            ordered_qty=item["quantity"],
            stock_qty=item["units_in_stock"],
            shortfall_qty=item["shortfall_qty"],
            customer_name=clean(h["company_name"]) or "",
            contact_name=clean(h["contact_name"]),
            customer_phone=clean(h["customer_phone"]),
            customer_address=customer_address(h),
            sync_status="pending" if db.failover else "synced",
            created_at=db.ts(now),
        )
        created.append({
            "notification_id": row["notification_id"],
            "product_id": item["product_id"],
            "product_name": item["product_name"],
            "supplier": item["supplier"]["company_name"],
            "shortfall_qty": item["shortfall_qty"],
            "supply_qty": supply_qty,
        })

    if not created and not skipped:
        raise HTTPException(status.HTTP_409_CONFLICT, "此訂單沒有需要補貨的缺貨商品")
    return {
        "order_id": order_id,
        "created": created,
        "skipped": skipped,
        "database": db.source,
        "sync_status": "pending" if db.failover else "synced",
    }


@router.get("/restock-notifications", summary="查詢我發出的補貨通知紀錄")
def my_restock_notifications(
    order_id: int | None = Query(None, description="只看某張訂單"),
    emp: dict = Depends(require_active_employee),
    db: DB = Depends(get_db),
):
    sql = """
        SELECT rn.notification_id, rn.order_id, rn.product_id, p.product_name,
               rn.supplier_id, sp.company_name AS supplier_name, sp.phone AS supplier_phone,
               rn.ordered_qty, rn.stock_qty, rn.shortfall_qty,
               rn.customer_name, rn.contact_name, rn.customer_phone, rn.customer_address,
               rn.status, rn.sync_status, rn.created_at
        FROM restock_notifications rn
        LEFT JOIN products p ON p.product_id = rn.product_id
        LEFT JOIN suppliers sp ON sp.supplier_id = rn.supplier_id
        WHERE rn.employee_id = :id
    """
    params: dict = {"id": emp["employee_id"]}
    if order_id is not None:
        sql += " AND rn.order_id = :order_id"
        params["order_id"] = order_id
    sql += " ORDER BY rn.created_at DESC, rn.notification_id DESC"

    rows = db.all(sql, **params)
    items = [
        {**{k: clean(v) for k, v in r.items()}, "created_at": iso_dt(r["created_at"])}
        for r in rows
    ]
    return {"items": items, "total": len(items), "database": db.source}

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from ..db.router import DB
from ..deps import get_db, require_active_employee
from ..services import clean, iso_dt
from ..stock import LOW_STOCK, receive_supply, request_supply

router = APIRouter(tags=["庫存與叫貨"])


def _require_primary(db: DB) -> None:
    # 備援期間的庫存異動不會回寫 Neon，下次同步會被覆蓋
    if db.failover:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "目前使用備援資料庫，暫時無法異動庫存")


@router.get("/stock", summary="商品庫存、叫貨箱數與未到貨的叫貨單（停售商品只列出叫貨中的）")
def list_stock(_: dict = Depends(require_active_employee), db: DB = Depends(get_db)):
    rows = db.all(
        """
        SELECT p.product_id, p.product_name, p.units_in_stock, p.restock_qty,
               s.company_name AS supplier_name, s.phone AS supplier_phone,
               r.request_id, r.quantity AS request_qty, r.created_at
        FROM products p
        LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
        LEFT JOIN supply_requests r ON r.product_id = p.product_id AND r.status = 'ordered'
        WHERE p.discontinued = 0 OR r.request_id IS NOT NULL
        ORDER BY COALESCE(p.units_in_stock, 0), p.product_id
        """
    )
    return {
        "low_stock": LOW_STOCK,
        "items": [
            {
                "product_id": r["product_id"],
                "product_name": clean(r["product_name"]),
                "units_in_stock": int(r["units_in_stock"] or 0),
                "is_low": int(r["units_in_stock"] or 0) < LOW_STOCK,
                "restock_qty": r["restock_qty"],
                "supplier_name": clean(r["supplier_name"]),
                "supplier_phone": clean(r["supplier_phone"]),
                "open_request": None if r["request_id"] is None else {
                    "request_id": r["request_id"],
                    "quantity": r["request_qty"],
                    "created_at": iso_dt(r["created_at"]),
                },
            }
            for r in rows
        ],
    }


class RestockQtyIn(BaseModel):
    restock_qty: int = Field(ge=1, le=1000, description="庫存低於門檻時向供應商叫貨的箱數")


@router.put("/stock/{product_id}", summary="設定商品的叫貨箱數")
def set_restock_qty(
    product_id: int, body: RestockQtyIn,
    _: dict = Depends(require_active_employee), db: DB = Depends(get_db),
):
    _require_primary(db)
    row = db.one(
        "UPDATE products SET restock_qty = :qty WHERE product_id = :id RETURNING product_id, restock_qty",
        qty=body.restock_qty, id=product_id,
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"找不到商品 {product_id}")
    return row


@router.post("/stock/{product_id}/supply-requests", status_code=status.HTTP_201_CREATED, summary="對低庫存商品手動叫貨")
def create_supply_request(
    product_id: int, _: dict = Depends(require_active_employee), db: DB = Depends(get_db),
):
    _require_primary(db)
    row = request_supply(db, product_id)
    if row is None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"庫存未低於 {LOW_STOCK} 箱、已叫貨未到，或商品已停售")
    return row


@router.post("/supply-requests/{request_id}/receive", summary="到貨入庫，並優先補給等貨中的訂單")
def receive(
    request_id: int, emp: dict = Depends(require_active_employee), db: DB = Depends(get_db),
):
    _require_primary(db)
    req = db.one("SELECT product_id FROM supply_requests WHERE request_id = :id", id=request_id)
    if req is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"找不到叫貨單 {request_id}")
    result = receive_supply(db, request_id, req["product_id"], emp["employee_id"])
    if result is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "此叫貨單已到貨入庫")
    return result

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query

from ..db.router import DB
from ..deps import get_db, require_active_employee
from ..services import clean, list_employee_orders

router = APIRouter(prefix="/me", tags=["我的資料"])


@router.get("/territories", summary="查詢我管轄的轄區與所屬區域")
def my_territories(emp: dict = Depends(require_active_employee), db: DB = Depends(get_db)):
    rows = db.all(
        """
        SELECT r.region_id, r.region_description, t.territory_id, t.territory_description
        FROM employee_territories et
        JOIN territories t ON t.territory_id = et.territory_id
        JOIN region r ON r.region_id = t.region_id
        WHERE et.employee_id = :id
        ORDER BY r.region_id, t.territory_description
        """,
        id=emp["employee_id"],
    )
    regions: dict[int, dict] = {}
    for r in rows:
        region = regions.setdefault(r["region_id"], {
            "region_id": r["region_id"],
            "region_description": clean(r["region_description"]),
            "territories": [],
        })
        region["territories"].append({
            "territory_id": clean(r["territory_id"]),
            "territory_description": clean(r["territory_description"]),
        })
    return {
        "employee": {
            "employee_id": emp["employee_id"],
            "first_name": emp["first_name"],
            "last_name": emp["last_name"],
            "title": emp["title"],
        },
        "territory_count": len(rows),
        "regions": list(regions.values()),
    }


@router.get("/orders", summary="查詢我承辦的訂單列表（附 has_shortage）")
def my_orders(
    status: Literal["all", "pending", "shipped"] = Query("all", description="all / pending（未出貨）/ shipped（已出貨）"),
    shortage_only: bool = Query(False, description="只顯示有缺貨的訂單"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    emp: dict = Depends(require_active_employee),
    db: DB = Depends(get_db),
):
    orders = list_employee_orders(db, emp["employee_id"])
    summary = {
        "all": len(orders),
        "pending": sum(o["status"] == "pending" for o in orders),
        "shipped": sum(o["status"] == "shipped" for o in orders),
        "shortage": sum(o["has_shortage"] for o in orders),
    }
    if status != "all":
        orders = [o for o in orders if o["status"] == status]
    if shortage_only:
        orders = [o for o in orders if o["has_shortage"]]

    total = len(orders)
    start = (page - 1) * page_size
    return {
        "items": orders[start:start + page_size],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": max(1, -(-total // page_size)),
        "summary": summary,
    }

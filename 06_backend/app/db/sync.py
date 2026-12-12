"""同步排程：每小時把 Neon 資料全量複製到 SQLite 備援。

複製前會先把 SQLite 中 sync_status = 'pending' 的補貨通知（Neon 斷線期間建立的）回寫到 Neon。
"""

from __future__ import annotations

import logging
import threading
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text

from .router import DBRouter, utcnow

log = logging.getLogger("northwind.sync")

# 依外鍵相依順序排列
TABLES = [
    "region",
    "territories",
    "employees",
    "employee_territories",
    "employee_accounts",
    "customers",
    "shippers",
    "suppliers",
    "categories",
    "products",
    "orders",
    "order_details",
    "supply_requests",
    "restock_notifications",
]

RESTOCK_COLUMNS = [
    "order_id", "product_id", "supplier_id", "employee_id", "ordered_qty", "stock_qty",
    "shortfall_qty", "customer_name", "contact_name", "customer_phone", "customer_address",
    "status", "created_at",
]

_sync_lock = threading.Lock()


def _normalize(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, str):
        return value.rstrip()
    return value


def sync_now(router: DBRouter) -> dict:
    """執行一次同步，回傳結果摘要。"""
    if router.pg is None:
        return {"ok": False, "reason": "DATABASE_URL 未設定"}
    if not _sync_lock.acquire(blocking=False):
        return {"ok": False, "reason": "同步進行中"}
    try:
        if not router.check_neon():
            return {"ok": False, "reason": f"Neon 無法連線：{router.neon_error}"}

        counts: dict[str, int] = {}
        pushed = 0
        with router.pg.connect() as pg, router.sqlite.begin() as lite:
            # 先寫入一筆，取得 SQLite 寫入鎖，避免同步期間有其他寫入
            lite.execute(text("INSERT OR IGNORE INTO sync_meta (key, value) VALUES ('lock', '')"))

            pending = lite.execute(text(
                f"SELECT {', '.join(RESTOCK_COLUMNS)} FROM restock_notifications "
                "WHERE sync_status = 'pending' ORDER BY notification_id"
            )).all()
            if pending:
                with pg.begin():
                    pg.execute(
                        text(
                            f"INSERT INTO restock_notifications ({', '.join(RESTOCK_COLUMNS)}, sync_status) "
                            f"VALUES ({', '.join(':' + c for c in RESTOCK_COLUMNS)}, 'synced')"
                        ),
                        [dict(r._mapping) for r in pending],
                    )
                pushed = len(pending)

            for table in TABLES:
                cols = [r[1] for r in lite.exec_driver_sql(f"PRAGMA table_info({table})")]
                rows = pg.execute(text(f"SELECT {', '.join(cols)} FROM {table}")).all()
                lite.exec_driver_sql(f"DELETE FROM {table}")
                if rows:
                    lite.execute(
                        text(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})"),
                        [{c: _normalize(v) for c, v in zip(cols, r)} for r in rows],
                    )
                counts[table] = len(rows)

            synced_at = utcnow().isoformat(sep=" ")
            lite.execute(
                text(
                    "INSERT INTO sync_meta (key, value) VALUES ('last_sync_at', :v) "
                    "ON CONFLICT (key) DO UPDATE SET value = excluded.value"
                ),
                {"v": synced_at},
            )
        log.info("同步完成：回寫 %d 筆補貨通知，共複製 %d 筆資料", pushed, sum(counts.values()))
        return {"ok": True, "synced_at": synced_at, "pushed_notifications": pushed, "rows": counts}
    except Exception as exc:  # noqa: BLE001
        log.exception("同步失敗")
        return {"ok": False, "reason": str(exc).strip().splitlines()[0][:200]}
    finally:
        _sync_lock.release()

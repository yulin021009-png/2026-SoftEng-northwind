from __future__ import annotations

import os

from fastapi import APIRouter, Depends

from ..db.router import DBRouter
from ..deps import get_router
from ..services import iso_dt

router = APIRouter(tags=["系統"])


@router.get("/health", summary="Neon／SQLite 連線狀態與最後同步時間")
def health(dbr: DBRouter = Depends(get_router)):
    last_sync = dbr.last_sync_at()
    sqlite_ready = last_sync is not None
    neon_configured = dbr.pg is not None
    usable = (dbr.active == "neon" and bool(dbr.neon_ok)) or sqlite_ready
    if not usable:
        state = "down"
    elif neon_configured and dbr.active != "neon":
        state = "degraded"
    else:
        state = "ok"
    return {
        "status": state,
        "active_database": dbr.active,
        "neon": {
            "configured": neon_configured,
            "ok": dbr.neon_ok,
            "error": dbr.neon_error,
            "last_check_at": iso_dt(dbr.last_check_at),
        },
        "sqlite": {
            "ready": sqlite_ready,
            "path": os.path.basename(dbr.sqlite_path),
            "last_sync_at": iso_dt(last_sync),
        },
    }

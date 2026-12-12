"""Northwind 員工端後端（FastAPI）。

啟動：uvicorn app.main:app --reload
API 文件：http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import Settings, get_settings
from .db.router import DatabaseUnavailable, DBRouter
from .db.sync import sync_now
from .routers import auth, health, me, orders, stock

API_PREFIX = "/api/employee"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("northwind")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    if not settings.jwt_secret:
        settings.jwt_secret = secrets.token_urlsafe(32)
        log.warning("JWT_SECRET 未設定，已使用隨機金鑰（重啟後需重新登入）")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        dbr: DBRouter = app.state.db
        scheduler = None
        if settings.enable_scheduler:
            scheduler = BackgroundScheduler(timezone="UTC")
            scheduler.add_job(
                dbr.check_neon, "interval", seconds=settings.health_check_seconds,
                id="health_check", max_instances=1, coalesce=True,
                next_run_time=datetime.now(timezone.utc),
            )
            if dbr.pg is not None:
                scheduler.add_job(
                    sync_now, "interval", args=[dbr], minutes=settings.sync_interval_minutes,
                    id="sqlite_sync", max_instances=1, coalesce=True,
                    next_run_time=datetime.now(timezone.utc),
                )
            scheduler.start()
        yield
        if scheduler:
            scheduler.shutdown(wait=False)

    app = FastAPI(
        title="Northwind 員工端 API",
        version="1.0.0",
        description="員工登入、轄區與承辦訂單查詢、訂單明細與缺貨計算、補貨通知。資料庫以 Neon 為主、SQLite 為備援。",
        lifespan=lifespan,
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
    )
    app.state.settings = settings
    app.state.db = DBRouter(settings.database_url, settings.sqlite_path)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(DatabaseUnavailable)
    async def _db_unavailable(_: Request, exc: DatabaseUnavailable):
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    api = APIRouter(prefix=API_PREFIX)
    for r in (auth.router, me.router, orders.router, stock.router, health.router):
        api.include_router(r)
    app.include_router(api)
    return app


app = create_app()

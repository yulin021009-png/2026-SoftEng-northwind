"""DB Router：以 Neon 為主、SQLite 為備援。

- 健康檢查排程定期 `SELECT 1` 測試 Neon，失敗即切換到 SQLite，恢復後切回。
- 請求取得連線時若 Neon 連不上，也會立即切換並改用 SQLite。
- SQLite 必須至少完成過一次同步（sync_meta.last_sync_at）才可作為備援。
"""

from __future__ import annotations

import logging
import threading
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import Connection

log = logging.getLogger("northwind.db")

NEON = "neon"
SQLITE = "sqlite"
SQLITE_SCHEMA = Path(__file__).with_name("sqlite_schema.sql")
# 後來新增的欄位：CREATE TABLE IF NOT EXISTS 不會更新既有的備援檔，需另外補上
SQLITE_ADDED_COLUMNS = [
    ("products", "restock_qty", "INTEGER NOT NULL DEFAULT 20"),
    ("order_details", "allocated_qty", "INTEGER"),
]


class DatabaseUnavailable(Exception):
    """Neon 與 SQLite 備援皆無法使用。"""


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def to_sqlalchemy_url(url: str) -> str:
    for prefix in ("postgresql+psycopg://", "postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class DB:
    """單一交易內的查詢輔助物件，同時支援 PostgreSQL 與 SQLite。"""

    def __init__(self, conn: Connection, source: str, failover: bool):
        self.conn = conn
        self.source = source
        # True 表示 Neon 有設定但目前斷線，正在使用 SQLite 備援
        self.failover = failover

    def all(self, sql: str, **params: Any) -> list[dict]:
        return [dict(r._mapping) for r in self.conn.execute(text(sql), params)]

    def one(self, sql: str, **params: Any) -> dict | None:
        row = self.conn.execute(text(sql), params).first()
        return dict(row._mapping) if row else None

    def scalar(self, sql: str, **params: Any) -> Any:
        return self.conn.execute(text(sql), params).scalar()

    def execute(self, sql: str, **params: Any) -> None:
        self.conn.execute(text(sql), params)

    def ts(self, value: datetime | None) -> datetime | str | None:
        """依資料庫轉換時間參數（SQLite 以 ISO 文字儲存）。"""
        if value is None or self.source != SQLITE:
            return value
        return value.isoformat(sep=" ")


class DBRouter:
    def __init__(self, database_url: str, sqlite_path: str):
        self._lock = threading.Lock()
        self.pg: Engine | None = None
        if database_url:
            self.pg = create_engine(
                to_sqlalchemy_url(database_url),
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=5,
                pool_recycle=300,
                connect_args={"connect_timeout": 5},
            )

        Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)
        self.sqlite_path = sqlite_path
        self.sqlite = create_engine(
            f"sqlite:///{sqlite_path}",
            connect_args={"check_same_thread": False, "timeout": 15},
        )

        @event.listens_for(self.sqlite, "connect")
        def _sqlite_pragmas(dbapi_conn, _):  # noqa: ANN001
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()

        self._init_sqlite_schema()
        self.active = NEON if self.pg is not None else SQLITE
        self.neon_ok: bool | None = None
        self.neon_error: str | None = None
        self.last_check_at: datetime | None = None

    # ---------- SQLite ----------
    def _init_sqlite_schema(self) -> None:
        raw = self.sqlite.raw_connection()
        try:
            conn = raw.driver_connection
            conn.executescript(SQLITE_SCHEMA.read_text("utf-8"))
            for table, column, ddl in SQLITE_ADDED_COLUMNS:
                if column not in [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
            raw.commit()
        finally:
            raw.close()

    def last_sync_at(self) -> str | None:
        with self.sqlite.connect() as c:
            row = c.execute(text("SELECT value FROM sync_meta WHERE key = 'last_sync_at'")).first()
        return row[0] if row else None

    def sqlite_ready(self) -> bool:
        return self.last_sync_at() is not None

    # ---------- Neon ----------
    def _set_neon_state(self, ok: bool, error: str | None) -> None:
        with self._lock:
            self.neon_ok, self.neon_error, self.last_check_at = ok, error, utcnow()
            new_active = NEON if ok else SQLITE
            if self.pg is not None and new_active != self.active:
                if ok:
                    log.warning("Neon 已恢復，切回 Neon")
                else:
                    log.error("Neon 無法連線，切換至 SQLite 備援：%s", error)
                self.active = new_active

    def check_neon(self) -> bool:
        if self.pg is None:
            self._set_neon_state(False, "DATABASE_URL 未設定")
            return False
        try:
            with self.pg.connect() as c:
                c.execute(text("SELECT 1"))
        except Exception as exc:  # noqa: BLE001
            self._set_neon_state(False, str(exc).strip().splitlines()[0][:200])
            return False
        self._set_neon_state(True, None)
        return True

    # ---------- 交易 ----------
    @contextmanager
    def begin(self) -> Iterator[DB]:
        source = self.active
        conn: Connection | None = None
        if source == NEON:
            try:
                conn = self.pg.connect()  # type: ignore[union-attr]
            except Exception as exc:  # noqa: BLE001
                self._set_neon_state(False, str(exc).strip().splitlines()[0][:200])
                source = SQLITE
        if conn is None:
            if not self.sqlite_ready():
                raise DatabaseUnavailable("Neon 無法連線，且 SQLite 備援尚未同步任何資料")
            conn = self.sqlite.connect()

        try:
            trans = conn.begin()
            try:
                yield DB(conn, source, failover=source == SQLITE and self.pg is not None)
                trans.commit()
            except BaseException:
                trans.rollback()
                raise
        finally:
            conn.close()


def to_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def to_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    return datetime.fromisoformat(str(value)).replace(tzinfo=None)

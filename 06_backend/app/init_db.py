"""在 Neon 建立員工端資料表，並（選擇性）匯入 Northwind 資料集。

用法（於 06_backend 目錄）：
    python -m app.init_db                  # 建立員工端與庫存叫貨資料表（可重複執行）
    python -m app.init_db --with-northwind # 先匯入 Northwind 14 張表（會 DROP 既有同名資料表！）
    python -m app.init_db --sync           # 完成後立即同步一次到 SQLite 備援
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import create_engine, text

from .config import REPO_DIR, get_settings
from .db.router import DBRouter, to_sqlalchemy_url
from .db.sync import sync_now

SEED_DIR = REPO_DIR / "03_db_seed_and_rules"


def run_sql_file(engine, path) -> None:
    sql = path.read_text("utf-8")
    with engine.begin() as conn:
        conn.exec_driver_sql(sql)
    print(f"已執行 {path.relative_to(REPO_DIR)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--with-northwind", action="store_true", help="匯入 northwind.sql（會覆蓋既有同名資料表）")
    parser.add_argument("--sync", action="store_true", help="完成後同步到 SQLite 備援")
    args = parser.parse_args()

    settings = get_settings()
    if not settings.database_url:
        print("請先在 06_backend/.env 設定 DATABASE_URL", file=sys.stderr)
        return 1
    engine = create_engine(to_sqlalchemy_url(settings.database_url))

    if args.with_northwind:
        answer = input("這會 DROP 並重建 Northwind 資料表，確定嗎？(yes/no) ")
        if answer.strip().lower() != "yes":
            print("已取消")
            return 1
        run_sql_file(engine, SEED_DIR / "northwind.sql")
    run_sql_file(engine, SEED_DIR / "employee_schema.sql")
    run_sql_file(engine, SEED_DIR / "stock_schema.sql")

    with engine.connect() as conn:
        n = conn.execute(text(
            "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"
        )).scalar()
    print(f"public schema 目前共有 {n} 張資料表")

    if args.sync:
        result = sync_now(DBRouter(settings.database_url, settings.sqlite_path))
        print("同步結果：", result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

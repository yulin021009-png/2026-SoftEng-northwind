from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """後端設定，從環境變數或 06_backend/.env 讀取。"""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Neon 連線字串（postgresql://...）；留空則只用 SQLite（本機開發 / 測試）
    database_url: str = ""
    sqlite_path: str = str(BACKEND_DIR / "data" / "northwind_backup.db")

    # 留空時每次啟動隨機產生（重啟後舊 token 失效）
    jwt_secret: str = ""
    jwt_expire_minutes: int = 60

    sync_interval_minutes: int = 60
    health_check_seconds: int = 30
    enable_scheduler: bool = True

    max_failed_attempts: int = 5
    lock_minutes: int = 15

    # 逗號分隔
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""Uygulama ayarları. Değerler backend/.env dosyasından ya da ortam değişkenlerinden okunur."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str
    test_database_url: str | None = None
    app_name: str = "Sanal Gözlük API"
    review_rate_limit_per_minute: int = 10
    max_body_bytes: int = 8192


@lru_cache
def get_settings() -> Settings:
    return Settings()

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

    # Oturum (Aşama 11). Üretimde HTTPS arkasında SESSION_COOKIE_SECURE=true yapılmalı.
    session_days: int = 7
    session_cookie_name: str = "sg_session"
    session_cookie_secure: bool = False
    auth_rate_limit_per_minute: int = 10

    # Admin katalog yönetiminde seçilebilecek 2D gözlük görselleri (frontend public/glasses klasörü).
    glasses_assets_dir: Path = BACKEND_DIR.parent / "public" / "glasses"

    # ML yüz şekli modeli (Aşama 14). Dosya Git'te değildir; kurulum: backend/README.md → "ML modeli".
    ml_model_path: Path = BACKEND_DIR / "models" / "face_shape_svm.json"
    ml_rate_limit_per_minute: int = 120


@lru_cache
def get_settings() -> Settings:
    return Settings()

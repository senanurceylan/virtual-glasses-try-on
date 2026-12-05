"""Sanal Gözlük API.

Çalıştırma (backend klasöründen):  .venv/bin/uvicorn app.main:app --reload
Swagger: http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI

from app.config import get_settings
from app.routers import glasses, health

app = FastAPI(
    title=get_settings().app_name,
    version="0.1.0",
    description=(
        "Sanal gözlük deneme sisteminin katalog ve öneri verisi için backend. "
        "Kamera görüntüsü ya da yüz verisi bu API'ye gönderilmez ve saklanmaz."
    ),
)
app.include_router(health.router)
app.include_router(glasses.router)

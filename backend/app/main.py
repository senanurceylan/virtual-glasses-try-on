"""Sanal Gözlük API.

Çalıştırma (backend klasöründen):  .venv/bin/uvicorn app.main:app --reload
Swagger: http://127.0.0.1:8000/docs
"""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.routers import account, admin, glasses, health, recommendations
from app.security import SECURITY_HEADERS, cross_origin_write

log = logging.getLogger("sanal_gozluk")

app = FastAPI(
    title=get_settings().app_name,
    version="0.3.0",
    description=(
        "Sanal gözlük deneme sisteminin katalog, değerlendirme ve öneri kuralları backend'i. "
        "Kamera görüntüsü, yüz noktaları ya da yüz oranları bu API'ye gönderilmez ve saklanmaz. "
        "Misafirler katalog ve öneri kurallarını okuyabilir; puan/yorum ve favoriler için hesap gerekir. "
        "Oturum HttpOnly çerezle tutulur; admin uçları yalnızca admin rolüne açıktır."
    ),
)


@app.middleware("http")
async def guard(request: Request, call_next):
    # Büyük gövdeli istekleri işlemeden reddet (yorumlar en fazla 1000 karakter).
    length = request.headers.get("content-length")
    if length is not None and (not length.isdigit() or int(length) > get_settings().max_body_bytes):
        return JSONResponse(status_code=413, content={"detail": "İstek gövdesi çok büyük"})
    if cross_origin_write(request):
        return JSONResponse(status_code=403, content={"detail": "Başka bir siteden gelen istek reddedildi"})
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if request.url.path in ("/docs", "/redoc", "/openapi.json"):
        del response.headers["Cache-Control"]
    return response


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    # Ayrıntı (SQL, bağlantı adresi) istemciye sızdırılmaz; yalnızca sunucu günlüğüne yazılır.
    log.exception("Veri tabanı hatası: %s %s", request.method, request.url.path)
    return JSONResponse(status_code=503, content={"detail": "Veri tabanı şu anda kullanılamıyor"})


app.include_router(health.router)
app.include_router(glasses.router)
app.include_router(recommendations.router)
app.include_router(account.router)
app.include_router(admin.router)

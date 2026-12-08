"""Sanal Gözlük API.

Çalıştırma (backend klasöründen):  .venv/bin/uvicorn app.main:app --reload
Swagger: http://127.0.0.1:8000/docs
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.ml.service import load_model
from app.routers import account, admin, glasses, health, ml, recommendations
from app.security import SECURITY_HEADERS, cross_origin_write

log = logging.getLogger("sanal_gozluk")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ML modeli her istekte değil, başlangıçta BİR KEZ yüklenir. Yüklenemezse uygulama yine açılır.
    app.state.ml = load_model(get_settings().ml_model_path)
    yield


app = FastAPI(
    title=get_settings().app_name,
    version="0.4.0",
    lifespan=lifespan,
    description=(
        "Sanal gözlük deneme sisteminin katalog, değerlendirme ve öneri kuralları backend'i. "
        "Kamera görüntüsü ve yüz noktaları bu API'ye gönderilmez. İsteğe bağlı ML yüz şekli tahmini (/api/ml) "
        "yalnızca tarayıcıda hesaplanan 21 geometrik oranı alır; bunlar saklanmaz ve günlüğe yazılmaz. "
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


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Gönderilen değerler yanıtta geri yansıtılmaz (gizlilik: ör. ML özellikleri, parolalar). Ayrıca NaN/sonsuz
    # gibi JSON'a çevrilemeyen girdiler varsayılan işleyicide 500 hatasına yol açıyordu.
    detail = [{"loc": list(e.get("loc", ())), "msg": str(e.get("msg", "")), "type": str(e.get("type", ""))} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})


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
app.include_router(ml.router)

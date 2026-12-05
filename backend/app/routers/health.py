from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import DatabaseHealthResponse, HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse, summary="Uygulama ayakta mı?")
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get(
    "/db",
    response_model=DatabaseHealthResponse,
    summary="Veri tabanı bağlantısı",
    responses={503: {"description": "Veri tabanına bağlanılamadı"}},
)
def database_health(db: Session = Depends(get_db)) -> DatabaseHealthResponse:
    try:
        name = db.execute(text("SELECT current_database()")).scalar_one()
        revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Veri tabanına bağlanılamadı") from exc
    return DatabaseHealthResponse(status="ok", database=name, migration=revision)

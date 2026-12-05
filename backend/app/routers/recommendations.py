from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import RecommendationRules
from app.services.recommendations import load_rules

router = APIRouter(prefix="/api", tags=["recommendations"])


@router.get(
    "/recommendation-rules",
    response_model=RecommendationRules,
    summary="Yüz oranı tabanlı çerçeve öneri kuralları",
    description=(
        "Kurallar PostgreSQL'den okunur. Puan tarayıcıda hesaplanır; yüz oranları ve yüz verisi sunucuya gönderilmez."
    ),
)
def recommendation_rules(db: Session = Depends(get_db)) -> RecommendationRules:
    return load_rules(db)

"""Öneri servisi: yüz oranı tabanlı çerçeve öneri kurallarını PostgreSQL'den okur.

Puan hesabı bilinçli olarak tarayıcıda yapılır: yüz oranları kişisel yüz verisidir ve sunucuya
gönderilmez. Sunucu yalnızca kuralları (ağırlık, formül tanımı, açıklama metinleri) sağlar.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import RecommendationRule
from app.schemas import RecommendationRuleOut, RecommendationRules

SCORE_FORMULA = "clamp(50 + 18 * Σ weight·term, 0, 100)"
SIGNIFICANCE_THRESHOLD = 0.2


def load_rules(db: Session) -> RecommendationRules:
    rows = db.scalars(select(RecommendationRule).order_by(RecommendationRule.sort_order, RecommendationRule.id)).all()
    return RecommendationRules(
        rules=[RecommendationRuleOut.model_validate(r) for r in rows],
        score_formula=SCORE_FORMULA,
        significance_threshold=SIGNIFICANCE_THRESHOLD,
    )

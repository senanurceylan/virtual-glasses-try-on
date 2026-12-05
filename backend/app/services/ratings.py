"""Puan özeti hesapları (ortalama ve değerlendirme sayısı)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Review
from app.schemas import RatingSummary


def rating_summaries(db: Session, glasses_ids: list[int]) -> dict[int, RatingSummary]:
    if not glasses_ids:
        return {}
    rows = db.execute(
        select(Review.glasses_id, func.avg(Review.rating), func.count(Review.id))
        .where(Review.glasses_id.in_(glasses_ids))
        .group_by(Review.glasses_id)
    ).all()
    found = {gid: RatingSummary(average=round(float(avg), 2), count=n) for gid, avg, n in rows}
    return {gid: found.get(gid, RatingSummary(average=None, count=0)) for gid in glasses_ids}


def rating_summary(db: Session, glasses_id: int) -> RatingSummary:
    return rating_summaries(db, [glasses_id])[glasses_id]

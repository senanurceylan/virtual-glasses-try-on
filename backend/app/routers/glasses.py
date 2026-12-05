from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Glasses, Review
from app.schemas import GlassesDetail, GlassesSummary, RatingSummary

router = APIRouter(prefix="/api/glasses", tags=["glasses"])


def _ratings(db: Session, glasses_ids: list[int]) -> dict[int, RatingSummary]:
    rows = db.execute(
        select(Review.glasses_id, func.avg(Review.rating), func.count(Review.id))
        .where(Review.glasses_id.in_(glasses_ids))
        .group_by(Review.glasses_id)
    ).all()
    found = {gid: RatingSummary(average=round(float(avg), 2), count=n) for gid, avg, n in rows}
    return {gid: found.get(gid, RatingSummary(average=None, count=0)) for gid in glasses_ids}


def _summary_fields(g: Glasses, rating: RatingSummary) -> dict:
    return {
        "slug": g.slug,
        "name": g.name,
        "description": g.description,
        "image_path": g.image_path,
        "modes": g.modes,
        "material": g.rim["material"],
        "color": g.rim["color"],
        "rating": rating,
    }


@router.get("", response_model=list[GlassesSummary], summary="Gözlük kataloğunu listele")
def list_glasses(db: Session = Depends(get_db)) -> list[GlassesSummary]:
    items = db.scalars(select(Glasses).order_by(Glasses.sort_order, Glasses.id)).all()
    ratings = _ratings(db, [g.id for g in items])
    return [GlassesSummary(**_summary_fields(g, ratings[g.id])) for g in items]


@router.get(
    "/{slug}",
    response_model=GlassesDetail,
    summary="Gözlük detayı",
    responses={404: {"description": "Gözlük bulunamadı"}},
)
def get_glasses(slug: str, db: Session = Depends(get_db)) -> GlassesDetail:
    g = db.scalar(select(Glasses).where(Glasses.slug == slug))
    if g is None:
        raise HTTPException(status_code=404, detail="Gözlük bulunamadı")
    return GlassesDetail(
        **_summary_fields(g, _ratings(db, [g.id])[g.id]),
        anchors=g.anchors,
        lens=g.lens,
        bridge=g.bridge,
        rim=g.rim,
        traits=g.traits,
        double_bridge=g.double_bridge,
        hand_drawn_svg=g.hand_drawn_svg,
    )

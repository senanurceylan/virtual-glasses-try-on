from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Glasses, Review
from app.schemas import GlassesDetail, GlassesSummary, RatingSummary, ReviewCreate, ReviewCreated, ReviewList, ReviewOut
from app.security import limit_review_posts
from app.services.ratings import rating_summaries, rating_summary

router = APIRouter(prefix="/api", tags=["glasses"])

NOT_FOUND = {404: {"description": "Gözlük bulunamadı"}}


def _get_or_404(db: Session, slug: str) -> Glasses:
    g = db.scalar(select(Glasses).where(Glasses.slug == slug))
    if g is None:
        raise HTTPException(status_code=404, detail="Gözlük bulunamadı")
    return g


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


def _detail(g: Glasses, rating: RatingSummary) -> GlassesDetail:
    return GlassesDetail(
        **_summary_fields(g, rating),
        anchors=g.anchors,
        lens=g.lens,
        bridge=g.bridge,
        rim=g.rim,
        traits=g.traits,
        double_bridge=g.double_bridge,
        hand_drawn_svg=g.hand_drawn_svg,
    )


def _all_glasses(db: Session) -> list[Glasses]:
    return list(db.scalars(select(Glasses).order_by(Glasses.sort_order, Glasses.id)).all())


@router.get("/glasses", response_model=list[GlassesSummary], summary="Gözlük kataloğunu listele")
def list_glasses(db: Session = Depends(get_db)) -> list[GlassesSummary]:
    items = _all_glasses(db)
    ratings = rating_summaries(db, [g.id for g in items])
    return [GlassesSummary(**_summary_fields(g, ratings[g.id])) for g in items]


@router.get(
    "/catalog",
    response_model=list[GlassesDetail],
    summary="Tam katalog (frontend için tek istek)",
    description="Tüm gözlükleri 2D/3D çizim parametreleri ve puan özetiyle birlikte döndürür.",
)
def full_catalog(db: Session = Depends(get_db)) -> list[GlassesDetail]:
    items = _all_glasses(db)
    ratings = rating_summaries(db, [g.id for g in items])
    return [_detail(g, ratings[g.id]) for g in items]


@router.get("/glasses/{slug}", response_model=GlassesDetail, summary="Gözlük detayı", responses=NOT_FOUND)
def get_glasses(slug: str, db: Session = Depends(get_db)) -> GlassesDetail:
    g = _get_or_404(db, slug)
    return _detail(g, rating_summary(db, g.id))


@router.get(
    "/glasses/{slug}/rating",
    response_model=RatingSummary,
    summary="Ortalama puan ve değerlendirme sayısı",
    responses=NOT_FOUND,
)
def get_rating(slug: str, db: Session = Depends(get_db)) -> RatingSummary:
    return rating_summary(db, _get_or_404(db, slug).id)


@router.get(
    "/glasses/{slug}/reviews",
    response_model=ReviewList,
    summary="Gözlüğün yorumları (en yeni önce) ve puan özeti",
    responses=NOT_FOUND,
)
def list_reviews(
    slug: str,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100_000),
    db: Session = Depends(get_db),
) -> ReviewList:
    g = _get_or_404(db, slug)
    rows = db.scalars(
        select(Review).where(Review.glasses_id == g.id).order_by(Review.created_at.desc(), Review.id.desc()).limit(limit).offset(offset)
    ).all()
    return ReviewList(
        slug=g.slug,
        rating=rating_summary(db, g.id),
        items=[ReviewOut.model_validate(r) for r in rows],
        limit=limit,
        offset=offset,
    )


@router.post(
    "/glasses/{slug}/reviews",
    response_model=ReviewCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Puan ver / yorum ekle",
    description="1–5 arası puan ve isteğe bağlı yorum (en fazla 1000 karakter). Kimlik bilgisi alınmaz.",
    responses={**NOT_FOUND, 422: {"description": "Geçersiz puan veya yorum"}, 429: {"description": "Hız sınırı aşıldı"}},
    dependencies=[Depends(limit_review_posts)],
)
def create_review(slug: str, payload: ReviewCreate, db: Session = Depends(get_db)) -> ReviewCreated:
    g = _get_or_404(db, slug)
    review = Review(glasses_id=g.id, rating=payload.rating, comment=payload.comment)
    db.add(review)
    db.commit()
    db.refresh(review)
    return ReviewCreated(review=ReviewOut.model_validate(review), rating=rating_summary(db, g.id))

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.auth import current_user_optional, require_user
from app.database import get_db
from app.models import Glasses, Review, User
from app.schemas import (
    GlassesDetail,
    GlassesSummary,
    RatingSummary,
    ReviewCreate,
    ReviewCreated,
    ReviewList,
    ReviewOut,
    ReviewUpdate,
)
from app.security import limit_review_posts
from app.services.ratings import rating_summaries, rating_summary

router = APIRouter(prefix="/api", tags=["glasses"])

NOT_FOUND = {404: {"description": "Gözlük bulunamadı"}}
AUTH = {401: {"description": "Giriş gerekli"}}
ANONYMOUS = "Anonim"


def _get_or_404(db: Session, slug: str, *, include_inactive: bool = False) -> Glasses:
    query = select(Glasses).where(Glasses.slug == slug)
    if not include_inactive:
        query = query.where(Glasses.is_active.is_(True))
    g = db.scalar(query)
    if g is None:
        raise HTTPException(status_code=404, detail="Gözlük bulunamadı")
    return g


def review_out(r: Review, viewer: User | None = None) -> ReviewOut:
    return ReviewOut(
        id=r.id,
        rating=r.rating,
        comment=r.comment,
        created_at=r.created_at,
        updated_at=r.updated_at,
        author=r.user.display_name if r.user else ANONYMOUS,
        mine=viewer is not None and r.user_id == viewer.id,
    )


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
    """Katalog: yalnızca etkin gözlükler (pasife alınanlar admin listesinde görünür)."""
    return list(
        db.scalars(select(Glasses).where(Glasses.is_active.is_(True)).order_by(Glasses.sort_order, Glasses.id)).all()
    )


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
    viewer: User | None = Depends(current_user_optional),
) -> ReviewList:
    g = _get_or_404(db, slug)
    rows = db.scalars(
        select(Review)
        .options(selectinload(Review.user))
        .where(Review.glasses_id == g.id)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return ReviewList(
        slug=g.slug,
        rating=rating_summary(db, g.id),
        items=[review_out(r, viewer) for r in rows],
        limit=limit,
        offset=offset,
    )


@router.get(
    "/glasses/{slug}/reviews/mine",
    response_model=ReviewOut | None,
    summary="Oturumdaki kullanıcının bu gözlüğe yazdığı değerlendirme (yoksa null)",
    responses={**NOT_FOUND, **AUTH},
)
def my_review(slug: str, db: Session = Depends(get_db), user: User = Depends(require_user)) -> ReviewOut | None:
    g = _get_or_404(db, slug)
    r = db.scalar(select(Review).where(Review.glasses_id == g.id, Review.user_id == user.id))
    return review_out(r, user) if r else None


@router.post(
    "/glasses/{slug}/reviews",
    response_model=ReviewCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Puan ver / yorum ekle (giriş gerekli)",
    description=(
        "1–5 arası puan ve isteğe bağlı yorum (en fazla 1000 karakter). Her kullanıcı bir gözlüğe bir kez "
        "değerlendirme yazar; sonra düzenleyebilir ya da silebilir."
    ),
    responses={
        **NOT_FOUND,
        **AUTH,
        409: {"description": "Bu gözlüğü zaten değerlendirdiniz"},
        422: {"description": "Geçersiz puan veya yorum"},
        429: {"description": "Hız sınırı aşıldı"},
    },
    dependencies=[Depends(limit_review_posts)],
)
def create_review(
    slug: str, payload: ReviewCreate, db: Session = Depends(get_db), user: User = Depends(require_user)
) -> ReviewCreated:
    g = _get_or_404(db, slug)
    review = Review(glasses_id=g.id, user_id=user.id, rating=payload.rating, comment=payload.comment)
    db.add(review)
    try:
        db.commit()
    except IntegrityError as exc:  # uq_reviews_user_glasses
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Bu gözlüğü zaten değerlendirdiniz; mevcut değerlendirmenizi düzenleyebilirsiniz."
        ) from exc
    db.refresh(review)
    return ReviewCreated(review=review_out(review, user), rating=rating_summary(db, g.id))


def _review_or_404(db: Session, review_id: int) -> Review:
    r = db.get(Review, review_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Değerlendirme bulunamadı")
    return r


@router.patch(
    "/reviews/{review_id}",
    response_model=ReviewCreated,
    summary="Kendi değerlendirmesini düzenle",
    responses={**AUTH, 403: {"description": "Başkasının değerlendirmesi"}, 404: {"description": "Bulunamadı"}},
    dependencies=[Depends(limit_review_posts)],
)
def update_review(
    review_id: int, payload: ReviewUpdate, db: Session = Depends(get_db), user: User = Depends(require_user)
) -> ReviewCreated:
    r = _review_or_404(db, review_id)
    if r.user_id != user.id:
        raise HTTPException(status_code=403, detail="Yalnızca kendi değerlendirmenizi düzenleyebilirsiniz.")
    if "rating" in payload.model_fields_set:
        r.rating = payload.rating
    if "comment" in payload.model_fields_set:
        r.comment = payload.comment
    r.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(r)
    return ReviewCreated(review=review_out(r, user), rating=rating_summary(db, r.glasses_id))


@router.delete(
    "/reviews/{review_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Değerlendirmeyi sil (sahibi ya da admin)",
    responses={**AUTH, 403: {"description": "Başkasının değerlendirmesi"}, 404: {"description": "Bulunamadı"}},
)
def delete_review(review_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)) -> Response:
    r = _review_or_404(db, review_id)
    if r.user_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="Yalnızca kendi değerlendirmenizi silebilirsiniz.")
    db.delete(r)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

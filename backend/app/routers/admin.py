"""Admin uçları: istatistikler, katalog yönetimi, kullanıcılar ve yorum denetimi. Tümü admin rolü ister.

Katalog yönetimi mevcut 2D/3D varlıklarla uyumludur:
- 2D görsel yalnızca public/glasses altındaki mevcut PNG'lerden seçilebilir (1200×490, göz noktaları sabit).
- 3D model aynı parametrelerden (lens, bridge, rim) tarayıcıda üretilir; ek dosya gerekmez.
- Gözlükler silinmez, pasife alınır: yorum ve favoriler korunur, katalogdan gizlenir.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.auth import require_admin, revoke_all_sessions
from app.config import get_settings
from app.database import get_db
from app.models import Favorite, Glasses, Review, User
from app.routers.glasses import ANONYMOUS, _detail, _get_or_404
from app.schemas import (
    AdminGlasses,
    AdminReview,
    AdminReviewList,
    AdminStats,
    AdminUser,
    AdminUserList,
    AdminUserUpdate,
    AssetList,
    GlassesCreate,
    GlassesUpdate,
)
from app.services.ratings import rating_summaries

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
    responses={401: {"description": "Giriş gerekli"}, 403: {"description": "Yalnızca admin"}},
)


# ---------------------------------------------------------------- istatistikler


@router.get("/stats", response_model=AdminStats, summary="Toplam kullanıcı, gözlük, yorum ve ortalama puan")
def stats(db: Session = Depends(get_db)) -> AdminStats:
    count = lambda q: db.scalar(q) or 0  # noqa: E731
    avg = db.scalar(select(func.avg(Review.rating)))
    return AdminStats(
        users_total=count(select(func.count()).select_from(User)),
        users_active=count(select(func.count()).select_from(User).where(User.is_active.is_(True))),
        admins=count(select(func.count()).select_from(User).where(User.role == "admin")),
        glasses_total=count(select(func.count()).select_from(Glasses)),
        glasses_active=count(select(func.count()).select_from(Glasses).where(Glasses.is_active.is_(True))),
        reviews_total=count(select(func.count()).select_from(Review)),
        average_rating=round(float(avg), 2) if avg is not None else None,
        favorites_total=count(select(func.count()).select_from(Favorite)),
    )


# ---------------------------------------------------------------- katalog


def available_images() -> list[str]:
    folder = get_settings().glasses_assets_dir
    if not folder.is_dir():
        return []
    return sorted(f"/glasses/{p.name}" for p in folder.glob("*.png") if p.is_file())


def _check_image(path: str) -> None:
    if path not in available_images():
        raise HTTPException(
            status_code=422,
            detail="Görsel bulunamadı. public/glasses altındaki mevcut PNG'lerden birini seçin.",
        )


def _admin_glasses(db: Session, items: list[Glasses]) -> list[AdminGlasses]:
    ids = [g.id for g in items]
    ratings = rating_summaries(db, ids)
    favs = dict(
        db.execute(select(Favorite.glasses_id, func.count()).where(Favorite.glasses_id.in_(ids)).group_by(Favorite.glasses_id)).all()
    ) if ids else {}
    return [
        AdminGlasses(
            **_detail(g, ratings[g.id]).model_dump(),
            is_active=g.is_active,
            sort_order=g.sort_order,
            favorites=favs.get(g.id, 0),
            created_at=g.created_at,
            updated_at=g.updated_at,
        )
        for g in items
    ]


def _style_columns(data: dict) -> dict:
    """Pydantic alanlarını tablo kolonlarına çevirir (iç içe nesneler JSONB; boş isteğe bağlı alanlar atlanır)."""
    out = {}
    for key, value in data.items():
        if key in ("lens", "rim") and value is not None:
            value = {k: v for k, v in value.items() if v is not None}
        out[key] = value
    return out


@router.get("/assets", response_model=AssetList, summary="Seçilebilir 2D gözlük görselleri")
def assets() -> AssetList:
    return AssetList(images=available_images())


@router.get("/glasses", response_model=list[AdminGlasses], summary="Tüm gözlükler (pasifler dahil)")
def list_all_glasses(db: Session = Depends(get_db)) -> list[AdminGlasses]:
    items = list(db.scalars(select(Glasses).order_by(Glasses.sort_order, Glasses.id)).all())
    return _admin_glasses(db, items)


@router.post(
    "/glasses",
    response_model=AdminGlasses,
    status_code=status.HTTP_201_CREATED,
    summary="Gözlük ekle",
    responses={409: {"description": "Slug kullanımda"}, 422: {"description": "Geçersiz parametre veya görsel"}},
)
def create_glasses(payload: GlassesCreate, db: Session = Depends(get_db)) -> AdminGlasses:
    _check_image(payload.image_path)
    data = _style_columns(payload.model_dump())
    if data["sort_order"] is None:
        data["sort_order"] = (db.scalar(select(func.max(Glasses.sort_order))) or 0) + 1
    g = Glasses(**data)
    db.add(g)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Bu kısa adla (slug) bir gözlük zaten var.") from exc
    db.refresh(g)
    return _admin_glasses(db, [g])[0]


@router.patch(
    "/glasses/{slug}",
    response_model=AdminGlasses,
    summary="Gözlüğü düzenle / pasife al / etkinleştir",
    responses={404: {"description": "Gözlük bulunamadı"}, 422: {"description": "Geçersiz parametre veya görsel"}},
)
def update_glasses(slug: str, payload: GlassesUpdate, db: Session = Depends(get_db)) -> AdminGlasses:
    g = _get_or_404(db, slug, include_inactive=True)
    data = _style_columns(payload.model_dump(include=payload.model_fields_set))
    if "image_path" in data:
        _check_image(data["image_path"])
    for key, value in data.items():
        setattr(g, key, value)
    db.commit()
    db.refresh(g)
    return _admin_glasses(db, [g])[0]


# ---------------------------------------------------------------- kullanıcılar


def _escape_like(text: str) -> str:
    """LIKE joker karakterlerini (% _) düz metin olarak aratır."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.get("/users", response_model=AdminUserList, summary="Kullanıcıları listele (e-posta/ad araması)")
def list_users(
    q: str | None = Query(None, max_length=100),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=100_000),
    db: Session = Depends(get_db),
) -> AdminUserList:
    where = []
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip().lower())}%"
        where.append(or_(User.email.like(pattern, escape="\\"), func.lower(User.display_name).like(pattern, escape="\\")))
    total = db.scalar(select(func.count()).select_from(User).where(*where)) or 0
    reviews = select(func.count()).where(Review.user_id == User.id).correlate(User).scalar_subquery()
    favorites = select(func.count()).where(Favorite.user_id == User.id).correlate(User).scalar_subquery()
    rows = db.execute(
        select(User, reviews, favorites).where(*where).order_by(User.created_at.desc(), User.id.desc()).limit(limit).offset(offset)
    ).all()
    return AdminUserList(
        items=[
            AdminUser(
                id=u.id,
                email=u.email,
                display_name=u.display_name,
                role=u.role,
                is_active=u.is_active,
                created_at=u.created_at,
                last_login_at=u.last_login_at,
                reviews=nr,
                favorites=nf,
            )
            for u, nr, nf in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/users/{user_id}",
    response_model=AdminUser,
    summary="Kullanıcıyı pasife al / etkinleştir",
    description="Pasife alınan kullanıcının tüm oturumları hemen kapatılır; hesap ve yorumları silinmez.",
    responses={400: {"description": "Admin kendi hesabını pasife alamaz"}, 404: {"description": "Kullanıcı bulunamadı"}},
)
def update_user(
    user_id: int, payload: AdminUserUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> AdminUser:
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı")
    if u.id == admin.id and not payload.is_active:
        raise HTTPException(status_code=400, detail="Kendi hesabınızı pasife alamazsınız.")
    u.is_active = payload.is_active
    if not payload.is_active:
        revoke_all_sessions(db, u.id)
    db.commit()
    db.refresh(u)
    nr = db.scalar(select(func.count()).select_from(Review).where(Review.user_id == u.id)) or 0
    nf = db.scalar(select(func.count()).select_from(Favorite).where(Favorite.user_id == u.id)) or 0
    return AdminUser(
        id=u.id,
        email=u.email,
        display_name=u.display_name,
        role=u.role,
        is_active=u.is_active,
        created_at=u.created_at,
        last_login_at=u.last_login_at,
        reviews=nr,
        favorites=nf,
    )


# ---------------------------------------------------------------- yorum denetimi


@router.get("/reviews", response_model=AdminReviewList, summary="Son değerlendirmeler (silmek için DELETE /api/reviews/{id})")
def list_reviews(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=100_000),
    db: Session = Depends(get_db),
) -> AdminReviewList:
    total = db.scalar(select(func.count()).select_from(Review)) or 0
    rows = db.scalars(
        select(Review)
        .options(selectinload(Review.user), selectinload(Review.glasses))
        .order_by(Review.created_at.desc(), Review.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return AdminReviewList(
        items=[
            AdminReview(
                id=r.id,
                glasses_slug=r.glasses.slug,
                glasses_name=r.glasses.name,
                author=r.user.display_name if r.user else ANONYMOUS,
                user_id=r.user_id,
                rating=r.rating,
                comment=r.comment,
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
            for r in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )

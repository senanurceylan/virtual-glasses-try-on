"""Hesap uçları: kayıt, giriş, çıkış, oturum bilgisi, profil ve favoriler.

Misafirler bu uçlara ihtiyaç duymaz: kamera, gözlük deneme, yüz şekli analizi ve öneriler girişsiz çalışır.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import current_user_optional, end_session, require_user, start_session
from app.database import get_db
from app.models import Favorite, Glasses, Review, User
from app.passwords import dummy_verify, hash_password, verify_password
from app.routers.glasses import _get_or_404, _summary_fields
from app.schemas import (
    FavoriteList,
    GlassesSummary,
    LoginRequest,
    MyReview,
    Profile,
    RegisterRequest,
    SessionInfo,
    UserOut,
)
from app.security import limit_auth_attempts
from app.services.ratings import rating_summaries

router = APIRouter(prefix="/api", tags=["account"])

AUTH = {401: {"description": "Giriş gerekli"}}
BAD_LOGIN = "E-posta veya parola hatalı."


@router.get("/auth/me", response_model=SessionInfo, summary="Oturumdaki kullanıcı (misafirse user=null)")
def me(user: User | None = Depends(current_user_optional)) -> SessionInfo:
    return SessionInfo(user=UserOut.model_validate(user) if user else None)


@router.post(
    "/auth/register",
    response_model=SessionInfo,
    status_code=status.HTTP_201_CREATED,
    summary="Kayıt ol (rol her zaman 'user'; admin yalnızca komut satırından oluşturulur)",
    responses={409: {"description": "E-posta kayıtlı"}, 422: {"description": "Geçersiz bilgi"}, 429: {"description": "Hız sınırı"}},
    dependencies=[Depends(limit_auth_attempts)],
)
def register(payload: RegisterRequest, response: Response, db: Session = Depends(get_db)) -> SessionInfo:
    user = User(
        email=payload.email,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
        role="user",
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:  # uq_users_email
        db.rollback()
        raise HTTPException(status_code=409, detail="Bu e-posta adresiyle zaten bir hesap var.") from exc
    start_session(db, user, response)
    db.refresh(user)
    return SessionInfo(user=UserOut.model_validate(user))


@router.post(
    "/auth/login",
    response_model=SessionInfo,
    summary="Giriş yap",
    responses={401: {"description": "E-posta veya parola hatalı"}, 403: {"description": "Hesap pasif"}, 429: {"description": "Hız sınırı"}},
    dependencies=[Depends(limit_auth_attempts)],
)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> SessionInfo:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None:
        dummy_verify(payload.password)  # bulunamayan e-posta da aynı sürede yanıtlansın
        raise HTTPException(status_code=401, detail=BAD_LOGIN)
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail=BAD_LOGIN)
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Hesabınız pasife alınmış. Lütfen yöneticiyle iletişime geçin.")
    start_session(db, user, response)
    return SessionInfo(user=UserOut.model_validate(user))


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Çıkış yap (oturum sunucuda silinir)")
def logout(request: Request, db: Session = Depends(get_db)) -> Response:
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    end_session(db, request, response)
    return response


def _favorite_glasses(db: Session, user: User) -> list[Glasses]:
    return list(
        db.scalars(
            select(Glasses)
            .join(Favorite, Favorite.glasses_id == Glasses.id)
            .where(Favorite.user_id == user.id, Glasses.is_active.is_(True))
            .order_by(Favorite.created_at.desc(), Glasses.id)
        ).all()
    )


@router.get("/me/profile", response_model=Profile, summary="Profil: hesap bilgisi, favoriler, değerlendirmeler", responses=AUTH)
def profile(db: Session = Depends(get_db), user: User = Depends(require_user)) -> Profile:
    favorites = _favorite_glasses(db, user)
    ratings = rating_summaries(db, [g.id for g in favorites])
    rows = db.execute(
        select(Review, Glasses)
        .join(Glasses, Glasses.id == Review.glasses_id)
        .where(Review.user_id == user.id)
        .order_by(Review.created_at.desc(), Review.id.desc())
    ).all()
    return Profile(
        user=UserOut.model_validate(user),
        favorites=[GlassesSummary(**_summary_fields(g, ratings[g.id])) for g in favorites],
        reviews=[
            MyReview(
                id=r.id,
                glasses_slug=g.slug,
                glasses_name=g.name,
                glasses_active=g.is_active,
                rating=r.rating,
                comment=r.comment,
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
            for r, g in rows
        ],
    )


@router.get("/me/favorites", response_model=FavoriteList, summary="Favori gözlüklerin slug listesi", responses=AUTH)
def favorites(db: Session = Depends(get_db), user: User = Depends(require_user)) -> FavoriteList:
    return FavoriteList(slugs=[g.slug for g in _favorite_glasses(db, user)])


@router.put(
    "/me/favorites/{slug}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Favorilere ekle (tekrar eklemek hata vermez)",
    responses={**AUTH, 404: {"description": "Gözlük bulunamadı"}},
)
def add_favorite(slug: str, db: Session = Depends(get_db), user: User = Depends(require_user)) -> Response:
    g = _get_or_404(db, slug)
    db.execute(insert(Favorite).values(user_id=user.id, glasses_id=g.id).on_conflict_do_nothing())
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/me/favorites/{slug}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Favorilerden çıkar",
    responses={**AUTH, 404: {"description": "Gözlük bulunamadı"}},
)
def remove_favorite(slug: str, db: Session = Depends(get_db), user: User = Depends(require_user)) -> Response:
    g = _get_or_404(db, slug, include_inactive=True)
    db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.glasses_id == g.id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

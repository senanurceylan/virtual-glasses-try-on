"""Oturum yönetimi ve yetki bağımlılıkları.

- Girişte 256 bit rastgele bir anahtar üretilir; tarayıcıya HttpOnly + SameSite=Strict çerez olarak verilir.
  Veri tabanına yalnızca SHA-256 özeti yazılır: veri tabanı sızsa bile oturum anahtarları ele geçmez.
- Oturumlar sunucu tarafında tutulduğu için çıkışta ya da hesap pasife alındığında anında geçersiz olur.
- Çerez JavaScript'ten okunamaz (XSS ile çalınamaz); SameSite=Strict ve Origin denetimi CSRF'e karşı korur.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User, UserSession

COOKIE_PATH = "/api"


def _now() -> datetime:
    return datetime.now(UTC)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def start_session(db: Session, user: User, response: Response) -> None:
    settings = get_settings()
    token = secrets.token_urlsafe(32)
    now = _now()
    # Süresi dolmuş eski oturumları temizle (tablo büyümesin).
    db.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at <= now))
    db.add(UserSession(user_id=user.id, token_hash=token_hash(token), expires_at=now + timedelta(days=settings.session_days)))
    user.last_login_at = now
    db.commit()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=settings.session_days * 24 * 3600,
        path=COOKIE_PATH,
        httponly=True,
        samesite="strict",
        secure=settings.session_cookie_secure,
    )


def end_session(db: Session, request: Request, response: Response) -> None:
    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        db.execute(delete(UserSession).where(UserSession.token_hash == token_hash(token)))
        db.commit()
    response.delete_cookie(settings.session_cookie_name, path=COOKIE_PATH, httponly=True, samesite="strict")


def revoke_all_sessions(db: Session, user_id: int) -> None:
    db.execute(delete(UserSession).where(UserSession.user_id == user_id))


def current_user_optional(request: Request, db: Session = Depends(get_db)) -> User | None:
    """Geçerli oturum varsa kullanıcıyı, yoksa None döndürür (misafir)."""
    token = request.cookies.get(get_settings().session_cookie_name)
    if not token or len(token) > 128:
        return None
    row = db.execute(
        select(User, UserSession.expires_at)
        .join(UserSession, UserSession.user_id == User.id)
        .where(UserSession.token_hash == token_hash(token))
    ).first()
    if row is None:
        return None
    user, expires_at = row
    if expires_at <= _now() or not user.is_active:
        return None
    return user


def require_user(user: User | None = Depends(current_user_optional)) -> User:
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bu işlem için giriş yapmalısınız.")
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Bu işlem yalnızca yöneticiler içindir.")
    return user

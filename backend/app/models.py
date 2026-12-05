"""Veri tabanı tabloları.

Kamera görüntüsü, yüz noktası ya da kişisel yüz verisi saklayan bir tablo bilinçli olarak yoktur.
Kullanıcı tablosu yalnızca hesap bilgisi (e-posta, görünen ad, parola özeti, rol) tutar; parola düz metin
olarak hiçbir yerde saklanmaz, oturum anahtarı da yalnızca SHA-256 özeti olarak saklanır.
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

ROLES = ("admin", "user")

from app.database import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Glasses(TimestampMixin, Base):
    """Gözlük kataloğu. Alanlar frontend'deki parametrik tanımın (frameStyles.js) birebir karşılığıdır."""

    __tablename__ = "glasses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    image_path: Mapped[str] = mapped_column(String(255), nullable=False)
    modes: Mapped[list[str]] = mapped_column(ARRAY(String(8)), nullable=False)
    anchors: Mapped[dict] = mapped_column(JSONB, nullable=False)
    lens: Mapped[dict] = mapped_column(JSONB, nullable=False)
    bridge: Mapped[float] = mapped_column(Float, nullable=False)
    rim: Mapped[dict] = mapped_column(JSONB, nullable=False)
    traits: Mapped[dict] = mapped_column(JSONB, nullable=False)
    double_bridge: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    hand_drawn_svg: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    # Pasif gözlükler katalogda görünmez; kayıt ve yorumları silinmez (admin yeniden etkinleştirebilir).
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)

    reviews: Mapped[list["Review"]] = relationship(back_populates="glasses", cascade="all, delete-orphan")


class User(TimestampMixin, Base):
    """Hesap. E-posta küçük harfe çevrilmiş olarak saklanır; parola yalnızca scrypt özeti olarak tutulur."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('admin', 'user')", name="ck_users_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(50), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False, server_default="user", default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserSession(Base):
    """Sunucu tarafı oturum. Tarayıcıdaki çerezde rastgele anahtar, burada yalnızca SHA-256 özeti tutulur."""

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped[User] = relationship(back_populates="sessions")


class Favorite(Base):
    """Kullanıcının favori gözlükleri (kullanıcı + gözlük çifti tekildir)."""

    __tablename__ = "favorites"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    glasses_id: Mapped[int] = mapped_column(ForeignKey("glasses.id", ondelete="CASCADE"), primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Review(Base):
    """Gözlük puanı ve yorumu.

    user_id: yorumu yazan hesap. Aşama 11'den önceki anonim yorumlar ve silinen hesapların yorumları için NULL.
    Bir kullanıcı bir gözlüğe en fazla bir değerlendirme yazar (kısmi benzersiz indeks).
    """

    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating_range"),
        Index(
            "uq_reviews_user_glasses",
            "user_id",
            "glasses_id",
            unique=True,
            postgresql_where=text("user_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    glasses_id: Mapped[int] = mapped_column(ForeignKey("glasses.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    comment: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    glasses: Mapped[Glasses] = relationship(back_populates="reviews")
    user: Mapped[User | None] = relationship()


class RecommendationRule(TimestampMixin, Base):
    """Yüz oranlarına göre çerçeve öneri kuralları (src/core/recommendations.js).

    Puan frontend'de hesaplanır: puan = 50 + 18 · Σ (weight · term), 0–100 arasına sınırlanır.
    positive_* metinleri yüz tanımlayıcısı > 0 iken, negative_* metinleri ≤ 0 iken kullanılır.
    """

    __tablename__ = "recommendation_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False)
    face_descriptor: Mapped[str] = mapped_column(String(32), nullable=False)
    descriptor_formula: Mapped[str] = mapped_column(Text, nullable=False)
    frame_term_formula: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    positive_face_reason: Mapped[str] = mapped_column(Text, nullable=False)
    positive_face_caution: Mapped[str] = mapped_column(Text, nullable=False)
    negative_face_reason: Mapped[str] = mapped_column(Text, nullable=False)
    negative_face_caution: Mapped[str] = mapped_column(Text, nullable=False)

"""Veri tabanı tabloları.

Kamera görüntüsü, yüz noktası ya da kişisel yüz verisi saklayan bir tablo bilinçli olarak yoktur.
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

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

    reviews: Mapped[list["Review"]] = relationship(back_populates="glasses", cascade="all, delete-orphan")


class Review(Base):
    """Gözlük puanı ve yorumu. Kullanıcı sistemi olmadığı için kimlik bilgisi tutulmaz."""

    __tablename__ = "reviews"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating_range"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    glasses_id: Mapped[int] = mapped_column(ForeignKey("glasses.id", ondelete="CASCADE"), index=True, nullable=False)
    rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    comment: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    glasses: Mapped[Glasses] = relationship(back_populates="reviews")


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

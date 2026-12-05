"""API istek/yanıt şemaları (Pydantic). İstek şemaları bilinmeyen alanları reddeder."""

import unicodedata
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

COMMENT_MAX = 1000


class HealthResponse(BaseModel):
    status: str = Field(examples=["ok"])


class DatabaseHealthResponse(BaseModel):
    status: str = Field(examples=["ok"])
    database: str = Field(examples=["sanal_gozluk"])
    migration: str | None = Field(description="Uygulanmış Alembic revizyonu", examples=["0001_initial"])


class RatingSummary(BaseModel):
    average: float | None = Field(description="Ortalama puan (1–5); yorum yoksa null", examples=[4.5])
    count: int = Field(description="Değerlendirme sayısı", examples=[2])


class GlassesSummary(BaseModel):
    slug: str = Field(examples=["classic-black"])
    name: str = Field(examples=["Wayfarer"])
    description: str
    image_path: str = Field(examples=["/glasses/classic-black.png"])
    modes: list[str] = Field(examples=[["2d", "3d"]])
    material: str = Field(examples=["acetate"])
    color: str = Field(examples=["#111113"])
    rating: RatingSummary


class GlassesDetail(GlassesSummary):
    anchors: dict
    lens: dict
    bridge: float
    rim: dict
    traits: dict
    double_bridge: bool
    hand_drawn_svg: bool


class ReviewCreate(BaseModel):
    """Yeni değerlendirme. Kimlik bilgisi alınmaz; yalnızca puan ve isteğe bağlı yorum."""

    model_config = ConfigDict(extra="forbid")

    rating: int = Field(ge=1, le=5, strict=True, description="1–5 arası tam sayı", examples=[5])
    comment: str | None = Field(default=None, max_length=COMMENT_MAX, examples=["Yüzüme çok yakıştı."])

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = unicodedata.normalize("NFC", value).strip()
        if any(unicodedata.category(ch) == "Cc" and ch not in "\n\t" for ch in value):
            raise ValueError("Yorum kontrol karakteri içeremez")
        return value or None


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rating: int
    comment: str | None
    created_at: datetime


class ReviewList(BaseModel):
    slug: str
    rating: RatingSummary
    items: list[ReviewOut] = Field(description="En yeni yorumlar önce")
    limit: int
    offset: int


class ReviewCreated(BaseModel):
    review: ReviewOut
    rating: RatingSummary = Field(description="Yeni yorumla güncellenmiş özet")


class RecommendationRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str = Field(examples=["contrast"])
    sort_order: int
    weight: float = Field(examples=[1.3])
    face_descriptor: str = Field(examples=["angularity"])
    descriptor_formula: str
    frame_term_formula: str
    description: str
    positive_face_reason: str
    positive_face_caution: str
    negative_face_reason: str
    negative_face_caution: str


class RecommendationRules(BaseModel):
    rules: list[RecommendationRuleOut]
    score_formula: str = Field(examples=["clamp(50 + 18 * Σ weight·term, 0, 100)"])
    significance_threshold: float = Field(examples=[0.2])

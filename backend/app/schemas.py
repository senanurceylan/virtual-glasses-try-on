"""API istek/yanıt şemaları (Pydantic). İstek şemaları bilinmeyen alanları reddeder."""

import re
import unicodedata
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

COMMENT_MAX = 1000
PASSWORD_MIN = 8
PASSWORD_MAX = 128
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
SLUG_RE = r"^[a-z0-9]+(-[a-z0-9]+)*$"
IMAGE_PATH_RE = r"^/glasses/[a-z0-9]+(-[a-z0-9]+)*\.png$"
COLOR_RE = r"^#[0-9a-fA-F]{6}$"


def clean_text(value: str | None, field: str) -> str | None:
    """NFC'ye çevirir, baş/son boşlukları atar, kontrol karakterlerini reddeder; boş metin None olur."""
    if value is None:
        return None
    value = unicodedata.normalize("NFC", value).strip()
    if any(unicodedata.category(ch) == "Cc" and ch not in "\n\t" for ch in value):
        raise ValueError(f"{field} kontrol karakteri içeremez")
    return value or None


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
        return clean_text(value, "Yorum")


class ReviewUpdate(BaseModel):
    """Kendi değerlendirmesini düzenleme: gönderilen alanlar değişir. comment=null yorumu kaldırır."""

    model_config = ConfigDict(extra="forbid")

    rating: int | None = Field(default=None, ge=1, le=5, strict=True)
    comment: str | None = Field(default=None, max_length=COMMENT_MAX)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        return clean_text(value, "Yorum")

    @model_validator(mode="after")
    def not_empty(self):
        if not self.model_fields_set:
            raise ValueError("Değiştirilecek alan yok")
        if "rating" in self.model_fields_set and self.rating is None:
            raise ValueError("Puan boş olamaz")
        return self


class ReviewOut(BaseModel):
    id: int
    rating: int
    comment: str | None
    created_at: datetime
    updated_at: datetime | None = None
    author: str = Field(description="Yazanın görünen adı; Aşama 11 öncesi anonim yorumlarda 'Anonim'", examples=["Sena"])
    mine: bool = Field(default=False, description="Oturumdaki kullanıcının kendi yorumu mu")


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


# ---------------------------------------------------------------- Aşama 11: hesaplar


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=254, examples=["ornek@eposta.com"])
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)
    display_name: str = Field(min_length=2, max_length=50, examples=["Sena"])

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_RE.match(value):
            raise ValueError("Geçerli bir e-posta adresi girin")
        return value

    @field_validator("display_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = clean_text(value, "Ad") or ""
        if "\n" in value or "\t" in value or len(value) < 2:
            raise ValueError("Ad en az 2 karakter olmalı ve tek satır olmalı")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=PASSWORD_MAX)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    role: Literal["admin", "user"]
    created_at: datetime


class SessionInfo(BaseModel):
    user: UserOut | None = Field(description="Giriş yapılmamışsa null (misafir)")


class MyReview(BaseModel):
    id: int
    glasses_slug: str
    glasses_name: str
    glasses_active: bool
    rating: int
    comment: str | None
    created_at: datetime
    updated_at: datetime | None


class Profile(BaseModel):
    user: UserOut
    favorites: list[GlassesSummary]
    reviews: list[MyReview]


class FavoriteList(BaseModel):
    slugs: list[str]


# ---------------------------------------------------------------- Aşama 11: admin


class LensParams(BaseModel):
    """Cam hattı (src/core/frameStyles.js): süperelips ya da (sides verilirse) yuvarlatılmış çokgen.
    Son dört alan isteğe bağlıdır; verilmezse eski davranış geçerlidir."""

    model_config = ConfigDict(extra="forbid")

    width: float = Field(ge=3.5, le=7.0, description="cm")
    height: float = Field(ge=2.5, le=6.0, description="cm")
    p: float = Field(ge=1.5, le=8.0, description="2 = elips, büyüdükçe köşeli")
    topFlare: float = Field(default=0, ge=-0.3, le=0.3)
    bottomDrop: float = Field(default=0, ge=0, le=0.5)
    teardrop: float | None = Field(default=None, ge=0, le=0.5)
    catLift: float = Field(default=0, ge=0, le=1.0)
    sides: int | None = Field(default=None, ge=5, le=12, description="çokgen cam: kenar sayısı")
    polyRotation: float | None = Field(default=None, ge=-30, le=30, description="çokgen dönüşü (derece)")
    polyRound: float | None = Field(default=None, ge=0, le=0.5, description="çokgen köşe yuvarlatma")
    topBridge: float | None = Field(default=None, ge=0.05, le=0.3, description="çift köprüde üst köprü yüksekliği")


class RimParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    width: float = Field(ge=0.05, le=0.6, description="cm")
    depth: float = Field(ge=0.05, le=0.8, description="cm")
    material: Literal["acetate", "metal"]
    color: str = Field(pattern=COLOR_RE, examples=["#111113"])
    style: Literal["full", "half", "rimless", "browline"] | None = None
    opacity: float | None = Field(default=None, ge=0.2, le=1, description="şeffaf asetat")
    browWidth: float | None = Field(default=None, ge=0.1, le=0.7, description="clubmaster kaşı (cm)")
    browColor: str | None = Field(default=None, pattern=COLOR_RE)


class TraitParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    angularity: float = Field(ge=0, le=1)
    topWeight: float = Field(ge=0, le=1)
    bottomWeight: float = Field(ge=0, le=1)


class Point(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: float = Field(ge=0, le=1200)
    y: float = Field(ge=0, le=490)


class Anchors(BaseModel):
    """2D PNG'deki göz bebeği noktaları. Tüm görseller 1200×490 ve (330,230)/(870,230) sözleşmesine uyar."""

    model_config = ConfigDict(extra="forbid")

    right: Point = Point(x=330, y=230)
    left: Point = Point(x=870, y=230)


class GlassesFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=500)
    image_path: str = Field(pattern=IMAGE_PATH_RE, examples=["/glasses/classic-black.png"])
    modes: list[Literal["2d", "3d"]] = Field(min_length=1, max_length=2)
    anchors: Anchors = Anchors()
    lens: LensParams
    bridge: float = Field(ge=1.0, le=2.5, description="cm")
    rim: RimParams
    traits: TraitParams
    double_bridge: bool = False
    hand_drawn_svg: bool = False
    sort_order: int | None = Field(default=None, ge=0, le=10_000)
    is_active: bool = True

    @field_validator("name", "description")
    @classmethod
    def clean(cls, value: str) -> str:
        value = clean_text(value, "Metin")
        if not value:
            raise ValueError("Boş olamaz")
        return value

    @field_validator("modes")
    @classmethod
    def unique_modes(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("Mod tekrar edemez")
        return sorted(value)


class GlassesCreate(GlassesFields):
    slug: str = Field(min_length=2, max_length=64, pattern=SLUG_RE, examples=["green-round"])


class GlassesUpdate(BaseModel):
    """Kısmi güncelleme. slug değiştirilemez (URL'ler ve favoriler buna bağlı)."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, min_length=1, max_length=500)
    image_path: str | None = Field(default=None, pattern=IMAGE_PATH_RE)
    modes: list[Literal["2d", "3d"]] | None = Field(default=None, min_length=1, max_length=2)
    anchors: Anchors | None = None
    lens: LensParams | None = None
    bridge: float | None = Field(default=None, ge=1.0, le=2.5)
    rim: RimParams | None = None
    traits: TraitParams | None = None
    double_bridge: bool | None = None
    hand_drawn_svg: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=10_000)
    is_active: bool | None = None

    _clean = field_validator("name", "description")(GlassesFields.clean.__func__)
    _modes = field_validator("modes")(GlassesFields.unique_modes.__func__)

    @model_validator(mode="after")
    def not_empty_or_null(self):
        if not self.model_fields_set:
            raise ValueError("Değiştirilecek alan yok")
        nulls = [f for f in self.model_fields_set if getattr(self, f) is None]
        if nulls:
            raise ValueError(f"Boş olamaz: {', '.join(sorted(nulls))}")
        return self


class AdminGlasses(GlassesDetail):
    is_active: bool
    sort_order: int
    favorites: int
    created_at: datetime
    updated_at: datetime


class AssetList(BaseModel):
    images: list[str] = Field(examples=[["/glasses/classic-black.png"]])


class AdminStats(BaseModel):
    users_total: int
    users_active: int
    admins: int
    glasses_total: int
    glasses_active: int
    reviews_total: int
    average_rating: float | None
    favorites_total: int


class AdminUser(BaseModel):
    id: int
    email: str
    display_name: str
    role: Literal["admin", "user"]
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None
    reviews: int
    favorites: int


class AdminUserList(BaseModel):
    items: list[AdminUser]
    total: int
    limit: int
    offset: int


class AdminUserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool


class AdminReview(BaseModel):
    id: int
    glasses_slug: str
    glasses_name: str
    author: str
    user_id: int | None
    rating: int
    comment: str | None
    created_at: datetime
    updated_at: datetime | None


class AdminReviewList(BaseModel):
    items: list[AdminReview]
    total: int
    limit: int
    offset: int


# ---------------------------------------------------------------- Aşama 14: ML yüz şekli tahmini

MlFeatureValue = Annotated[float, Field(strict=True, allow_inf_nan=False)]


class MlPredictRequest(BaseModel):
    """Tarayıcıda hesaplanan 21 geometrik özellik (çok kareli medyan). Kamera görüntüsü ya da yüz noktası değildir.

    Özellikler ADLARIYLA gönderilir; sunucu bunları modelin eğitimdeki sırasına kendisi dizer. Böylece istemcideki
    sıra hatası yanlış tahmine yol açamaz. Eksik ya da fazla özellik 422 ile reddedilir.
    """

    model_config = ConfigDict(extra="forbid")

    features: dict[str, MlFeatureValue] = Field(max_length=64)
    model_version: str | None = Field(default=None, max_length=64, description="İstemcinin beklediği model sürümü")


class MlFeatureInfo(BaseModel):
    key: str
    min: float
    max: float


class MlModelInfo(BaseModel):
    available: bool
    error: str | None = None
    version: str | None = None
    classes: list[str] = []
    features: list[MlFeatureInfo] = []
    supports_diamond: bool = False
    probability_calibrated: bool = False
    evaluation: dict | None = None
    privacy: str


class MlPairwise(BaseModel):
    pair: tuple[str, str]
    decision: float = Field(description="İkili SVM karar değeri (>0 ilk sınıf). Olasılık DEĞİLDİR.")


class MlPrediction(BaseModel):
    model_version: str
    label: str
    votes: dict[str, int] = Field(description="Bire-bir (one-vs-one) oylar; toplam = sınıf çifti sayısı")
    pairwise: list[MlPairwise]
    probability: None = Field(default=None, description="Model kalibre edilmediği için olasılık verilmez")
    supports_diamond: bool = False

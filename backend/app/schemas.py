"""API yanıt şemaları (Pydantic)."""

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: str = Field(examples=["ok"])


class DatabaseHealthResponse(BaseModel):
    status: str = Field(examples=["ok"])
    database: str = Field(examples=["sanal_gozluk"])
    migration: str | None = Field(description="Uygulanmış Alembic revizyonu", examples=["0001_initial"])


class RatingSummary(BaseModel):
    average: float | None = Field(description="Ortalama puan (1–5); yorum yoksa null")
    count: int


class GlassesSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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

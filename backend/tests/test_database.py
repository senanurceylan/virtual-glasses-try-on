import pytest
from alembic import command
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Glasses, RecommendationRule, Review
from app.seed import run_seed
from tests.conftest import alembic_config


def test_seed_is_idempotent(db):
    for _ in range(2):
        counts = run_seed(db)
    assert counts == {"glasses": 6, "recommendation_rules": 4}
    assert db.scalar(select(func.count(func.distinct(Glasses.slug)))) == 6


def test_seed_keeps_reviews(db):
    g = db.query(Glasses).filter_by(slug="classic-black").one()
    db.add(Review(glasses_id=g.id, rating=3))
    db.flush()
    run_seed(db)
    assert db.scalar(select(func.count()).select_from(Review)) == 1


@pytest.mark.parametrize("rating", [0, 6])
def test_review_rating_must_be_between_1_and_5(db, rating):
    g = db.query(Glasses).filter_by(slug="classic-black").one()
    db.add(Review(glasses_id=g.id, rating=rating))
    with pytest.raises(IntegrityError):
        db.flush()


def test_deleting_glasses_cascades_reviews(db):
    g = db.query(Glasses).filter_by(slug="rectangle-navy").one()
    db.add(Review(glasses_id=g.id, rating=4))
    db.flush()
    db.execute(text("DELETE FROM glasses WHERE id = :id"), {"id": g.id})
    assert db.scalar(select(func.count()).select_from(Review)) == 0


ALLOWED_COLUMNS = {
    "glasses": {
        "id", "slug", "name", "description", "image_path", "modes", "anchors", "lens", "bridge", "rim",
        "traits", "double_bridge", "hand_drawn_svg", "sort_order", "created_at", "updated_at",
    },
    "reviews": {"id", "glasses_id", "rating", "comment", "created_at"},
    "recommendation_rules": {
        "id", "key", "sort_order", "weight", "face_descriptor", "descriptor_formula", "frame_term_formula",
        "description", "positive_face_reason", "positive_face_caution", "negative_face_reason",
        "negative_face_caution", "created_at", "updated_at",
    },
}


def test_no_camera_or_face_data_is_stored(engine):
    """Kamera görüntüsü / yüz verisi / kullanıcı kimliği tutulmamalı: yalnızca izinli tablo ve kolonlar var."""
    insp = inspect(engine)
    assert set(insp.get_table_names()) == {"alembic_version", *ALLOWED_COLUMNS}
    for table, allowed in ALLOWED_COLUMNS.items():
        cols = insp.get_columns(table)
        assert {c["name"] for c in cols} == allowed, table
        assert not any("bytea" in str(c["type"]).lower() for c in cols), f"{table} ikili (görüntü) veri tutuyor"


def test_migration_downgrade_and_upgrade(engine, test_url):
    cfg = alembic_config(test_url)
    command.downgrade(cfg, "base")
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    command.upgrade(cfg, "head")
    with Session(engine) as s:
        assert run_seed(s) == {"glasses": 6, "recommendation_rules": 4}
        assert s.scalar(select(func.count()).select_from(RecommendationRule)) == 4

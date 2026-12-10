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
    assert counts == {"glasses": 12, "recommendation_rules": 4}
    assert db.scalar(select(func.count(func.distinct(Glasses.slug)))) == 12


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
        "traits", "double_bridge", "hand_drawn_svg", "sort_order", "is_active", "created_at", "updated_at",
    },
    "reviews": {"id", "glasses_id", "user_id", "rating", "comment", "created_at", "updated_at"},
    # Aşama 11: hesap bilgisi. Yüz/kamera verisi yine yok; parola yalnızca özet, oturum yalnızca özet.
    "users": {
        "id", "email", "display_name", "password_hash", "role", "is_active", "last_login_at", "created_at", "updated_at",
    },
    "user_sessions": {"id", "user_id", "token_hash", "created_at", "expires_at"},
    "favorites": {"user_id", "glasses_id", "created_at"},
    "recommendation_rules": {
        "id", "key", "sort_order", "weight", "face_descriptor", "descriptor_formula", "frame_term_formula",
        "description", "positive_face_reason", "positive_face_caution", "negative_face_reason",
        "negative_face_caution", "created_at", "updated_at",
    },
}


def test_no_camera_or_face_data_is_stored(engine):
    """Kamera görüntüsü / yüz verisi tutulmamalı: yalnızca izinli tablo ve kolonlar var."""
    insp = inspect(engine)
    assert set(insp.get_table_names()) == {"alembic_version", *ALLOWED_COLUMNS}
    for table, allowed in ALLOWED_COLUMNS.items():
        cols = insp.get_columns(table)
        assert {c["name"] for c in cols} == allowed, table
        assert not any("bytea" in str(c["type"]).lower() for c in cols), f"{table} ikili (görüntü) veri tutuyor"


def test_migration_0002_keeps_existing_data(engine, test_url):
    """0002 yalnızca ekleme yapar: 0001'deki gözlük ve yorumlar korunur, gözlükler etkin kalır."""
    cfg = alembic_config(test_url)
    command.downgrade(cfg, "0001_initial")
    with engine.begin() as conn:
        gid = conn.execute(text("SELECT id FROM glasses WHERE slug = 'round-gold'")).scalar_one()
        conn.execute(text("INSERT INTO reviews (glasses_id, rating, comment) VALUES (:g, 4, 'eski anonim')"), {"g": gid})
    command.upgrade(cfg, "head")
    with engine.begin() as conn:
        assert conn.execute(text("SELECT count(*) FROM glasses WHERE is_active")).scalar_one() == 12
        row = conn.execute(text("SELECT user_id, comment FROM reviews")).one()
        assert row == (None, "eski anonim")
        conn.execute(text("DELETE FROM reviews"))


def test_one_review_per_user_is_enforced_by_database(db):
    from tests.conftest import create_user

    u = create_user(db)
    g = db.query(Glasses).filter_by(slug="classic-black").one()
    db.add_all([Review(glasses_id=g.id, user_id=u.id, rating=3), Review(glasses_id=g.id, user_id=u.id, rating=4)])
    with pytest.raises(IntegrityError):
        db.flush()


def test_anonymous_reviews_are_not_limited(db):
    g = db.query(Glasses).filter_by(slug="classic-black").one()
    db.add_all([Review(glasses_id=g.id, rating=3), Review(glasses_id=g.id, rating=4)])
    db.flush()


def test_user_role_must_be_valid(db):
    from tests.conftest import create_user

    with pytest.raises(IntegrityError):
        create_user(db, role="superuser")


def test_deleting_user_keeps_reviews_and_removes_sessions(db):
    from app.models import Favorite, User, UserSession
    from tests.conftest import create_user

    u = create_user(db)
    g = db.query(Glasses).filter_by(slug="classic-black").one()
    db.add_all([Review(glasses_id=g.id, user_id=u.id, rating=5), Favorite(user_id=u.id, glasses_id=g.id)])
    db.add(UserSession(user_id=u.id, token_hash="a" * 64, expires_at=func.now()))
    db.flush()
    db.execute(text("DELETE FROM users WHERE id = :id"), {"id": u.id})
    db.expire_all()
    assert db.scalar(select(Review.user_id)) is None  # yorum kalır, yazar NULL
    assert db.scalar(select(func.count()).select_from(UserSession)) == 0
    assert db.scalar(select(func.count()).select_from(Favorite)) == 0
    assert db.scalar(select(func.count()).select_from(User)) == 0


def test_migration_downgrade_and_upgrade(engine, test_url):
    cfg = alembic_config(test_url)
    command.downgrade(cfg, "base")
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    command.upgrade(cfg, "head")
    with Session(engine) as s:
        assert run_seed(s) == {"glasses": 12, "recommendation_rules": 4}
        assert s.scalar(select(func.count()).select_from(RecommendationRule)) == 4

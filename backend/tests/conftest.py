"""Test altyapısı.

Testler YALNIZCA TEST_DATABASE_URL'deki izole veri tabanında çalışır (adı `_test` ile bitmek zorunda).
Oturum başında şema sıfırlanır, Alembic migration'ı uygulanır ve seed çalıştırılır.
Her test kendi işlemi (transaction) içinde çalışır ve sonunda geri alınır.
"""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.main import app
from app.seed import run_seed

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _test_url() -> str:
    url = get_settings().test_database_url
    if not url:
        pytest.exit("TEST_DATABASE_URL tanımlı değil (.env).", returncode=2)
    if not make_url(url).database.endswith("_test"):
        pytest.exit("Güvenlik: TEST_DATABASE_URL adı '_test' ile bitmeli; ana veri tabanında test çalıştırılmaz.", returncode=2)
    if url == get_settings().database_url:
        pytest.exit("Güvenlik: TEST_DATABASE_URL, DATABASE_URL ile aynı olamaz.", returncode=2)
    return url


def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["database_url"] = url
    cfg.attributes["configure_logger"] = False
    return cfg


@pytest.fixture(scope="session")
def test_url() -> str:
    return _test_url()


@pytest.fixture(scope="session")
def engine(test_url):
    eng = create_engine(test_url)
    with eng.begin() as conn:  # temiz başlangıç: yalnızca test veri tabanının public şeması
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config(test_url), "head")
    with Session(eng) as s:
        run_seed(s)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    conn = engine.connect()
    trans = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        conn.close()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    from app.security import review_limiter

    review_limiter.reset()
    yield
    review_limiter.reset()

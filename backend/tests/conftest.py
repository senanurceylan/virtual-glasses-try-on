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


@pytest.fixture(autouse=True, scope="session")
def _fast_password_hashing():
    """Testlerde scrypt maliyeti düşürülür (N=2^10). Doğrulama, özetin içindeki parametreyi kullandığı
    için üretim değeri (2^17) ayrıca test_auth.py'de denetlenir."""
    from app import passwords

    original = passwords.SCRYPT_N
    passwords.SCRYPT_N = 2**10
    yield
    passwords.SCRYPT_N = original


@pytest.fixture
def make_client(db):
    """Her çağrıda ayrı çerez kavanozuna sahip yeni bir istemci (ör. iki farklı kullanıcı)."""
    app.dependency_overrides[get_db] = lambda: db
    clients = []

    def factory() -> TestClient:
        c = TestClient(app)
        c.__enter__()
        clients.append(c)
        return c

    yield factory
    for c in clients:
        c.__exit__(None, None, None)
    app.dependency_overrides.clear()


@pytest.fixture
def client(make_client):
    return make_client()


PASSWORD = "gizli-parola-123"


def register(client, email="ayse@ornek.com", name="Ayşe", password=PASSWORD):
    return client.post("/api/auth/register", json={"email": email, "password": password, "display_name": name})


def create_user(db, email="ali@ornek.com", name="Ali", role="user", password=PASSWORD, active=True):
    from app.models import User
    from app.passwords import hash_password

    u = User(email=email, display_name=name, password_hash=hash_password(password), role=role, is_active=active)
    db.add(u)
    db.flush()
    return u


def login(client, email, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


@pytest.fixture
def user_client(make_client):
    """Kayıt olup giriş yapmış sıradan kullanıcı."""
    c = make_client()
    assert register(c).status_code == 201
    return c


@pytest.fixture
def admin_client(make_client, db):
    c = make_client()
    create_user(db, email="admin@ornek.com", name="Yönetici", role="admin")
    assert login(c, "admin@ornek.com").status_code == 200
    return c


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    from app.routers.ml import ml_limiter
    from app.security import auth_limiter, review_limiter

    for limiter in (review_limiter, auth_limiter, ml_limiter):
        limiter.reset()
    yield
    for limiter in (review_limiter, auth_limiter, ml_limiter):
        limiter.reset()

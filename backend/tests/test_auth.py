"""Aşama 11: kayıt, giriş, çıkış, oturum güvenliği ve parola özetleme."""

import pytest
from sqlalchemy import func, select

from app import passwords
from app.models import User, UserSession
from app.security import auth_limiter
from tests.conftest import PASSWORD, create_user, login, register


def test_guest_session_is_null(client):
    r = client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json() == {"user": None}


def test_register_logs_in_as_user(client, db):
    r = register(client, email="  Ayse@Ornek.COM ", name="  Ayşe ")
    assert r.status_code == 201
    user = r.json()["user"]
    assert user["email"] == "ayse@ornek.com"  # küçük harf, boşluksuz
    assert user["display_name"] == "Ayşe"
    assert user["role"] == "user"
    assert "password" not in str(r.json()) and "hash" not in str(r.json())
    assert client.get("/api/auth/me").json()["user"]["email"] == "ayse@ornek.com"
    stored = db.scalar(select(User).where(User.email == "ayse@ornek.com"))
    assert stored.password_hash.startswith("scrypt$") and PASSWORD not in stored.password_hash


def test_session_cookie_is_httponly_and_strict(client):
    r = register(client)
    cookie = r.headers["set-cookie"].lower()
    assert "sg_session=" in cookie
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api" in cookie


def test_session_token_is_stored_only_as_hash(client, db):
    register(client)
    token = client.cookies.get("sg_session")
    assert token and len(token) >= 40
    stored = db.scalar(select(UserSession.token_hash))
    assert stored != token and len(stored) == 64


def test_register_cannot_choose_admin_role(client):
    r = client.post(
        "/api/auth/register", json={"email": "x@ornek.com", "password": PASSWORD, "display_name": "X", "role": "admin"}
    )
    assert r.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {"email": "gecersiz", "password": PASSWORD, "display_name": "Ad"},
        {"email": "a@b.c", "password": PASSWORD, "display_name": "Ad"},
        {"email": "a@ornek.com", "password": "kısa", "display_name": "Ad"},
        {"email": "a@ornek.com", "password": "x" * 129, "display_name": "Ad"},
        {"email": "a@ornek.com", "password": PASSWORD, "display_name": "A"},
        {"email": "a@ornek.com", "password": PASSWORD, "display_name": "Ad\nSatır"},
        {"email": "a@ornek.com", "password": PASSWORD},
    ],
)
def test_register_validation(client, body):
    assert client.post("/api/auth/register", json=body).status_code == 422


def test_duplicate_email_rejected(client, make_client):
    assert register(client).status_code == 201
    r = register(make_client(), email="AYSE@ornek.com")
    assert r.status_code == 409


def test_login_and_logout(client, db):
    create_user(db, email="ali@ornek.com")
    r = login(client, "ALI@ornek.com")
    assert r.status_code == 200
    assert r.json()["user"]["display_name"] == "Ali"
    assert db.scalar(select(User.last_login_at).where(User.email == "ali@ornek.com")) is not None
    assert client.get("/api/auth/me").json()["user"] is not None
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").json() == {"user": None}
    assert db.scalar(select(func.count()).select_from(UserSession)) == 0  # sunucuda da silindi


def test_stolen_cookie_is_useless_after_logout(client, make_client, db):
    create_user(db, email="ali@ornek.com")
    login(client, "ali@ornek.com")
    token = client.cookies.get("sg_session")
    client.post("/api/auth/logout")
    thief = make_client()
    thief.cookies.set("sg_session", token, path="/api")
    assert thief.get("/api/auth/me").json() == {"user": None}


def test_wrong_password_and_unknown_email_give_same_error(client, db):
    create_user(db, email="ali@ornek.com")
    a = login(client, "ali@ornek.com", "yanlis-parola")
    b = login(client, "yok@ornek.com", "yanlis-parola")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json() == {"detail": "E-posta veya parola hatalı."}
    assert "sg_session" not in client.cookies


def test_inactive_user_cannot_login(client, db):
    create_user(db, email="pasif@ornek.com", active=False)
    assert login(client, "pasif@ornek.com").status_code == 403
    assert login(client, "pasif@ornek.com", "yanlis-parola").status_code == 401  # parola yanlışsa durum sızmaz


def test_expired_session_is_rejected(client, db):
    create_user(db, email="ali@ornek.com")
    login(client, "ali@ornek.com")
    db.query(UserSession).update({UserSession.expires_at: func.now() - func.make_interval(0, 0, 0, 1)})
    db.flush()
    assert client.get("/api/auth/me").json() == {"user": None}


def test_forged_cookie_is_ignored(client):
    client.cookies.set("sg_session", "uydurma-anahtar", path="/api")
    assert client.get("/api/auth/me").json() == {"user": None}
    client.cookies.set("sg_session", "x" * 5000, path="/api")
    assert client.get("/api/auth/me").json() == {"user": None}


def test_login_rate_limit(client, db, monkeypatch):
    create_user(db, email="ali@ornek.com")
    monkeypatch.setattr(auth_limiter, "limit", 3)
    codes = [login(client, "ali@ornek.com", "yanlis-parola").status_code for _ in range(4)]
    assert codes == [401, 401, 401, 429]


def test_cross_site_write_is_rejected(user_client):
    r = user_client.post(
        "/api/glasses/round-gold/reviews", json={"rating": 5}, headers={"Origin": "https://kotu-site.example"}
    )
    assert r.status_code == 403
    same = user_client.post("/api/glasses/round-gold/reviews", json={"rating": 5}, headers={"Origin": "http://testserver"})
    assert same.status_code == 201
    assert user_client.get("/api/auth/me", headers={"Origin": "https://kotu-site.example"}).status_code == 200


def test_password_hash_format_and_verification():
    h = passwords.hash_password("doğru parola")
    algo, n, r, p, salt, digest = h.split("$")
    assert algo == "scrypt" and int(r) == 8 and int(p) == 1
    assert passwords.verify_password("doğru parola", h)
    assert not passwords.verify_password("yanlış parola", h)
    assert passwords.hash_password("doğru parola") != h  # her özet ayrı tuz
    assert not passwords.verify_password("x", "bozuk$özet")
    assert not passwords.verify_password("x", "bcrypt$1$2$3$4$5")


def test_production_scrypt_cost_is_owasp_level(monkeypatch):
    import importlib

    fresh = importlib.reload(passwords)
    try:
        assert fresh.SCRYPT_N == 2**17 and fresh.SCRYPT_R == 8 and fresh.SCRYPT_P == 1
        h = fresh.hash_password("parola-12345")
        assert h.split("$")[1] == str(2**17)
        assert fresh.verify_password("parola-12345", h)
    finally:
        fresh.SCRYPT_N = 2**10  # testlerin geri kalanı hızlı kalsın

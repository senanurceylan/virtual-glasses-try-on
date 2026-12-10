"""Final güvenlik kontrolü: SQL enjeksiyonu ve XSS yüklerinin davranışsal olarak etkisiz kaldığını doğrular.

Tüm sorgular SQLAlchemy ile parametreli kurulur; burada bu varsayım koda bakmadan, gerçek PostgreSQL test
veri tabanına saldırı biçimli girdiler gönderilerek sınanır.
"""

import pytest

from app.models import Glasses, Review, User
from tests.conftest import create_user, login

SQLI = ["' OR '1'='1", "x'; DROP TABLE users; --", "\" OR 1=1 --", "%' UNION SELECT password_hash FROM users --"]


@pytest.mark.parametrize("payload", SQLI)
def test_sql_injection_in_login_is_rejected_and_harmless(client, db, payload):
    create_user(db, email="ali@ornek.com")
    r = client.post("/api/auth/login", json={"email": payload, "password": payload})
    assert r.status_code in (401, 422)
    assert client.get("/api/auth/me").json()["user"] is None
    assert db.query(User).count() == 1  # tablo duruyor, kayıt değişmedi


@pytest.mark.parametrize("payload", SQLI)
def test_sql_injection_in_admin_search_matches_nothing(admin_client, db, payload):
    create_user(db, email="ali@ornek.com", name="Ali")
    body = admin_client.get("/api/admin/users", params={"q": payload}).json()
    assert body["total"] == 0 and body["items"] == []
    assert "password_hash" not in str(body)
    assert db.query(User).count() == 2  # admin + Ali


@pytest.mark.parametrize("payload", ["round-gold' OR '1'='1", "round-gold;DROP TABLE glasses"])
def test_sql_injection_in_path_is_404(client, db, payload):
    assert client.get(f"/api/glasses/{payload}").status_code == 404
    assert db.query(Glasses).count() == 12


def test_html_in_comment_is_stored_as_plain_text(user_client, client, db):
    """Yorum HTML olarak yorumlanmaz: düz metin saklanır ve JSON'da metin olarak döner. Arayüz React ile
    yazdırdığı için (innerHTML yok) tarayıcıda çalıştırılmaz; bu kısım frontend testinde doğrulanır."""
    xss = '<script>alert(1)</script><img src=x onerror=alert(2)>'
    r = user_client.post("/api/glasses/round-gold/reviews", json={"rating": 3, "comment": xss})
    assert r.status_code == 201
    item = client.get("/api/glasses/round-gold/reviews").json()["items"][0]
    assert item["comment"] == xss
    assert db.query(Review).one().comment == xss
    assert client.get("/api/glasses/round-gold/reviews").headers["content-type"].startswith("application/json")


def test_display_name_html_cannot_break_out(make_client, db):
    c = make_client()
    r = c.post(
        "/api/auth/register",
        json={"email": "html@ornek.com", "display_name": "<b onmouseover=x>Ad</b>", "password": "parola-12345"},
    )
    assert r.status_code in (201, 422)
    if r.status_code == 201:
        assert c.get("/api/auth/me").json()["user"]["display_name"] == "<b onmouseover=x>Ad</b>"


def test_session_cookie_flags(make_client, db):
    create_user(db, email="ali@ornek.com")
    c = make_client()
    r = login(c, "ali@ornek.com")
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api" in cookie

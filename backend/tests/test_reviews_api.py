import pytest
from sqlalchemy import func, select

from app.models import Review
from app.security import review_limiter


def post(client, slug="round-gold", **body):
    return client.post(f"/api/glasses/{slug}/reviews", json=body)


def test_create_review_and_read_back(client, db):
    r = post(client, rating=5, comment="  Yüzüme çok yakıştı.  ")
    assert r.status_code == 201
    body = r.json()
    assert body["review"]["rating"] == 5
    assert body["review"]["comment"] == "Yüzüme çok yakıştı."  # baş/son boşluk temizlenir
    assert body["rating"] == {"average": 5.0, "count": 1}
    assert db.scalar(select(func.count()).select_from(Review)) == 1

    listed = client.get("/api/glasses/round-gold/reviews").json()
    assert listed["rating"] == {"average": 5.0, "count": 1}
    assert [i["comment"] for i in listed["items"]] == ["Yüzüme çok yakıştı."]


def test_comment_is_optional_and_blank_becomes_null(client):
    assert post(client, rating=3).json()["review"]["comment"] is None
    assert post(client, rating=4, comment="   ").json()["review"]["comment"] is None


def test_average_count_and_newest_first(client):
    for rating, comment in [(2, "ilk"), (4, "ikinci"), (5, "üçüncü")]:
        assert post(client, slug="square-tortoise", rating=rating, comment=comment).status_code == 201
    data = client.get("/api/glasses/square-tortoise/reviews").json()
    assert data["rating"] == {"average": 3.67, "count": 3}
    assert [i["comment"] for i in data["items"]] == ["üçüncü", "ikinci", "ilk"]
    assert client.get("/api/glasses/square-tortoise/rating").json() == {"average": 3.67, "count": 3}
    page = client.get("/api/glasses/square-tortoise/reviews?limit=1&offset=1").json()
    assert [i["comment"] for i in page["items"]] == ["ikinci"]
    catalog = {g["slug"]: g for g in client.get("/api/catalog").json()}
    assert catalog["square-tortoise"]["rating"]["count"] == 3


@pytest.mark.parametrize(
    "body",
    [
        {"rating": 0},
        {"rating": 6},
        {"rating": -1},
        {"rating": 4.5},
        {"rating": "5"},
        {"rating": True},
        {},
        {"comment": "puansız"},
        {"rating": 5, "comment": "x" * 1001},
        {"rating": 5, "comment": "gizli\x00karakter"},
        {"rating": 5, "name": "Ali"},  # kimlik alanı kabul edilmez
        {"rating": 5, "image": "data:image/png;base64,AAAA"},  # görüntü kabul edilmez
    ],
)
def test_invalid_reviews_are_rejected(client, db, body):
    r = client.post("/api/glasses/round-gold/reviews", json=body)
    assert r.status_code == 422
    assert db.scalar(select(func.count()).select_from(Review)) == 0


def test_max_length_comment_is_accepted(client):
    assert post(client, rating=1, comment="ç" * 1000).status_code == 201


def test_unknown_glasses(client):
    assert post(client, slug="yok", rating=5).status_code == 404
    assert client.get("/api/glasses/yok/reviews").status_code == 404
    assert client.get("/api/glasses/yok/rating").status_code == 404


def test_pagination_bounds(client):
    assert client.get("/api/glasses/round-gold/reviews?limit=0").status_code == 422
    assert client.get("/api/glasses/round-gold/reviews?limit=101").status_code == 422
    assert client.get("/api/glasses/round-gold/reviews?offset=-1").status_code == 422


def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(review_limiter, "limit", 3)
    codes = [post(client, rating=5).status_code for _ in range(4)]
    assert codes == [201, 201, 201, 429]


def test_oversized_body_rejected(client):
    r = client.post(
        "/api/glasses/round-gold/reviews",
        content=b'{"rating":5,"comment":"' + b"a" * 9000 + b'"}',
        headers={"content-type": "application/json"},
    )
    assert r.status_code == 413


def test_security_headers(client):
    h = client.get("/api/glasses").headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"


def test_comment_is_stored_as_plain_text(client):
    """HTML/script olduğu gibi metin olarak saklanır ve JSON'da döner; çalıştırılmaz (arayüz kaçışlar)."""
    payload = "<script>alert(1)</script>"
    assert post(client, rating=2, comment=payload).json()["review"]["comment"] == payload


def test_db_error_returns_503_without_details(client):
    from sqlalchemy.exc import OperationalError

    from app.database import get_db
    from app.main import app

    class Broken:
        def scalar(self, *a, **k):
            raise OperationalError("SELECT secret", {}, Exception("password=xyz"))

    app.dependency_overrides[get_db] = lambda: Broken()
    r = client.get("/api/glasses/round-gold")
    assert r.status_code == 503
    assert "secret" not in r.text and "password" not in r.text

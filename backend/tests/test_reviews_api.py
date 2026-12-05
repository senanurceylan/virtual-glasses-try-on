"""Değerlendirmeler (Aşama 10 testleri, Aşama 11'de girişli akışa uyarlandı) ve sahiplik kuralları."""

import pytest
from sqlalchemy import func, select

from app.models import Glasses, Review
from app.security import review_limiter
from tests.conftest import create_user, login, register


def post(client, slug="round-gold", **body):
    return client.post(f"/api/glasses/{slug}/reviews", json=body)


def test_guest_cannot_post_review(client, db):
    r = post(client, rating=5)
    assert r.status_code == 401
    assert db.scalar(select(func.count()).select_from(Review)) == 0


def test_guest_can_read_reviews(client):
    assert client.get("/api/glasses/round-gold/reviews").status_code == 200


def test_create_review_and_read_back(user_client, db):
    client = user_client
    r = post(client, rating=5, comment="  Yüzüme çok yakıştı.  ")
    assert r.status_code == 201
    body = r.json()
    assert body["review"]["rating"] == 5
    assert body["review"]["comment"] == "Yüzüme çok yakıştı."  # baş/son boşluk temizlenir
    assert body["review"]["author"] == "Ayşe"
    assert body["review"]["mine"] is True
    assert body["rating"] == {"average": 5.0, "count": 1}
    assert db.scalar(select(func.count()).select_from(Review)) == 1

    listed = client.get("/api/glasses/round-gold/reviews").json()
    assert listed["rating"] == {"average": 5.0, "count": 1}
    assert [i["comment"] for i in listed["items"]] == ["Yüzüme çok yakıştı."]
    assert listed["items"][0]["mine"] is True


def test_comment_is_optional_and_blank_becomes_null(user_client):
    assert post(user_client, rating=3).json()["review"]["comment"] is None
    assert post(user_client, slug="classic-black", rating=4, comment="   ").json()["review"]["comment"] is None


def test_average_count_and_newest_first(make_client):
    for i, (rating, comment) in enumerate([(2, "ilk"), (4, "ikinci"), (5, "üçüncü")]):
        c = make_client()
        assert register(c, email=f"k{i}@ornek.com", name=f"Kişi {i}").status_code == 201
        assert post(c, slug="square-tortoise", rating=rating, comment=comment).status_code == 201
    client = make_client()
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
        {"rating": 5, "name": "Ali"},  # bilinmeyen alan kabul edilmez
        {"rating": 5, "user_id": 1},  # yazar istemciden alınmaz, oturumdan gelir
        {"rating": 5, "image": "data:image/png;base64,AAAA"},  # görüntü kabul edilmez
    ],
)
def test_invalid_reviews_are_rejected(user_client, db, body):
    r = user_client.post("/api/glasses/round-gold/reviews", json=body)
    assert r.status_code == 422
    assert db.scalar(select(func.count()).select_from(Review)) == 0


def test_max_length_comment_is_accepted(user_client):
    assert post(user_client, rating=1, comment="ç" * 1000).status_code == 201


def test_unknown_glasses(user_client):
    client = user_client
    assert post(client, slug="yok", rating=5).status_code == 404
    assert client.get("/api/glasses/yok/reviews").status_code == 404
    assert client.get("/api/glasses/yok/rating").status_code == 404


def test_pagination_bounds(client):
    assert client.get("/api/glasses/round-gold/reviews?limit=0").status_code == 422
    assert client.get("/api/glasses/round-gold/reviews?limit=101").status_code == 422
    assert client.get("/api/glasses/round-gold/reviews?offset=-1").status_code == 422


def test_rate_limit(user_client, monkeypatch):
    monkeypatch.setattr(review_limiter, "limit", 3)
    slugs = ["classic-black", "round-gold", "square-tortoise", "rectangle-navy"]
    codes = [post(user_client, slug=s, rating=5).status_code for s in slugs]
    assert codes == [201, 201, 201, 429]


def test_oversized_body_rejected(user_client):
    r = user_client.post(
        "/api/glasses/round-gold/reviews",
        content=b'{"rating":5,"comment":"' + b"a" * 9000 + b'"}',
        headers={"content-type": "application/json"},
    )
    assert r.status_code == 413


def test_security_headers(client):
    h = client.get("/api/glasses").headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"


def test_comment_is_stored_as_plain_text(user_client):
    """HTML/script olduğu gibi metin olarak saklanır ve JSON'da döner; çalıştırılmaz (arayüz kaçışlar)."""
    payload = "<script>alert(1)</script>"
    assert post(user_client, rating=2, comment=payload).json()["review"]["comment"] == payload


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


# ---------------------------------------------------------------- Aşama 11: sahiplik


def test_one_review_per_user_per_glasses(user_client):
    assert post(user_client, rating=4).status_code == 201
    r = post(user_client, rating=2)
    assert r.status_code == 409
    assert post(user_client, slug="classic-black", rating=2).status_code == 201  # başka gözlük serbest


def test_my_review_endpoint(user_client, client):
    assert user_client.get("/api/glasses/round-gold/reviews/mine").json() is None
    post(user_client, rating=3, comment="fena değil")
    mine = user_client.get("/api/glasses/round-gold/reviews/mine").json()
    assert mine["rating"] == 3 and mine["mine"] is True
    assert client.get("/api/glasses/round-gold/reviews/mine").status_code == 401


def test_owner_can_edit_review(user_client):
    rid = post(user_client, rating=2, comment="ilk izlenim").json()["review"]["id"]
    r = user_client.patch(f"/api/reviews/{rid}", json={"rating": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["review"]["rating"] == 5 and body["review"]["comment"] == "ilk izlenim"
    assert body["review"]["updated_at"] is not None
    assert body["rating"] == {"average": 5.0, "count": 1}
    r = user_client.patch(f"/api/reviews/{rid}", json={"comment": None})
    assert r.json()["review"]["comment"] is None and r.json()["review"]["rating"] == 5


@pytest.mark.parametrize("body", [{}, {"rating": None}, {"rating": 9}, {"comment": "x" * 1001}, {"glasses_id": 2}])
def test_invalid_review_edit(user_client, body):
    rid = post(user_client, rating=2).json()["review"]["id"]
    assert user_client.patch(f"/api/reviews/{rid}", json=body).status_code == 422


def test_owner_can_delete_review(user_client, db):
    rid = post(user_client, rating=2).json()["review"]["id"]
    assert user_client.delete(f"/api/reviews/{rid}").status_code == 204
    assert db.get(Review, rid) is None
    assert user_client.delete(f"/api/reviews/{rid}").status_code == 404
    assert post(user_client, rating=4).status_code == 201  # silince yeniden yazabilir


def test_others_cannot_edit_or_delete(user_client, make_client, db):
    rid = post(user_client, rating=2).json()["review"]["id"]
    other = make_client()
    create_user(db, email="veli@ornek.com", name="Veli")
    login(other, "veli@ornek.com")
    assert other.patch(f"/api/reviews/{rid}", json={"rating": 1}).status_code == 403
    assert other.delete(f"/api/reviews/{rid}").status_code == 403
    listed = other.get("/api/glasses/round-gold/reviews").json()["items"]
    assert listed[0]["mine"] is False and listed[0]["author"] == "Ayşe"
    guest = make_client()
    assert guest.patch(f"/api/reviews/{rid}", json={"rating": 1}).status_code == 401
    assert guest.delete(f"/api/reviews/{rid}").status_code == 401
    assert db.get(Review, rid).rating == 2


def test_admin_can_delete_any_review(user_client, admin_client, db):
    rid = post(user_client, rating=1, comment="uygunsuz").json()["review"]["id"]
    assert admin_client.patch(f"/api/reviews/{rid}", json={"rating": 5}).status_code == 403  # admin düzenleyemez
    assert admin_client.delete(f"/api/reviews/{rid}").status_code == 204


def test_legacy_anonymous_reviews_show_as_anonymous(client, db):
    g = db.query(Glasses).filter_by(slug="round-gold").one()
    db.add(Review(glasses_id=g.id, rating=4, comment="eski"))
    db.flush()
    item = client.get("/api/glasses/round-gold/reviews").json()["items"][0]
    assert item["author"] == "Anonim" and item["mine"] is False


def test_inactive_glasses_cannot_be_reviewed(user_client, db):
    g = db.query(Glasses).filter_by(slug="round-gold").one()
    g.is_active = False
    db.flush()
    assert post(user_client, rating=5).status_code == 404

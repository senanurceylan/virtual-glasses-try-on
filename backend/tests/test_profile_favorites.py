"""Aşama 11: profil ve favoriler."""

from app.models import Glasses


def test_guest_has_no_profile_or_favorites(client):
    assert client.get("/api/me/profile").status_code == 401
    assert client.get("/api/me/favorites").status_code == 401
    assert client.put("/api/me/favorites/round-gold").status_code == 401


def test_add_list_remove_favorites(user_client):
    c = user_client
    assert c.get("/api/me/favorites").json() == {"slugs": []}
    assert c.put("/api/me/favorites/round-gold").status_code == 204
    assert c.put("/api/me/favorites/round-gold").status_code == 204  # tekrar eklemek hata değil
    assert c.put("/api/me/favorites/aviator-silver").status_code == 204
    assert sorted(c.get("/api/me/favorites").json()["slugs"]) == ["aviator-silver", "round-gold"]
    assert c.delete("/api/me/favorites/round-gold").status_code == 204
    assert c.delete("/api/me/favorites/round-gold").status_code == 204
    assert c.get("/api/me/favorites").json() == {"slugs": ["aviator-silver"]}
    assert c.put("/api/me/favorites/olmayan").status_code == 404


def test_favorites_are_per_user(user_client, make_client):
    from tests.conftest import register

    user_client.put("/api/me/favorites/round-gold")
    other = make_client()
    register(other, email="baska@ornek.com", name="Başka")
    assert other.get("/api/me/favorites").json() == {"slugs": []}


def test_profile_shows_user_favorites_and_reviews(user_client):
    c = user_client
    c.put("/api/me/favorites/cat-eye-burgundy")
    c.post("/api/glasses/round-gold/reviews", json={"rating": 4, "comment": "güzel"})
    p = c.get("/api/me/profile").json()
    assert p["user"]["display_name"] == "Ayşe" and p["user"]["role"] == "user"
    assert [g["slug"] for g in p["favorites"]] == ["cat-eye-burgundy"]
    assert p["favorites"][0]["rating"] == {"average": None, "count": 0}
    assert len(p["reviews"]) == 1
    assert p["reviews"][0]["glasses_slug"] == "round-gold" and p["reviews"][0]["rating"] == 4
    assert "password_hash" not in str(p)


def test_inactive_glasses_hidden_from_favorites(user_client, db):
    user_client.put("/api/me/favorites/round-gold")
    g = db.query(Glasses).filter_by(slug="round-gold").one()
    g.is_active = False
    db.flush()
    assert user_client.get("/api/me/favorites").json() == {"slugs": []}
    assert user_client.put("/api/me/favorites/round-gold").status_code == 404
    assert user_client.delete("/api/me/favorites/round-gold").status_code == 204  # kaldırmak yine mümkün

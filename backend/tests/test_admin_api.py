"""Aşama 11: admin paneli uçları (istatistik, katalog, kullanıcılar, yorum denetimi)."""

import copy

import pytest

from app.models import Glasses, Review, UserSession
from tests.conftest import create_user, login, register

NEW = {
    "slug": "green-round",
    "name": "Yeşil Yuvarlak",
    "description": "Koyu yeşil asetat, yuvarlak camlar",
    "image_path": "/glasses/round-gold.png",
    "modes": ["3d", "2d"],
    "lens": {"width": 5.0, "height": 4.6, "p": 2.2},
    "bridge": 1.8,
    "rim": {"width": 0.3, "depth": 0.4, "material": "acetate", "color": "#1f4d2e"},
    "traits": {"angularity": 0.1, "topWeight": 0.2, "bottomWeight": 0},
}

ADMIN_GETS = ["/api/admin/stats", "/api/admin/glasses", "/api/admin/users", "/api/admin/reviews", "/api/admin/assets"]


@pytest.mark.parametrize("path", ADMIN_GETS)
def test_admin_endpoints_require_admin(client, user_client, path):
    assert client.get(path).status_code == 401
    assert user_client.get(path).status_code == 403


def test_user_cannot_modify_catalog_or_users(user_client, db):
    assert user_client.post("/api/admin/glasses", json=NEW).status_code == 403
    assert user_client.patch("/api/admin/glasses/round-gold", json={"is_active": False}).status_code == 403
    u = create_user(db)
    assert user_client.patch(f"/api/admin/users/{u.id}", json={"is_active": False}).status_code == 403
    assert db.query(Glasses).filter_by(slug="round-gold").one().is_active


def test_stats(admin_client, user_client):
    user_client.post("/api/glasses/round-gold/reviews", json={"rating": 4})
    user_client.post("/api/glasses/classic-black/reviews", json={"rating": 5})
    user_client.put("/api/me/favorites/round-gold")
    s = admin_client.get("/api/admin/stats").json()
    assert s == {
        "users_total": 2,
        "users_active": 2,
        "admins": 1,
        "glasses_total": 30,
        "glasses_active": 30,
        "reviews_total": 2,
        "average_rating": 4.5,
        "favorites_total": 1,
    }


def test_stats_empty_average_is_null(admin_client):
    assert admin_client.get("/api/admin/stats").json()["average_rating"] is None


def test_assets_lists_existing_pngs(admin_client):
    images = admin_client.get("/api/admin/assets").json()["images"]
    assert "/glasses/classic-black.png" in images and len(images) >= 6
    assert all(i.startswith("/glasses/") and i.endswith(".png") for i in images)


def test_create_glasses_appears_in_public_catalog(admin_client, client):
    r = admin_client.post("/api/admin/glasses", json=NEW)
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["modes"] == ["2d", "3d"]
    assert g["anchors"] == {"right": {"x": 330, "y": 200}, "left": {"x": 870, "y": 200}}  # 2D PNG sözleşmesi
    assert g["sort_order"] == 31 and g["is_active"] is True
    assert "teardrop" not in g["lens"]  # boş isteğe bağlı alan saklanmaz
    catalog = client.get("/api/catalog").json()
    assert catalog[-1]["slug"] == "green-round"
    assert catalog[-1]["lens"]["width"] == 5.0
    assert admin_client.post("/api/admin/glasses", json=NEW).status_code == 409


def _with(**changes):
    body = copy.deepcopy(NEW)
    for path, value in changes.items():
        target = body
        *parents, leaf = path.split("__")
        for p in parents:
            target = target[p]
        if value is ...:
            del target[leaf]
        else:
            target[leaf] = value
    return body


@pytest.mark.parametrize(
    "body",
    [
        _with(slug="Büyük Harf"),
        _with(slug="../etc"),
        _with(image_path="/glasses/olmayan.png"),
        _with(image_path="https://kotu.example/x.png"),
        _with(image_path="/glasses/../../backend/.env"),
        _with(modes=[]),
        _with(modes=["2d", "2d"]),
        _with(modes=["4d"]),
        _with(lens__width=20),
        _with(lens__p=0.5),
        _with(lens__extra=1),
        _with(rim__material="ahşap"),
        _with(rim__color="red"),
        _with(traits__angularity=2),
        _with(bridge=...),
        _with(name="   "),
        _with(anchors={"right": {"x": 5000, "y": 0}, "left": {"x": 870, "y": 200}}),
        _with(script="<script>"),
    ],
)
def test_create_glasses_validation(admin_client, body):
    r = admin_client.post("/api/admin/glasses", json=body)
    assert r.status_code == 422, body


def test_update_and_deactivate_glasses(admin_client, client, user_client):
    user_client.post("/api/glasses/round-gold/reviews", json={"rating": 5})
    r = admin_client.patch("/api/admin/glasses/round-gold", json={"name": "Altın Yuvarlak", "bridge": 2.0})
    assert r.status_code == 200
    assert r.json()["name"] == "Altın Yuvarlak" and r.json()["bridge"] == 2.0
    assert r.json()["lens"]["width"] == 5.0  # gönderilmeyen alanlar değişmez

    assert admin_client.patch("/api/admin/glasses/round-gold", json={"is_active": False}).json()["is_active"] is False
    assert "round-gold" not in [g["slug"] for g in client.get("/api/catalog").json()]
    assert client.get("/api/glasses/round-gold").status_code == 404
    admin_list = {g["slug"]: g for g in admin_client.get("/api/admin/glasses").json()}
    assert admin_list["round-gold"]["is_active"] is False
    assert admin_list["round-gold"]["rating"]["count"] == 1  # yorumlar korunur

    admin_client.patch("/api/admin/glasses/round-gold", json={"is_active": True})
    assert client.get("/api/glasses/round-gold").json()["name"] == "Altın Yuvarlak"


@pytest.mark.parametrize(
    "body", [{}, {"slug": "yeni"}, {"name": None}, {"image_path": "/glasses/olmayan.png"}, {"lens": {"width": 5}}]
)
def test_update_glasses_validation(admin_client, body):
    assert admin_client.patch("/api/admin/glasses/round-gold", json=body).status_code == 422


def test_update_unknown_glasses(admin_client):
    assert admin_client.patch("/api/admin/glasses/yok", json={"name": "x"}).status_code == 404


def test_list_and_search_users(admin_client, make_client):
    for i, name in enumerate(["Zeynep", "Mehmet_1"]):
        register(make_client(), email=f"u{i}@ornek.com", name=name)
    data = admin_client.get("/api/admin/users").json()
    assert data["total"] == 3
    assert {"password_hash", "token_hash"}.isdisjoint(data["items"][0])
    assert [u["display_name"] for u in admin_client.get("/api/admin/users?q=zey").json()["items"]] == ["Zeynep"]
    assert admin_client.get("/api/admin/users?q=_").json()["total"] == 1  # joker değil, düz metin
    assert admin_client.get("/api/admin/users?limit=1").json()["items"].__len__() == 1


def test_deactivate_user_revokes_sessions(admin_client, user_client, db):
    uid = user_client.get("/api/auth/me").json()["user"]["id"]
    r = admin_client.patch(f"/api/admin/users/{uid}", json={"is_active": False})
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert db.query(UserSession).filter_by(user_id=uid).count() == 0
    assert user_client.get("/api/auth/me").json() == {"user": None}
    assert user_client.post("/api/glasses/round-gold/reviews", json={"rating": 5}).status_code == 401
    assert login(user_client, "ayse@ornek.com").status_code == 403
    assert admin_client.patch(f"/api/admin/users/{uid}", json={"is_active": True}).status_code == 200
    assert login(user_client, "ayse@ornek.com").status_code == 200


def test_admin_cannot_deactivate_self(admin_client):
    me = admin_client.get("/api/auth/me").json()["user"]
    assert admin_client.patch(f"/api/admin/users/{me['id']}", json={"is_active": False}).status_code == 400


@pytest.mark.parametrize("body", [{}, {"role": "admin"}, {"is_active": "evet"}])
def test_update_user_validation(admin_client, db, body):
    u = create_user(db)
    assert admin_client.patch(f"/api/admin/users/{u.id}", json=body).status_code == 422


def test_review_moderation_list(admin_client, user_client, db):
    user_client.post("/api/glasses/round-gold/reviews", json={"rating": 2, "comment": "kötü"})
    g = db.query(Glasses).filter_by(slug="classic-black").one()
    db.add(Review(glasses_id=g.id, rating=5))
    db.flush()
    data = admin_client.get("/api/admin/reviews").json()
    assert data["total"] == 2
    authors = {r["author"] for r in data["items"]}
    assert authors == {"Ayşe", "Anonim"}
    rid = next(r["id"] for r in data["items"] if r["author"] == "Ayşe")
    assert admin_client.delete(f"/api/reviews/{rid}").status_code == 204
    assert admin_client.get("/api/admin/reviews").json()["total"] == 1


def test_extended_geometry_fields_are_stored_and_survive_partial_update(admin_client, client):
    """Çokgen cam, çerçeve tipi, şeffaflık ve clubmaster kaşı alanları saklanır; ad değişikliği bunları silmez."""
    body = {
        **NEW,
        "slug": "test-hexagon",
        "lens": {"width": 5.0, "height": 4.3, "p": 4, "sides": 6, "polyRotation": 10, "polyRound": 0.1},
        "rim": {
            "width": 0.1, "depth": 0.14, "material": "metal", "color": "#c9a45c",
            "style": "browline", "browWidth": 0.4, "browColor": "#141416", "opacity": 0.9,
        },
    }
    r = admin_client.post("/api/admin/glasses", json=body)
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["lens"]["sides"] == 6 and g["lens"]["polyRotation"] == 10
    assert g["rim"]["style"] == "browline" and g["rim"]["browColor"] == "#141416"
    assert "topBridge" not in g["lens"] and "opacity" in g["rim"]
    assert admin_client.patch("/api/admin/glasses/test-hexagon", json={"name": "Altıgen Test"}).status_code == 200
    item = next(x for x in client.get("/api/catalog").json() if x["slug"] == "test-hexagon")
    assert item["lens"]["sides"] == 6 and item["rim"]["style"] == "browline"


@pytest.mark.parametrize(
    "lens, rim",
    [
        ({"sides": 3}, {}),
        ({"polyRotation": 90}, {}),
        ({}, {"style": "dotted"}),
        ({}, {"opacity": 0}),
        ({}, {"browColor": "black"}),
    ],
)
def test_extended_geometry_fields_are_validated(admin_client, lens, rim):
    body = {**NEW, "slug": "bad-geometry", "lens": {**NEW["lens"], **lens}, "rim": {**NEW["rim"], **rim}}
    assert admin_client.post("/api/admin/glasses", json=body).status_code == 422


def test_admin_catalog_lists_all_seeded_glasses(admin_client, client):
    """Admin panelindeki katalog listesinde sayfalama yok: seed'deki tüm modeller (30) görünür."""
    admin_list = admin_client.get("/api/admin/glasses").json()
    public = client.get("/api/catalog").json()
    assert len(admin_list) == len(public) == 30
    assert {g["slug"] for g in admin_list} == {g["slug"] for g in public}

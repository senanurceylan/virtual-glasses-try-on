from app.models import Glasses, Review

EXPECTED_ORDER = [
    "classic-black",
    "round-gold",
    "square-tortoise",
    "rectangle-navy",
    "aviator-silver",
    "cat-eye-burgundy",
    "oval-silver",
    "oversized-black",
    "panto-honey",
    "slim-rectangle-black",
    "cat-eye-black",
    "round-tortoise",
    "aviator-gold",
    "wayfarer-tortoise",
    "clubmaster-black",
    "hexagon-gold",
    "octagon-silver",
    "rimless-titanium",
    "half-rim-navy",
    "oversize-round-blush",
    "retro-round-black",
    "geometric-rose",
    "clear-crystal",
    "thin-gold-square",
    "thick-retro-burgundy",
    "butterfly-lilac",
    "modern-cat-eye-mint",
    "double-bridge-silver",
    "sport-graphite",
    "titanium-minimal",
]


def test_list_glasses(client):
    r = client.get("/api/glasses")
    assert r.status_code == 200
    data = r.json()
    assert [g["slug"] for g in data] == EXPECTED_ORDER
    first = data[0]
    assert first["name"] == "Wayfarer"
    assert first["image_path"] == "/glasses/classic-black.png"
    assert first["modes"] == ["2d", "3d"]
    assert first["rating"] == {"average": None, "count": 0}
    assert "lens" not in first  # özet yanıt


def test_glasses_detail(client):
    r = client.get("/api/glasses/aviator-silver")
    assert r.status_code == 200
    g = r.json()
    assert g["name"] == "Aviator"
    assert g["double_bridge"] is True
    assert g["hand_drawn_svg"] is False
    assert g["anchors"] == {"right": {"x": 330, "y": 230}, "left": {"x": 870, "y": 230}}
    assert {"width", "height", "p"} <= set(g["lens"])
    assert {"angularity", "topWeight", "bottomWeight"} <= set(g["traits"])


def test_glasses_detail_404(client):
    r = client.get("/api/glasses/olmayan-gozluk")
    assert r.status_code == 404
    assert r.json()["detail"] == "Gözlük bulunamadı"


def test_rating_summary(client, db):
    g = db.query(Glasses).filter_by(slug="round-gold").one()
    db.add_all([Review(glasses_id=g.id, rating=5, comment="Çok iyi"), Review(glasses_id=g.id, rating=4)])
    db.flush()
    detail = client.get("/api/glasses/round-gold").json()
    assert detail["rating"] == {"average": 4.5, "count": 2}
    listed = {x["slug"]: x for x in client.get("/api/glasses").json()}
    assert listed["round-gold"]["rating"] == {"average": 4.5, "count": 2}
    assert listed["classic-black"]["rating"]["count"] == 0


def test_catalog_has_full_render_parameters(client):
    data = client.get("/api/catalog").json()
    assert [g["slug"] for g in data] == EXPECTED_ORDER
    for g in data:
        assert {"lens", "bridge", "rim", "traits", "anchors", "modes", "rating"} <= set(g)
        assert g["modes"] == ["2d", "3d"]

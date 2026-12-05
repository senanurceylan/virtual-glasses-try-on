from app.models import RecommendationRule


def test_rules_endpoint_reads_from_database(client):
    data = client.get("/api/recommendation-rules").json()
    assert [r["key"] for r in data["rules"]] == ["contrast", "length", "balance", "cheek"]
    assert [r["weight"] for r in data["rules"]] == [1.3, 0.8, 0.8, 0.6]
    assert data["significance_threshold"] == 0.2
    assert "18" in data["score_formula"]


def test_rules_endpoint_reflects_database_changes(client, db):
    rule = db.query(RecommendationRule).filter_by(key="contrast").one()
    rule.weight = 2.0
    rule.positive_face_reason = "değiştirilmiş metin"
    db.flush()
    data = {r["key"]: r for r in client.get("/api/recommendation-rules").json()["rules"]}
    assert data["contrast"]["weight"] == 2.0
    assert data["contrast"]["positive_face_reason"] == "değiştirilmiş metin"

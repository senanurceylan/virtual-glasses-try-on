"""/api/ml/face-shape uçları (Aşama 14).

API testleri, Git'te olmayan gerçek model dosyasına bağımlı olmasın diye 21 özellik adlı küçük sentetik bir
modelle çalışır. Gerçek modelin eğitimdeki çıktılarla aynı tahmini verdiği ayrıca test edilir (dosya varsa).
"""

import json
import logging
import random
from pathlib import Path

import pytest
from sqlalchemy import text

from app.config import get_settings
from app.main import app
from app.ml.service import ModelStore, load_model
from app.ml.svm import SvmModel

MANIFEST = json.loads((Path(__file__).resolve().parents[1] / "app" / "ml" / "model_manifest.json").read_text())
FEATURES = MANIFEST["features"]
CLASSES = MANIFEST["classes"]
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def synthetic_model() -> SvmModel:
    rng = random.Random(7)
    per_class = 2
    n_sv = per_class * len(CLASSES)
    return SvmModel.from_dict(
        {
            "format": "sanal-gozluk/svm-rbf-ovo@1",
            "version": "test-synthetic",
            "features": FEATURES,
            "classes": CLASSES,
            "scaler": {"mean": [130.0 if k == "A" else 0.8 for k in FEATURES], "scale": [5.0 if k == "A" else 0.05 for k in FEATURES]},
            "svm": {
                "gamma": 0.05,
                "n_support": [per_class] * len(CLASSES),
                "support_vectors": [[rng.gauss(0, 1) for _ in FEATURES] for _ in range(n_sv)],
                "dual_coef": [[rng.uniform(-1, 1) for _ in range(n_sv)] for _ in range(len(CLASSES) - 1)],
                "intercept": [rng.uniform(-0.2, 0.2) for _ in range(len(CLASSES) * (len(CLASSES) - 1) // 2)],
            },
        }
    )


def sample_features() -> dict:
    return {k: (131.5 if k == "A" else 0.81) for k in FEATURES}


@pytest.fixture
def ml_store():
    """Sentetik modeli app.state.ml'e koyar (lifespan sonrası), test bitince eskisini geri yükler."""
    previous = getattr(app.state, "ml", None)
    store = ModelStore(model=synthetic_model(), manifest={**MANIFEST, "version": "test-synthetic"})

    def install(s=store):
        app.state.ml = s
        return s

    yield install
    app.state.ml = previous


def test_model_info(client, ml_store):
    ml_store()
    r = client.get("/api/ml/face-shape/model")
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["version"] == "test-synthetic"
    assert [f["key"] for f in body["features"]] == FEATURES and body["classes"] == CLASSES
    assert body["supports_diamond"] is False and body["probability_calibrated"] is False
    assert "kaydedilmez" in body["privacy"]
    assert r.headers["cache-control"] == "no-store"


def test_predict_ok_and_order_independent(client, ml_store):
    store = ml_store()
    feats = sample_features()
    r = client.post("/api/ml/face-shape/predict", json={"features": feats, "model_version": "test-synthetic"})
    assert r.status_code == 200, r.text
    body = r.json()
    expected = store.model.predict([feats[k] for k in FEATURES])
    assert body["label"] == expected["label"] and body["votes"] == expected["votes"]
    assert body["probability"] is None and body["supports_diamond"] is False
    assert sum(body["votes"].values()) == 10 and len(body["pairwise"]) == 10
    assert body["pairwise"][0]["pair"] == ["heart", "oblong"]
    # Aynı özellikler ters sırada gönderilse de sonuç aynı (sunucu eğitim sırasına dizer).
    shuffled = dict(reversed(list(feats.items())))
    assert client.post("/api/ml/face-shape/predict", json={"features": shuffled}).json() == body


def test_wrong_order_as_list_is_rejected(client, ml_store):
    ml_store()
    r = client.post("/api/ml/face-shape/predict", json={"features": list(sample_features().values())})
    assert r.status_code == 422


@pytest.mark.parametrize(
    "mutate, needle",
    [
        (lambda f: f.pop("L"), "missing"),
        (lambda f: f.update(extra=1.0), "unexpected"),
        (lambda f: f.update(L=50.0), "Aralık"),
        (lambda f: f.update(A=10.0), "Aralık"),
        (lambda f: f.update(w05=-0.1), "Aralık"),
    ],
)
def test_invalid_feature_sets(client, ml_store, mutate, needle):
    ml_store()
    feats = sample_features()
    mutate(feats)
    r = client.post("/api/ml/face-shape/predict", json={"features": feats})
    assert r.status_code == 422 and needle in json.dumps(r.json(), ensure_ascii=False)


@pytest.mark.parametrize("bad", ["0.8", True, None, [0.8]])
def test_non_numeric_values_rejected(client, ml_store, bad):
    ml_store()
    feats = sample_features()
    feats["F"] = bad
    assert client.post("/api/ml/face-shape/predict", json={"features": feats}).status_code == 422


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity"])
def test_nan_and_infinity_rejected(client, ml_store, literal):
    ml_store()
    body = json.dumps({"features": sample_features()}).replace('"F": 0.81', f'"F": {literal}')
    r = client.post("/api/ml/face-shape/predict", content=body, headers={"Content-Type": "application/json"})
    assert r.status_code == 422


def test_validation_errors_do_not_echo_submitted_values(client, ml_store):
    """Gizlilik: 422 yanıtı gönderilen özellik değerlerini geri yansıtmaz (yalnızca alan adı/mesaj)."""
    ml_store()
    feats = sample_features()
    feats["F"] = "0.8123456789"
    r = client.post("/api/ml/face-shape/predict", json={"features": feats})
    assert r.status_code == 422
    assert "0.8123456789" not in r.text and "input" not in r.json()["detail"][0]
    feats = sample_features()
    feats["L"] = 47.123456
    r = client.post("/api/ml/face-shape/predict", json={"features": feats})
    assert r.status_code == 422 and "47.123456" not in r.text


def test_unknown_top_level_field_rejected(client, ml_store):
    ml_store()
    r = client.post("/api/ml/face-shape/predict", json={"features": sample_features(), "landmarks": [[0.1, 0.2, 0.0]]})
    assert r.status_code == 422


def test_version_mismatch_409(client, ml_store):
    ml_store()
    r = client.post("/api/ml/face-shape/predict", json={"features": sample_features(), "model_version": "eski"})
    assert r.status_code == 409


def test_missing_model_503_and_rest_of_app_works(client, ml_store, tmp_path):
    ml_store(load_model(tmp_path / "yok.json"))
    info = client.get("/api/ml/face-shape/model").json()
    assert info["available"] is False and "bulunamadı" in info["error"]
    assert info["classes"] == CLASSES  # sürüm/sınıf bilgisi manifest'ten
    r = client.post("/api/ml/face-shape/predict", json={"features": sample_features()})
    assert r.status_code == 503
    assert client.get("/health").status_code == 200
    assert client.get("/api/catalog").status_code == 200


def test_rate_limit(client, ml_store, monkeypatch):
    from app.routers import ml as ml_router

    ml_store()
    monkeypatch.setattr(ml_router.ml_limiter, "limit", 3)
    codes = [client.post("/api/ml/face-shape/predict", json={"features": sample_features()}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_cross_origin_post_rejected(client, ml_store):
    ml_store()
    r = client.post("/api/ml/face-shape/predict", json={"features": sample_features()}, headers={"Origin": "https://kotu.example"})
    assert r.status_code == 403


def test_features_not_stored_or_logged(client, ml_store, db, caplog):
    ml_store()
    tables = [t for (t,) in db.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))]
    count = lambda: {t: db.execute(text(f'SELECT count(*) FROM "{t}"')).scalar() for t in tables}  # noqa: E731
    before = count()
    feats = sample_features()
    feats["L"] = 1.234567891  # günlükte aranacak belirgin değer
    with caplog.at_level(logging.DEBUG):
        assert client.post("/api/ml/face-shape/predict", json={"features": feats}).status_code == 200
    assert count() == before
    assert "1.234567891" not in caplog.text


@pytest.mark.skipif(not get_settings().ml_model_path.is_file(), reason="Model dosyası kurulmamış")
def test_real_model_api_matches_training_outputs(client):
    # Lifespan gerçek modeli yükledi; sentetik referans girdilerde scikit-learn etiketleri birebir aynı olmalı.
    store = app.state.ml
    assert store.available, store.error
    ref = json.loads((FIXTURES / "svm_reference.json").read_text())
    for case in ref["cases"][:20]:
        feats = dict(zip(ref["features"], case["x"]))
        r = client.post("/api/ml/face-shape/predict", json={"features": feats, "model_version": ref["model_version"]})
        assert r.status_code == 200, r.text
        assert r.json()["label"] == case["label"]
        assert [p["decision"] for p in r.json()["pairwise"]] == pytest.approx(case["pairwise_decision"], abs=1e-9)

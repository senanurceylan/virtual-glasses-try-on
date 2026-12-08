"""Saf Python SVM tahmincisi (app/ml/svm.py) ve model yükleme (app/ml/service.py)."""

import hashlib
import json
import math
from pathlib import Path

import pytest

from app.config import get_settings
from app.ml.service import MANIFEST_PATH, load_model
from app.ml.svm import ModelFormatError, SvmModel

FIXTURES = Path(__file__).resolve().parent / "fixtures"
REAL_MODEL = get_settings().ml_model_path


def tiny_dict(**over) -> dict:
    """3 sınıf, 2 özellik, sınıf başına 1 destek vektörü: karar değerleri elle hesaplanabilir."""
    d = {
        "format": "sanal-gozluk/svm-rbf-ovo@1",
        "version": "tiny-1",
        "features": ["a", "b"],
        "classes": ["x", "y", "z"],
        "scaler": {"mean": [0.0, 0.0], "scale": [1.0, 1.0]},
        "svm": {
            "gamma": 0.5,
            "n_support": [1, 1, 1],
            "support_vectors": [[0.0, 0.0], [2.0, 0.0], [0.0, 2.0]],
            "dual_coef": [[1.0, -1.0, 0.0], [1.0, 0.0, -1.0]],
            "intercept": [0.0, 0.0, 0.0],
        },
    }
    d.update(over)
    return d


def test_tiny_model_matches_hand_computation():
    m = SvmModel.from_dict(tiny_dict())
    z = [0.1, 0.2]
    k = [math.exp(-0.5 * ((z[0] - sx) ** 2 + (z[1] - sy) ** 2)) for sx, sy in [(0, 0), (2, 0), (0, 2)]]
    # libsvm: f_ij = Σ_{s∈i} α^{(j−1)}_s K + Σ_{s∈j} α^{(i)}_s K + b
    f01 = 1.0 * k[0] + (-1.0) * k[1]  # dual_coef[0][0]·K(x) + dual_coef[0][1]·K(y)
    f02 = 1.0 * k[0] + 0.0 * k[2]  # dual_coef[1][0]·K(x) + dual_coef[0][2]·K(z)
    f12 = 0.0 * k[1] + (-1.0) * k[2]  # dual_coef[1][1]·K(y) + dual_coef[1][2]·K(z)
    out = m.predict(z)
    assert out["pairwise_decision"] == pytest.approx([f01, f02, f12])
    assert out["label"] == "x"
    assert out["votes"] == {"x": 2, "y": 0, "z": 1}


def test_standardization_is_applied():
    m = SvmModel.from_dict(tiny_dict(scaler={"mean": [10.0, 10.0], "scale": [2.0, 2.0]}))
    a, b = m.predict([10.2, 10.4]), SvmModel.from_dict(tiny_dict()).predict([0.1, 0.2])
    assert a["label"] == b["label"] and a["pairwise_decision"] == pytest.approx(b["pairwise_decision"], abs=1e-12)


def test_tie_goes_to_first_class():
    m = SvmModel.from_dict(tiny_dict(svm={**tiny_dict()["svm"], "dual_coef": [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]], "intercept": [-1.0, 1.0, -1.0]}))
    # (x,y) → y, (x,z) → x, (y,z) → z: her sınıf 1 oy; eşitlikte ilk sınıf
    out = m.predict([0.0, 0.0])
    assert out["votes"] == {"x": 1, "y": 1, "z": 1} and out["label"] == "x"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(format="pickle"),
        lambda d: d.update(features=["a", "a"]),
        lambda d: d["scaler"].update(scale=[1.0, 0.0]),
        lambda d: d["scaler"].update(mean=[0.0]),
        lambda d: d["svm"].update(gamma=-1),
        lambda d: d["svm"].update(n_support=[1, 1]),
        lambda d: d["svm"].update(support_vectors=[[0.0, 0.0]]),
        lambda d: d["svm"].update(intercept=[0.0]),
        lambda d: d["svm"]["support_vectors"][0].__setitem__(0, float("nan")),
        lambda d: d["svm"]["dual_coef"][0].__setitem__(0, True),
        lambda d: d.pop("svm"),
    ],
)
def test_invalid_model_is_rejected(mutate):
    d = tiny_dict()
    mutate(d)
    with pytest.raises(ModelFormatError):
        SvmModel.from_dict(d)


def test_wrong_feature_count_raises():
    with pytest.raises(ValueError):
        SvmModel.from_dict(tiny_dict()).predict([1.0])


# ---------------------------------------------------------------- yükleme ve bütünlük


def write_model(tmp_path: Path, data: dict, sha: str | None = None) -> tuple[Path, Path]:
    raw = json.dumps(data).encode()
    model = tmp_path / "m.json"
    model.write_bytes(raw)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"version": data["version"], "sha256": sha or hashlib.sha256(raw).hexdigest(), "features": data["features"], "classes": data["classes"]})
    )
    return model, manifest


def test_load_ok(tmp_path):
    store = load_model(*write_model(tmp_path, tiny_dict()))
    assert store.available and store.error is None


def test_load_missing_file_does_not_raise(tmp_path):
    _, manifest = write_model(tmp_path, tiny_dict())
    store = load_model(tmp_path / "yok.json", manifest)
    assert not store.available and "bulunamadı" in store.error


def test_load_sha_mismatch(tmp_path):
    store = load_model(*write_model(tmp_path, tiny_dict(), sha="0" * 64))
    assert not store.available and "SHA-256" in store.error


def test_load_invalid_json(tmp_path):
    model, manifest = write_model(tmp_path, tiny_dict())
    model.write_bytes(b"{bozuk")
    m = json.loads(manifest.read_text())
    m["sha256"] = hashlib.sha256(b"{bozuk").hexdigest()
    manifest.write_text(json.dumps(m))
    store = load_model(model, manifest)
    assert not store.available and "geçersiz" in store.error


def test_load_manifest_feature_order_mismatch(tmp_path):
    model, manifest = write_model(tmp_path, tiny_dict())
    m = json.loads(manifest.read_text())
    m["features"] = ["b", "a"]  # yanlış özellik sırası
    manifest.write_text(json.dumps(m))
    store = load_model(model, manifest)
    assert not store.available and "uyuşmuyor" in store.error


# ---------------------------------------------------------------- gerçek model = eğitimdeki scikit-learn çıktıları

real = pytest.mark.skipif(not REAL_MODEL.is_file(), reason="Model dosyası kurulmamış (backend/README.md → ML modeli)")


def test_committed_manifest_is_consistent():
    m = json.loads(MANIFEST_PATH.read_text())
    assert len(m["features"]) == 21 and m["classes"] == ["heart", "oblong", "oval", "round", "square"]
    assert m["supports_diamond"] is False and m["probability_calibrated"] is False
    assert m["export_check"]["label_mismatch"] == 0


@real
def test_real_model_matches_sklearn_reference():
    store = load_model(REAL_MODEL)
    assert store.available, store.error
    ref = json.loads((FIXTURES / "svm_reference.json").read_text())
    assert ref["model_sha256"] == store.manifest["sha256"]
    assert ref["features"] == list(store.model.features)
    for case in ref["cases"]:
        out = store.model.predict(case["x"])
        assert out["label"] == case["label"]
        assert out["pairwise_decision"] == pytest.approx(case["pairwise_decision"], abs=1e-9)

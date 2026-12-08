"""Aşama 14: Seçilen SVM modelini (SVM RBF + 21 özellik) backend için güvenli JSON biçimine aktarır.

Kullanım (sanal-gozluk/ klasöründen, train.py çalıştırıldıktan sonra):
    ml/.venv/bin/python -I ml/export_model.py

Üretilenler
    backend/models/face_shape_svm.json      model (Git dışında; destek vektörleri eğitim verisinden türetilir)
    backend/app/ml/model_manifest.json      sürüm, SHA-256, özellik sırası, sınıflar (Git'te; bütünlük kontrolü)
    backend/tests/fixtures/svm_reference.json  sentetik girdiler + scikit-learn çıktıları (Git'te; görüntüden
                                            türetilmiş veri içermez)
    src/data/mlResults.json                 arayüzdeki akademik panelin gerçek deney sonuçları (Git'te)

Doğrulama: aynı 21 özellikle scikit-learn ile saf Python tahmincisi (backend/app/ml/svm.py) tüm temiz veride
(4.846 örnek) karşılaştırılır; tek bir etiket farkı ya da 1e-9'dan büyük karar değeri farkı varsa betik durur.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np

ML = Path(__file__).resolve().parent
ROOT = ML.parent
sys.path.insert(0, str(ML))
sys.path.insert(0, str(ROOT / "backend"))

from app.ml.svm import SvmModel  # noqa: E402
from train import FEATURE_SETS, LABELS, build_features, load_clean  # noqa: E402

SELECTED = ("SVM_RBF", "C_B+profil")
VERSION = "svm-rbf-21f-v1"
MODEL_OUT = ROOT / "backend" / "models" / "face_shape_svm.json"
MANIFEST_OUT = ROOT / "backend" / "app" / "ml" / "model_manifest.json"
REFERENCE_OUT = ROOT / "backend" / "tests" / "fixtures" / "svm_reference.json"
UI_OUT = ROOT / "src" / "data" / "mlResults.json"

FEATURE_INFO = {
    "L": "Yüz uzunluğu (10↔152) / elmacık genişliği (234↔454)",
    "F": "Alın genişliği (54↔284) / elmacık genişliği",
    "J": "Çene köşeleri genişliği (172↔397) / elmacık genişliği",
    "C": "Çene ucu genişliği (149↔378) / elmacık genişliği",
    "A": "Çene köşesi açısı 234–172–152 (iki yanın ortalaması, derece)",
    "temple": "Şakak genişliği (21↔251) / elmacık genişliği",
    "eye_outer": "Dış göz köşeleri arası (33↔263) / elmacık genişliği",
    "mid_jaw": "Çene köşesi ile çene ucu arası genişlik (136↔365) / elmacık genişliği",
    "chin_height": "Çene köşeleri hattının ortasından çene ucuna (152) uzaklık / yüz uzunluğu",
    "forehead_height": "Alın üstünden (10) kaş hattı ortasına (105, 334) uzaklık / yüz uzunluğu",
    "lower_face": "Burun altından (2) çene ucuna (152) uzaklık / yüz uzunluğu",
}
for t in range(10):
    lvl = 5 + 10 * t
    FEATURE_INFO[f"w{lvl:02d}"] = f"Yüz kenar çizgisinin %{lvl} yüksekliğindeki genişliği (alın üstü %0, çene ucu %100) / elmacık genişliği"


def export_model(pipe) -> dict:
    scaler, svc = pipe.named_steps["scale"], pipe.named_steps["clf"]
    if list(svc.classes_) != LABELS:
        raise SystemExit(f"Beklenmeyen sınıf sırası: {svc.classes_}")
    return {
        "format": "sanal-gozluk/svm-rbf-ovo@1",
        "version": VERSION,
        "features": FEATURE_SETS[SELECTED[1]],
        "classes": [str(c) for c in svc.classes_],
        "scaler": {"mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist()},
        "svm": {
            "kernel": "rbf",
            "gamma": float(svc._gamma),
            "C": float(svc.C),
            "n_support": [int(n) for n in svc.n_support_],
            "support_vectors": svc.support_vectors_.tolist(),
            "dual_coef": svc.dual_coef_.tolist(),
            "intercept": svc.intercept_.tolist(),
        },
    }


def verify(pipe, model: SvmModel, X: np.ndarray) -> dict:
    svc = pipe.named_steps["clf"]
    svc.decision_function_shape = "ovo"  # yalnızca karşılaştırma için (tahmini etkilemez)
    ref_dec = pipe.decision_function(X)
    ref_lab = pipe.predict(X)
    max_diff, mism = 0.0, 0
    for x, rd, rl in zip(X, ref_dec, ref_lab):
        out = model.predict(x.tolist())
        max_diff = max(max_diff, float(np.max(np.abs(np.array(out["pairwise_decision"]) - rd))))
        mism += out["label"] != rl
    svc.decision_function_shape = "ovr"
    return {"n": int(len(X)), "label_mismatch": int(mism), "max_abs_decision_diff": max_diff}


def main() -> None:
    pipe = joblib.load(ML / "out" / "models" / f"{SELECTED[0]}_{SELECTED[1]}.joblib")
    data = export_model(pipe)
    model = SvmModel.from_dict(data)

    keep, _ = load_clean()
    X_all, cols = build_features(keep)
    X = X_all[:, [cols.index(c) for c in data["features"]]]
    check = verify(pipe, model, X)
    print("Doğrulama:", check)
    if check["label_mismatch"] or check["max_abs_decision_diff"] > 1e-9:
        raise SystemExit("Saf Python tahmini scikit-learn ile uyuşmuyor")

    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, separators=(",", ":")).encode()
    MODEL_OUT.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()

    metrics = json.loads((ML / "results" / "metrics.json").read_text())
    key = f"{SELECTED[0]}|{SELECTED[1]}"
    t = metrics["test"][key]["all"]
    manifest = {
        "version": VERSION,
        "file": MODEL_OUT.name,
        "sha256": sha,
        "bytes": len(raw),
        "format": data["format"],
        "features": data["features"],
        "classes": data["classes"],
        "n_support_vectors": sum(data["svm"]["n_support"]),
        "hyperparameters": {"C": data["svm"]["C"], "gamma": data["svm"]["gamma"]},
        "probability_calibrated": False,
        "supports_diamond": False,
        "dataset": "niten19/face-shape-dataset (Kaggle), temizlenmiş 4.846 görüntü; 5 sınıf",
        "evaluation": {
            "test_n": t["n"],
            "test_accuracy": t["accuracy"],
            "test_macro_f1": t["macro_f1"],
            "test_macro_f1_ci95": t["macro_f1_ci95"],
            "cv_macro_f1": metrics["cv"][key]["macro_f1_mean"],
            "note": "Veri seti etiketleriyle uyum; gerçek dünyadaki kesin yüz şekli doğruluğu değildir.",
        },
        "export_check": check,
        "rebuild": "ml/README.md → extract_features.py, audit.py, train.py, export_model.py",
    }
    MANIFEST_OUT.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")

    # Sentetik referans girdiler: ölçekleyici ortalaması etrafında rastgele (görüntüden türetilmemiş).
    rng = np.random.default_rng(2026)
    mean, scale = np.array(data["scaler"]["mean"]), np.array(data["scaler"]["scale"])
    synth = mean + rng.normal(0, 1.2, size=(60, len(mean))) * scale
    svc = pipe.named_steps["clf"]
    svc.decision_function_shape = "ovo"
    ref = {
        "model_version": VERSION,
        "model_sha256": sha,
        "features": data["features"],
        "cases": [
            {"x": x.tolist(), "label": str(lab), "pairwise_decision": dec.tolist()}
            for x, lab, dec in zip(synth, pipe.predict(synth), pipe.decision_function(synth))
        ],
    }
    svc.decision_function_shape = "ovr"
    REFERENCE_OUT.parent.mkdir(parents=True, exist_ok=True)
    REFERENCE_OUT.write_text(json.dumps(ref, indent=0) + "\n")

    write_ui_results(metrics, manifest)
    print(f"Model: {MODEL_OUT} ({len(raw)} B, sha256 {sha[:16]}…)")


def write_ui_results(m: dict, manifest: dict) -> None:
    """Akademik panel verisi: yalnızca toplu sonuçlar (görüntü, yol ya da yüz noktası yok)."""
    keys = ["Geometrik", "RandomForest|A_mevcut5", "SVM_RBF|A_mevcut5", "RandomForest|B_5+6oran", "SVM_RBF|B_5+6oran", "RandomForest|C_B+profil", "SVM_RBF|C_B+profil"]
    r3 = lambda v: round(float(v), 3)  # noqa: E731
    methods = []
    for k in keys:
        t, c = m["test"][k], m["cv"][k]
        methods.append(
            {
                "key": k,
                "cv_macro_f1": r3(c["macro_f1_mean"]),
                "cv_macro_f1_ci95": [r3(v) for v in c["macro_f1_ci95"]],
                "cv_accuracy": r3(c["accuracy_mean"]),
                "test_accuracy": r3(t["all"]["accuracy"]),
                "test_accuracy_ci95": [r3(v) for v in t["all"]["accuracy_ci95"]],
                "test_macro_precision": r3(t["all"]["macro_precision"]),
                "test_macro_recall": r3(t["all"]["macro_recall"]),
                "test_macro_f1": r3(t["all"]["macro_f1"]),
                "test_macro_f1_ci95": [r3(v) for v in t["all"]["macro_f1_ci95"]],
                "f1_by_class": {kk: r3(v) for kk, v in t["all"]["f1_by_class"].items()},
                "gate_ok_macro_f1": r3(t["gate_ok"]["macro_f1"]),
                "gate_ok_accuracy": r3(t["gate_ok"]["accuracy"]),
                "confusion": t["confusion_all"],
                "confusion_columns": t["confusion_columns"],
                "timing": {kk: round(float(v), 4) for kk, v in m["timing"].get(k, {}).items()},
                "nested_cv_fit_seconds": round(float(c.get("nested_cv_fit_seconds", 0.0)), 1),
            }
        )
    sel = "SVM_RBF|C_B+profil"
    imp = m["importance"][sel]["permutation_macro_f1_drop_cv"]
    meta = m["meta"]
    out = {
        "source": "ml/results/metrics.json (Aşama 13, seed 13; iki çalıştırmada aynı sonuç)",
        "model_version": manifest["version"],
        "selected": sel,
        "labels": LABELS,
        "features": [{"key": k, "text": FEATURE_INFO[k]} for k in manifest["features"]],
        "feature_sets": {k: len(v) for k, v in FEATURE_SETS.items()},
        "data": meta["data"],
        "split": {"dev": meta["split"]["dev"], "test": meta["split"]["test"], "test_gate_ok": meta["split"]["test_gate_ok"]},
        "groups": {"n_groups": meta["groups"]["n_groups"], "pairs_linked": meta["groups"]["pairs_linked"], "rule": meta["groups"]["rule"]},
        "methods": methods,
        "importance": sorted(({"key": k, "drop": r3(v)} for k, v in imp.items()), key=lambda d: -d["drop"]),
        "best_params": m["best_params"][sel],
        "significance": m["significance_test"],
        "total_seconds": round(float(meta["total_seconds"]), 1),
        "machine": "MacBook Air M2 (8 çekirdek CPU, 16 GB), scikit-learn " + meta["versions"]["sklearn"],
    }
    UI_OUT.parent.mkdir(parents=True, exist_ok=True)
    UI_OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()

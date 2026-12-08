"""Python (ml/face_features.py) ile JS (src/core) özellik hesaplarının tutarlılığını doğrular (Aşama 12).

Aynı 478 nokta, aynı dönüşüm matrisi ve aynı örnek pikseller iki tarafa verilir; sonuçlar karşılaştırılır.
Yani kontrol edilen, FORMÜLLERİN aynı olmasıdır. (MediaPipe'ın tarayıcıda GPU/WASM ile ürettiği noktalar
Python CPU çıktısından az farklı olabilir; bu, ayrıca landmark_runtime_note olarak raporlanır.)

Kullanım (sanal-gozluk/ klasöründen):  ml/.venv/bin/python -I ml/parity_check.py [--n 300]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from face_features import (  # noqa: E402
    CHEEK_POINTS,
    FEATURE_KEYS,
    FOREHEAD_POINTS,
    classify_face_shape,
    euler_from_matrix,
    measure_face,
    sample_pixels,
    skin_coverage,
    width_profile,
)
from extract_features import extra_features  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

# pose_deg: JS matrisi önce kuaterniyona (Matrix4.decompose) sonra Euler'e çevirir, Python doğrudan
# matristen hesaplar. Matris float32 saklandığı için tam ortonormal değildir (~1e-7); iki yol bu yüzden
# ~1e-5° farklı sonuç verir. Kapı eşiği 12° olduğundan pratikte etkisizdir.
TOL = {"ratio": 1e-9, "angle_deg": 1e-6, "pose_deg": 1e-4, "prob": 1e-9, "skin": 1e-12}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--out", default=ROOT / "ml" / "out", type=Path)
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--seed", type=int, default=12)
    args = ap.parse_args()

    lm = np.load(args.out / "landmarks.npz")
    keys, faces, mats = lm["keys"], lm["faces"].astype(np.float64), lm["matrices"].astype(np.float64)
    idx = np.random.default_rng(args.seed).choice(len(keys), size=min(args.n, len(keys)), replace=False)

    samples, py = [], {}
    for i in idx:
        key = str(keys[i])
        img = ImageOps.exif_transpose(Image.open(args.data / key))
        rgb = np.asarray(img.convert("RGB"))
        face, mat = faces[i], mats[i]
        fh_px, ck_px = sample_pixels(rgb, face, FOREHEAD_POINTS), sample_pixels(rgb, face, CHEEK_POINTS)
        samples.append(
            {
                "key": key,
                "width": img.width,
                "height": img.height,
                "face": face.tolist(),
                "matrix_colmajor": mat.T.flatten().tolist(),  # three.js Matrix4.fromArray sütun öncelikli
                "forehead_rgb": fh_px.tolist(),
                "cheek_rgb": ck_px.tolist(),
            }
        )
        m = measure_face(face, img.width, img.height)
        c = classify_face_shape(m["ratios"])
        py[key] = {
            "m": m,
            "c": c,
            "angles": euler_from_matrix(mat),
            "forehead": skin_coverage(fh_px, ck_px),
            "ml": {**m["ratios"], **extra_features(face, img.width, img.height), **width_profile(face, img.width, img.height)},
        }

    tmp_in, tmp_out = args.out / "parity_in.json", args.out / "parity_out.json"
    tmp_in.write_text(json.dumps(samples))
    subprocess.run(["node", str(ROOT / "ml" / "js_parity.mjs"), str(tmp_in), str(tmp_out)], check=True, cwd=ROOT)
    js = {r["key"]: r for r in json.loads(tmp_out.read_text())}

    diff = {k: 0.0 for k in (*FEATURE_KEYS, "px", "mouth", "asym", "prob", "margin", "yaw", "pitch", "roll", "forehead")}
    label_mismatch = []
    ml_diff: dict[str, float] = {}
    for key, p in py.items():
        j = js[key]
        for k in FEATURE_KEYS:
            diff[k] = max(diff[k], abs(p["m"]["ratios"][k] - j["ratios"][k]))
        diff["px"] = max(diff["px"], max(abs(p["m"]["px"][k] - j["px"][k]) / j["px"][k] for k in j["px"]))
        diff["mouth"] = max(diff["mouth"], abs(p["m"]["mouthOpen"] - j["mouthOpen"]))
        diff["asym"] = max(diff["asym"], abs(p["m"]["angleAsymmetry"] - j["angleAsymmetry"]))
        diff["prob"] = max(diff["prob"], abs(p["c"]["probability"] - j["probability"]))
        diff["margin"] = max(diff["margin"], abs(p["c"]["margin"] - j["margin"]))
        for a in ("yaw", "pitch", "roll"):
            diff[a] = max(diff[a], abs(p["angles"][a] - j["angles"][a]))
        if p["forehead"] is not None or j["forehead"] is not None:
            diff["forehead"] = max(diff["forehead"], abs((p["forehead"] or 0) - (j["forehead"] or 0)))
        for k, v in p["ml"].items():
            if k not in j["ml"]:
                continue  # yalnızca modelin 21 özelliği karşılaştırılır
            ml_diff[k] = max(ml_diff.get(k, 0.0), abs(float(v) - j["ml"][k]))
        if p["c"]["shape"] != j["shape"]:
            label_mismatch.append(key)

    ok = (
        all(diff[k] <= TOL["ratio"] for k in ("L", "F", "J", "C", "px", "mouth"))
        and all(diff[k] <= TOL["angle_deg"] for k in ("A", "asym"))
        and all(diff[k] <= TOL["pose_deg"] for k in ("yaw", "pitch", "roll"))
        and diff["prob"] <= TOL["prob"]
        and diff["margin"] <= TOL["prob"]
        and diff["forehead"] <= TOL["skin"]
        and not label_mismatch
        and len(ml_diff) == 21
        and all(v <= (TOL["angle_deg"] if k == "A" else TOL["ratio"]) for k, v in ml_diff.items())
    )
    report = {"n": len(py), "max_abs_diff": diff, "ml21_max_abs_diff": ml_diff, "ml21_worst": max(ml_diff.values()), "shape_mismatch": label_mismatch, "tolerances": TOL, "pass": ok}
    (args.out / "parity_report.json").write_text(json.dumps(report, indent=2))
    tmp_in.unlink()
    tmp_out.unlink()
    print(json.dumps(report, indent=2))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

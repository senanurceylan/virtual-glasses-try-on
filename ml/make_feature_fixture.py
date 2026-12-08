"""tests/fixtures/mlFeaturesCanonical.json: kanonik yüz ağından (görüntü değil) Python ile hesaplanan 21 özellik.

JS testleri (tests/mlFeatures.test.js) aynı yüzü aynı yolla kurup sonuçları bu değerlerle karşılaştırır.
Kullanım: ml/.venv/bin/python -I ml/make_feature_fixture.py
"""

import json
import math
import sys
from pathlib import Path

import numpy as np

ML = Path(__file__).resolve().parent
ROOT = ML.parent
sys.path.insert(0, str(ML))
from extract_features import extra_features  # noqa: E402
from face_features import measure_face, width_profile  # noqa: E402

ML_FEATURES = ["L", "F", "J", "C", "A", "temple", "eye_outer", "mid_jaw", "chin_height", "forehead_height", "lower_face"] + [
    f"w{5 + 10 * i:02d}" for i in range(10)
]
CASES = [{"width": 1280, "height": 720, "scale": 0.012, "roll": 0.0}, {"width": 640, "height": 480, "scale": 0.02, "roll": 8.0}]


def build(canon: np.ndarray, width: int, height: int, scale: float, roll: float) -> np.ndarray:
    """Kanonik ağ (cm; y yukarı, z kameraya doğru) → normalize MediaPipe noktaları (y aşağı, z uzağa).
    roll derece kadar görüntü düzleminde döndürülür; x ve y en-boy oranına göre ayrı ölçeklenir."""
    r = math.radians(roll)
    X = canon[:, 0] * math.cos(r) - canon[:, 1] * math.sin(r)
    Y = canon[:, 0] * math.sin(r) + canon[:, 1] * math.cos(r)
    px = scale * width  # 1 cm kaç piksel (genişliğe göre)
    return np.stack([0.5 + X * px / width, 0.5 - Y * px / height, -canon[:, 2] * px / width], axis=1)


def main() -> None:
    canon = np.array(json.loads((ROOT / "tests" / "fixtures" / "canonicalFace.json").read_text()), dtype=np.float64)
    out = []
    for c in CASES:
        face = build(canon, **c)
        f = {**measure_face(face, c["width"], c["height"])["ratios"], **extra_features(face, c["width"], c["height"]), **width_profile(face, c["width"], c["height"])}
        out.append({**c, "expected": {k: float(f[k]) for k in ML_FEATURES}})
    (ROOT / "tests" / "fixtures" / "mlFeaturesCanonical.json").write_text(json.dumps({"features": ML_FEATURES, "cases": out}, indent=1) + "\n")
    print(json.dumps(out[0]["expected"], indent=0)[:400])


if __name__ == "__main__":
    main()

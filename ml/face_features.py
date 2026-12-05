"""Yüz şekli özellikleri: src/core/faceShape.js, faceShapeEstimator.js, headPose.js ve skinCheck.js'in
Python karşılığı (Aşama 12).

Bu dosya mevcut geometrik algoritmayı DEĞİŞTİRMEZ; aynı formülleri veri seti üzerinde çalıştırmak için
birebir taşır. Sabitler JS ile aynıdır; tutarlılık `parity_check.py` + `js_parity.mjs` ile doğrulanır.

Noktalar MediaPipe Face Landmarker'ın 478 normalize noktasıdır: x, y ∈ [0, 1] (görüntü genişliği /
yüksekliğine göre), z göreli derinlik (x ile aynı ölçekte) → piksele çevirirken z·genişlik.
"""

from __future__ import annotations

import math

import numpy as np

# ---------------------------------------------------------------- faceShape.js

SHAPE_LANDMARKS = {
    "forehead": (54, 284),
    "cheekbone": (234, 454),
    "jaw": (172, 397),
    "chin": (149, 378),
    "length": (10, 152),
    "jawAngle": (234, 172, 152),
    "mouth": ((13, 14), (82, 87), (312, 317)),
}

CANONICAL = {"L": 1.153, "F": 0.819, "J": 0.775, "C": 0.419, "A": 132.2}

SIGMA = {"L": 0.05, "F": 0.03, "J": 0.03, "C": 0.03, "A": 5}
FEATURE_KEYS = ("L", "F", "J", "C", "A")

SHAPES = {
    "oval": {"L": 1.2, "F": 0.82, "J": 0.76, "C": 0.41, "A": 134},
    "round": {"L": 1.05, "F": 0.81, "J": 0.8, "C": 0.43, "A": 140},
    "square": {"L": 1.07, "F": 0.84, "J": 0.85, "C": 0.47, "A": 127},
    "heart": {"L": 1.15, "F": 0.87, "J": 0.72, "C": 0.37, "A": 133},
    "oblong": {"L": 1.32, "F": 0.81, "J": 0.78, "C": 0.42, "A": 132},
    "diamond": {"L": 1.17, "F": 0.75, "J": 0.71, "C": 0.38, "A": 136},
}


def _pt(face: np.ndarray, i: int, width: float, height: float) -> np.ndarray:
    """face: (478, 3) normalize → piksel uzayında 3D nokta (z·genişlik)."""
    x, y, z = face[i]
    return np.array([x * width, y * height, z * width], dtype=np.float64)


def _dist3(a: np.ndarray, b: np.ndarray) -> float:
    return float(math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]))


def _angle2d(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    ux, uy = a[0] - b[0], a[1] - b[1]
    vx, vy = c[0] - b[0], c[1] - b[1]
    cos = (ux * vx + uy * vy) / (math.hypot(ux, uy) * math.hypot(vx, vy))
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


def measure_face(face: np.ndarray, width: float, height: float) -> dict:
    """faceShape.js measureFace ile aynı: piksel ölçümleri, oranlar, ağız açıklığı, çene açısı farkı."""
    P = lambda i: _pt(face, i, width, height)  # noqa: E731
    d = lambda pair: _dist3(P(pair[0]), P(pair[1]))  # noqa: E731
    L = SHAPE_LANDMARKS
    cheek = d(L["cheekbone"])
    px = {
        "forehead": d(L["forehead"]),
        "cheekbone": cheek,
        "jaw": d(L["jaw"]),
        "chin": d(L["chin"]),
        "length": d(L["length"]),
    }
    angle_r = _angle2d(P(234), P(172), P(152))
    angle_l = _angle2d(P(454), P(397), P(152))
    return {
        "px": px,
        "ratios": {
            "L": px["length"] / cheek,
            "F": px["forehead"] / cheek,
            "J": px["jaw"] / cheek,
            "C": px["chin"] / cheek,
            "A": (angle_r + angle_l) / 2,
        },
        "mouthOpen": sum(d(p) for p in L["mouth"]) / len(L["mouth"]) / cheek,
        "angleAsymmetry": abs(angle_r - angle_l),
    }


def classify_face_shape(ratios: dict) -> dict:
    """faceShape.js classifyFaceShape ile aynı (prototip + σ ağırlıklı uzaklık, softmax benzeri olasılık)."""
    ranking = []
    for shape, proto in SHAPES.items():
        d2 = sum(((ratios[k] - proto[k]) / SIGMA[k]) ** 2 for k in FEATURE_KEYS)
        ranking.append({"shape": shape, "distance": math.sqrt(d2)})
    min_d = min(r["distance"] for r in ranking)
    weights = [math.exp(-(r["distance"] ** 2 - min_d**2) / 2) for r in ranking]
    total = sum(weights)
    for r, w in zip(ranking, weights):
        r["probability"] = w / total
    # JS Array.prototype.sort kararlıdır; Python sorted da kararlı → eşitlikte aynı sıra.
    ranking.sort(key=lambda r: -r["probability"])
    top, second = ranking[0], ranking[1]
    return {
        "shape": top["shape"],
        "probability": top["probability"],
        "margin": top["probability"] - second["probability"],
        "distance": top["distance"],
        "ranking": ranking,
    }


# ---------------------------------------------------------------- headPose.js (eulerAngles, 'YXZ')


def euler_from_matrix(m: np.ndarray) -> dict:
    """MediaPipe 4×4 dönüşüm matrisinden yaw/pitch/roll (derece), three.js Euler 'YXZ' ile aynı.

    three.js Matrix4.decompose ölçeği sütun normlarıyla ayırır; burada da dönme kısmı sütun
    normlarına bölünür. (decompose determinant < 0 ise x ölçeğini ters çevirir; MediaPipe
    matrisinde determinant pozitiftir.)
    """
    r = np.asarray(m, dtype=np.float64)[:3, :3].copy()
    r /= np.linalg.norm(r, axis=0, keepdims=True)
    m13, m23, m33 = r[0, 2], r[1, 2], r[2, 2]
    m11, m21, m22, m31 = r[0, 0], r[1, 0], r[1, 1], r[2, 0]
    x = math.asin(-max(-1.0, min(1.0, m23)))
    if abs(m23) < 0.9999999:
        y = math.atan2(m13, m33)
        z = math.atan2(m21, m22)
    else:
        y = math.atan2(-m31, m11)
        z = 0.0
    return {"yaw": math.degrees(y), "pitch": math.degrees(x), "roll": math.degrees(z)}


# ---------------------------------------------------------------- faceShapeEstimator.js (tek kare kapıları)

ESTIMATOR_DEFAULTS = {
    "maxYaw": 12,
    "maxPitch": 12,
    "maxRoll": 15,
    "minCheekPx": 110,
    "mouthEnter": 0.045,
    "maxAngleAsymmetry": 15,
    "minForehead": 0.6,
}

PLAUSIBLE = {"L": (0.85, 1.6), "F": (0.6, 1.05), "J": (0.55, 1.0), "C": (0.25, 0.65), "A": (105, 165)}

USED_POINTS = sorted(
    {i for v in SHAPE_LANDMARKS.values() for i in (v if isinstance(v[0], int) else [j for p in v for j in p])}
)


def evaluate_gates(face: np.ndarray, m: dict, angles: dict | None, forehead: float | None, o=ESTIMATOR_DEFAULTS) -> dict:
    """evaluateGates ile aynı koşullar. Tek fotoğrafta histerezis yok: ağız açık = açıklık > mouthEnter.

    Not: canlı sistem 30+ karenin medyanını kullanır; burada tek kare vardır.
    """
    pose_ok = angles is not None and (
        abs(angles["yaw"]) <= o["maxYaw"] and abs(angles["pitch"]) <= o["maxPitch"] and abs(angles["roll"]) <= o["maxRoll"]
    )
    pts = face[USED_POINTS]
    in_frame = bool(np.all((pts[:, 0] >= 0.01) & (pts[:, 0] <= 0.99) & (pts[:, 1] >= 0.01) & (pts[:, 1] <= 0.99)))
    plausible = all(lo <= m["ratios"][k] <= hi for k, (lo, hi) in PLAUSIBLE.items())
    return {
        "pose": pose_ok,
        "out-of-frame": in_frame,
        "too-far": m["px"]["cheekbone"] >= o["minCheekPx"],
        "mouth": m["mouthOpen"] <= o["mouthEnter"],
        "implausible": plausible and m["angleAsymmetry"] <= o["maxAngleAsymmetry"],
        "forehead": forehead is None or forehead >= o["minForehead"],
    }


# ---------------------------------------------------------------- skinCheck.js + pixelSampler.js

FOREHEAD_POINTS = [10, 109, 338, 67, 297, 108, 337, 151, 69, 299, 104, 333]
CHEEK_POINTS = [50, 280, 101, 330, 118, 347, 205, 425, 36, 266]
SKIN_DEFAULTS = {"k": 2.5, "minTolerance": 6, "minLumaRatio": 0.55}


def _ycrcb(rgb: np.ndarray) -> np.ndarray:
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
    cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
    return np.stack([y, cr, cb], axis=1)


def skin_coverage(forehead_rgb: np.ndarray, cheek_rgb: np.ndarray, opts=SKIN_DEFAULTS) -> float | None:
    if len(forehead_rgb) == 0 or len(cheek_rgb) == 0:
        return None
    c = _ycrcb(cheek_rgb.astype(np.float64))
    f = _ycrcb(forehead_rgb.astype(np.float64))
    my, mcr, mcb = c.mean(axis=0)
    t_cr = max(opts["k"] * c[:, 1].std(), opts["minTolerance"])
    t_cb = max(opts["k"] * c[:, 2].std(), opts["minTolerance"])
    ok = (np.abs(f[:, 1] - mcr) <= t_cr) & (np.abs(f[:, 2] - mcb) <= t_cb) & (f[:, 0] >= opts["minLumaRatio"] * my)
    return float(ok.mean())


def sample_pixels(image: np.ndarray, face: np.ndarray, indices: list[int]) -> np.ndarray:
    """pixelSampler.js'in basitleştirilmiş karşılığı: her noktanın 3×3 komşuluğu (tam çözünürlükte).

    JS sürümü yüz kutusunu en uzun kenarı 160 px olacak şekilde küçültüp örnekler; burada küçültme
    yapılmaz, bu yüzden piksel değerleri birebir aynı değildir (renk ortalaması yakın olur).
    """
    h, w = image.shape[:2]
    out = []
    for i in indices:
        cx, cy = int(round(face[i, 0] * w)), int(round(face[i, 1] * h))
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                x, y = cx + dx, cy + dy
                if 0 <= x < w and 0 <= y < h:
                    out.append(image[y, x, :3])
    return np.array(out, dtype=np.float64).reshape(-1, 3)


def forehead_coverage(image: np.ndarray, face: np.ndarray) -> float | None:
    return skin_coverage(sample_pixels(image, face, FOREHEAD_POINTS), sample_pixels(image, face, CHEEK_POINTS))


# ---------------------------------------------------------------- Aşama 13: yüz kenar çizgisi genişlik profili

# MediaPipe FACE_OVAL halkası (36 nokta): 10 (alın üstü) → bir yan → 152 (çene ucu) → diğer yan → 10
FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377,
             152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
PROFILE_LEVELS = tuple(round(0.05 + 0.1 * i, 2) for i in range(10))  # 0.05 … 0.95


def _side_x(poly: np.ndarray, y: float, cx: float) -> float:
    """Kenar çizgisinin (bir yanı) y yüksekliğini kestiği x; birden fazla kesişimde merkezden en uzağı."""
    best = None
    for (x0, y0), (x1, y1) in zip(poly[:-1], poly[1:]):
        if (y0 - y) * (y1 - y) <= 0 and y0 != y1:
            x = x0 + (y - y0) / (y1 - y0) * (x1 - x0)
            if best is None or abs(x - cx) > abs(best - cx):
                best = x
    return float("nan") if best is None else best


def width_profile(face: np.ndarray, width: float, height: float, levels=PROFILE_LEVELS) -> dict:
    """Yüz kenar çizgisinin, alın üstü (10) ile çene ucu (152) arasındaki seviyelerdeki genişliği.

    Noktalar piksel uzayında göz hattı yatay olacak şekilde döndürülür (roll etkisi kalkar); genişlikler
    2D elmacık genişliğine (234↔454) bölünür. Seviye t: 0 = alın üstü, 1 = çene ucu.
    """
    xy = face[:, :2] * np.array([width, height])
    eye_l, eye_r = xy[[33, 133]].mean(0), xy[[263, 362]].mean(0)
    a = math.atan2(eye_r[1] - eye_l[1], eye_r[0] - eye_l[0])
    c, s = math.cos(-a), math.sin(-a)
    xy = (xy - xy[FACE_OVAL].mean(0)) @ np.array([[c, s], [-s, c]])
    cheek = float(np.linalg.norm(xy[234] - xy[454]))
    side1 = xy[FACE_OVAL[:19]]
    side2 = xy[FACE_OVAL[18:] + [10]]
    top, bottom = xy[10, 1], xy[152, 1]
    cx = float(xy[[10, 152], 0].mean())
    out = {}
    for t in levels:
        y = top + t * (bottom - top)
        out[f"w{int(round(t * 100)):02d}"] = abs(_side_x(side1, y, cx) - _side_x(side2, y, cx)) / cheek
    return out

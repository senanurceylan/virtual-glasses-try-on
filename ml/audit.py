"""Veri seti denetimi (Aşama 12): tekrarlar, sızıntı, tespit edilemeyen yüzler, kapılar, etiket tutarlılığı.

Model EĞİTMEZ. Yalnızca extract_features.py çıktısını (features.csv, landmarks.npz) analiz eder.

Kullanım (sanal-gozluk/ klasöründen):  ml/.venv/bin/python -I ml/audit.py
Çıktı: ml/out/audit.json (+ ekrana özet)
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from face_features import FEATURE_KEYS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LABELS = ("heart", "oblong", "oval", "round", "square")
EXTRA = ("temple", "eye_outer", "mid_jaw", "chin_height", "forehead_height", "lower_face")


def load_rows(out: Path) -> list[dict]:
    with open(out / "features.csv") as f:
        return list(csv.DictReader(f))


class UnionFind:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)

    def groups(self):
        g = defaultdict(list)
        for x in self.p:
            g[self.find(x)].append(x)
        return [v for v in g.values() if len(v) > 1]


def aligned_shapes(faces: np.ndarray, wh: np.ndarray) -> np.ndarray:
    """Yüz noktalarını (x, y) PİKSEL uzayında öteleme/dönme/ölçekten arındırır: merkez = nokta ortalaması,
    x ekseni göz merkezleri yönü, ölçek = elmacık genişliği. Aynı fotoğrafın kırpılmış veya yeniden
    boyutlandırılmış kopyaları (en-boy oranı değişse bile) neredeyse aynı vektörü verir."""
    xy = faces[:, :, :2].astype(np.float64) * wh[:, None, :]
    left = xy[:, [33, 133]].mean(axis=1)
    right = xy[:, [263, 362]].mean(axis=1)
    v = right - left
    ang = np.arctan2(v[:, 1], v[:, 0])
    c, s = np.cos(-ang), np.sin(-ang)
    xy = xy - xy.mean(axis=1, keepdims=True)
    rot = np.stack([np.stack([c, -s], -1), np.stack([s, c], -1)], -2)
    xy = np.einsum("nij,nkj->nki", rot, xy)
    scale = np.linalg.norm(xy[:, 234] - xy[:, 454], axis=1)
    return (xy / scale[:, None, None]).reshape(len(xy), -1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=ROOT / "ml" / "out", type=Path)
    ap.add_argument("--dhash-max", type=int, default=4, help="yakın kopya: dHash Hamming uzaklığı ≤ bu değer")
    # Eşikler görsel kontrolle seçildi: ≤0.0045 neredeyse hep aynı fotoğraf / aynı çekim;
    # 0.0045–0.0065 aralığı aynı fotoğraf ile aynı kişinin farklı fotoğraflarının karışımı.
    ap.add_argument("--shape-max", type=float, default=0.0045, help="kopya: hizalanmış nokta RMS uzaklığı ≤")
    ap.add_argument("--shape-loose", type=float, default=0.0065, help="dHash adayını doğrulamak için RMS ≤")
    args = ap.parse_args()
    rows = load_rows(args.out)
    by_path = {r["path"]: r for r in rows}
    rep: dict = {"n_images": len(rows)}

    # ------------------------------------------------ dosya ve tespit durumu
    rep["status"] = dict(Counter(r["status"] for r in rows))
    rep["status_by_label"] = {
        lab: dict(Counter(r["status"] for r in rows if r["label"] == lab)) for lab in LABELS
    }
    rep["multi_face"] = [r["path"] for r in rows if r.get("n_faces") and int(r["n_faces"]) > 1]
    rep["no_face"] = [r["path"] for r in rows if r["status"] == "no-face"]
    rep["unreadable"] = [r["path"] for r in rows if r["status"] == "unreadable"]
    det = [r for r in rows if r["status"] in ("ok", "rejected")]
    rep["gate_failures"] = dict(Counter(g for r in det for g in r["failed_gates"].split("|") if g))
    rep["gate_failures_by_label"] = {
        lab: dict(Counter(g for r in det if r["label"] == lab for g in r["failed_gates"].split("|") if g)) for lab in LABELS
    }
    rep["passes_all_gates"] = sum(r["status"] == "ok" for r in rows)
    rep["passes_all_gates_by_label"] = {lab: sum(r["status"] == "ok" and r["label"] == lab for r in rows) for lab in LABELS}
    sizes = np.array([[int(r["width"]), int(r["height"])] for r in rows if r.get("width")])
    rep["image_size"] = {
        "min_short_side": int(sizes.min(axis=1).min()),
        "median_wh": [int(np.median(sizes[:, 0])), int(np.median(sizes[:, 1]))],
        "max_long_side": int(sizes.max(axis=1).max()),
        "short_side_lt_200": int((sizes.min(axis=1) < 200).sum()),
    }
    rep["modes"] = dict(Counter(r.get("mode") for r in rows))
    cheek = np.array([float(r["cheek_px"]) for r in det])
    rep["cheek_px"] = {"median": float(np.median(cheek)), "lt_110": int((cheek < 110).sum())}

    # ------------------------------------------------ tekrarlar
    md5 = defaultdict(list)
    for r in rows:
        md5[r["md5"]].append(r["path"])
    exact = [sorted(v) for v in md5.values() if len(v) > 1]

    uf = UnionFind()
    for g in exact:
        for p in g[1:]:
            uf.union(g[0], p)
    # Hizalanmış yüz noktaları arasındaki RMS uzaklık (elmacık genişliği birimi)
    lm = np.load(args.out / "landmarks.npz")
    keys = [str(k) for k in lm["keys"]]
    pos = {k: i for i, k in enumerate(keys)}
    wh = np.array([[int(by_path[k]["width"]), int(by_path[k]["height"])] for k in keys], dtype=np.float64)
    shp = aligned_shapes(lm["faces"], wh)
    sq = (shp**2).sum(1)
    rms = np.sqrt(np.maximum(sq[:, None] + sq[None, :] - 2 * shp @ shp.T, 0) / (shp.shape[1] / 2))

    # dHash yalnızca aday üretir: 8×8 özet, benzer kadrajlı farklı kişileri de eşleştirdiği için
    # (görsel kontrolde doğrulandı) tek başına kopya sayılmaz; nokta uzaklığı da küçük olmalıdır.
    hashed = [(r["path"], r["dhash"]) for r in rows if r.get("dhash")]
    hv = np.array([int(h, 16) for _, h in hashed], dtype=np.uint64)
    near_pix = near_pix_confirmed = 0
    for i0 in range(0, len(hv), 500):
        dist = np.bitwise_count(hv[i0 : i0 + 500, None] ^ hv[None, :])
        for a, b in zip(*np.where(dist <= args.dhash_max)):
            i, j = i0 + a, int(b)
            if j <= i:
                continue
            near_pix += 1
            pi, pj = hashed[i][0], hashed[j][0]
            if pi in pos and pj in pos and rms[pos[pi], pos[pj]] <= args.shape_loose:
                uf.union(pi, pj)
                near_pix_confirmed += 1

    ii, jj = np.where(np.triu(rms <= args.shape_max, 1))
    for i, j in zip(ii, jj):
        uf.union(keys[i], keys[j])
    near_shape = len(ii)
    same_person_band = int(np.triu((rms > args.shape_max) & (rms <= args.shape_loose), 1).sum())

    groups = [sorted(g) for g in uf.groups()]
    dup_extra = sum(len(g) - 1 for g in groups)  # tekilleştirmede atılacak görüntü sayısı
    conflicting = [g for g in groups if len({by_path[p]["label"] for p in g}) > 1]
    leak = [g for g in groups if len({by_path[p]["split"] for p in g}) > 1]
    rep["duplicates"] = {
        "exact_md5_groups": len(exact),
        "exact_md5_extra_files": sum(len(g) - 1 for g in exact),
        "dhash_candidate_pairs": near_pix,
        "dhash_pairs_confirmed_by_landmarks": near_pix_confirmed,
        "landmark_pairs_le_shape_max": near_shape,
        "pairs_in_ambiguous_band": same_person_band,
        "thresholds": {"dhash_max": args.dhash_max, "shape_max": args.shape_max, "shape_loose": args.shape_loose},
        "groups_total": len(groups),
        "images_in_groups": sum(len(g) for g in groups),
        "removable_if_dedup": dup_extra,
        "groups_conflicting_labels": len(conflicting),
        "groups_train_test_leak": len(leak),
        "test_images_with_train_copy": sum(
            sum(by_path[p]["split"] == "test" for p in g) for g in leak
        ),
        "within_class_by_label": dict(
            Counter(by_path[g[0]]["label"] for g in groups if len({by_path[p]["label"] for p in g}) == 1)
        ),
        "examples_conflicting": conflicting[:15],
        "examples_leak": leak[:15],
    }
    (args.out / "duplicate_groups.json").write_text(json.dumps(groups, indent=1))

    # ------------------------------------------------ etiket tutarlılığı (eğitim YOK)
    ok = [r for r in det]
    feats = list(FEATURE_KEYS) + list(EXTRA)
    X = np.array([[float(r[k]) for k in feats] for r in ok])
    y = np.array([r["label"] for r in ok])
    stats = {}
    for j, k in enumerate(feats):
        groups_k = [X[y == lab, j] for lab in LABELS]
        grand = X[:, j].mean()
        ss_b = sum(len(g) * (g.mean() - grand) ** 2 for g in groups_k)
        ss_t = ((X[:, j] - grand) ** 2).sum()
        stats[k] = {
            "eta2": float(ss_b / ss_t),  # sınıf etiketinin açıkladığı varyans oranı (0–1)
            "mean_by_label": {lab: round(float(g.mean()), 4) for lab, g in zip(LABELS, groups_k)},
            "std_by_label": {lab: round(float(g.std()), 4) for lab, g in zip(LABELS, groups_k)},
        }
    rep["feature_separability"] = stats

    def confusion(subset, col):
        m = {lab: Counter() for lab in LABELS}
        for r in subset:
            m[r["label"]][r[col]] += 1
        acc = sum(m[lab][lab] for lab in LABELS) / max(1, len(subset))
        return {"n": len(subset), "agreement": round(acc, 4), "matrix": {k: dict(v) for k, v in m.items()}}

    rep["geometric_vs_label"] = {
        "all_detected_6class": confusion(ok, "geo_pred"),
        "all_detected_5class": confusion(ok, "geo_pred5"),
        "gates_ok_5class": confusion([r for r in ok if r["status"] == "ok"], "geo_pred5"),
        "note": "Mevcut algoritma 6 sınıflıdır (elmas dahil); veri setinde elmas yoktur. 5class: elmas hariç en "
        "olası şekil. Rastgele tahmin uyumu ≈ 0.20.",
    }
    # oran dağılımı canlı sistemin "makul aralık" sınırlarına göre
    rep["pose_abs_deg_median"] = {a: float(np.median(np.abs([float(r[a]) for r in ok]))) for a in ("yaw", "pitch", "roll")}

    (args.out / "audit.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False))
    short = {k: v for k, v in rep.items() if k not in ("feature_separability", "no_face", "multi_face", "unreadable")}
    short["duplicates"] = {k: v for k, v in rep["duplicates"].items() if not k.startswith("examples")}
    short["n_no_face"] = len(rep["no_face"])
    short["n_multi_face"] = len(rep["multi_face"])
    short["eta2"] = {k: round(v["eta2"], 3) for k, v in stats.items()}
    print(json.dumps(short, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Veri setindeki her görüntüden MediaPipe yüz noktalarını ve mevcut algoritmanın özelliklerini çıkarır (Aşama 12).

Kullanım (sanal-gozluk/ klasöründen):
    ml/.venv/bin/python -I ml/extract_features.py --data "<veri>/FaceShape Dataset" --out ml/out [--per-class 40]

Çıktılar (ml/out/, Git'e eklenmez):
    features.csv   görüntü başına: yol, bölüm, etiket, tespit durumu, poz, kapılar, 5 oran, ek özellikler,
                   mevcut algoritmanın tahmini, dosya özeti (md5) ve algısal özet (dHash)
    landmarks.npz  tespit edilen yüzlerin 478×3 normalize noktaları + 4×4 dönüşüm matrisleri

Model: canlı sistemle aynı dosya (public/models/face_landmarker.task), IMAGE modu, CPU.
Veri seti görüntüleri yalnızca okunur; hiçbir görüntü kopyalanmaz veya değiştirilmez.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from face_features import (  # noqa: E402
    FEATURE_KEYS,
    classify_face_shape,
    euler_from_matrix,
    evaluate_gates,
    forehead_coverage,
    measure_face,
)

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "public" / "models" / "face_landmarker.task"
CLASSES = ("Heart", "Oblong", "Oval", "Round", "Square")
SPLITS = {"training_set": "train", "testing_set": "test"}


def dhash(img: Image.Image, size: int = 8) -> str:
    """Fark özeti (64 bit): gri, (size+1)×size; komşu piksel karşılaştırması. Yeniden boyutlandırma/
    sıkıştırma farklarına dayanıklıdır; yakın kopyaları bulmak için Hamming uzaklığı kullanılır."""
    g = np.asarray(img.convert("L").resize((size + 1, size), Image.Resampling.LANCZOS), dtype=np.int16)
    bits = (g[:, 1:] > g[:, :-1]).flatten()
    return f"{int(''.join('1' if b else '0' for b in bits), 2):016x}"


def extra_features(face: np.ndarray, w: int, h: int) -> dict:
    """Mevcut 5 orana ek, RF/SVM için aday geometrik özellikler (hepsi elmacık genişliğine ya da yüz
    uzunluğuna göre normalize; ölçekten bağımsız)."""
    P = face * np.array([w, h, w])
    d = lambda a, b: float(np.linalg.norm(P[a] - P[b]))  # noqa: E731
    mid = lambda a, b: (P[a] + P[b]) / 2  # noqa: E731
    cheek = d(234, 454)
    length = d(10, 152)
    jaw_mid = mid(172, 397)
    return {
        "temple": d(21, 251) / cheek,  # şakak genişliği
        "eye_outer": d(33, 263) / cheek,  # dış göz köşeleri
        "mid_jaw": d(136, 365) / cheek,  # çene köşesi ile çene ucu arası genişlik
        "chin_height": float(np.linalg.norm(P[152] - jaw_mid)) / length,  # çene köşeleri hattından çene ucuna
        "forehead_height": float(np.linalg.norm(P[10] - mid(105, 334))) / length,  # tepe → kaş hattı
        "lower_face": d(2, 152) / length,  # burun altı → çene ucu
        "length_3d_vs_2d": length / max(1e-6, float(np.linalg.norm(P[10, :2] - P[152, :2]))),
    }


def iter_images(data: Path, per_class: int | None):
    for split_dir, split in SPLITS.items():
        for cls in CLASSES:
            files = sorted(p for p in (data / split_dir / cls).iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
            if per_class:
                files = files[:per_class]
            for p in files:
                yield p, split, cls.lower()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--out", default=ROOT / "ml" / "out", type=Path)
    ap.add_argument("--per-class", type=int, default=None, help="bölüm/sınıf başına en fazla bu kadar görüntü (pilot)")
    args = ap.parse_args()

    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import FaceLandmarker, FaceLandmarkerOptions, RunningMode

    opts = FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL)),
        running_mode=RunningMode.IMAGE,
        num_faces=2,  # birden fazla yüz içeren görüntüleri işaretlemek için
        min_face_detection_confidence=0.5,
        min_face_presence_confidence=0.5,
        output_facial_transformation_matrixes=True,
    )
    args.out.mkdir(parents=True, exist_ok=True)
    rows, lm_keys, lm_faces, lm_mats = [], [], [], []
    t0 = time.perf_counter()
    det_ms = []
    with FaceLandmarker.create_from_options(opts) as landmarker:
        for n, (path, split, label) in enumerate(iter_images(args.data, args.per_class), 1):
            rel = str(path.relative_to(args.data))
            raw = path.read_bytes()
            row = {"path": rel, "split": split, "label": label, "md5": hashlib.md5(raw).hexdigest(), "bytes": len(raw)}
            try:
                img = ImageOps.exif_transpose(Image.open(path))
                img.load()
            except Exception as exc:  # bozuk dosya
                row.update(status="unreadable", error=type(exc).__name__)
                rows.append(row)
                continue
            row.update(width=img.width, height=img.height, mode=img.mode, dhash=dhash(img))
            rgb = np.ascontiguousarray(np.asarray(img.convert("RGB")))
            t = time.perf_counter()
            res = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
            det_ms.append((time.perf_counter() - t) * 1000)
            faces = res.face_landmarks or []
            row["n_faces"] = len(faces)
            if not faces:
                row["status"] = "no-face"
                rows.append(row)
                continue
            face = np.array([[p.x, p.y, p.z] for p in faces[0]], dtype=np.float64)
            mat = np.array(res.facial_transformation_matrixes[0], dtype=np.float64).reshape(4, 4)
            angles = euler_from_matrix(mat)
            m = measure_face(face, img.width, img.height)
            fh = forehead_coverage(rgb, face)
            gates = evaluate_gates(face, m, angles, fh)
            cls = classify_face_shape(m["ratios"])
            failed = [k for k, ok in gates.items() if not ok]
            row.update(
                status="ok" if not failed else "rejected",
                failed_gates="|".join(failed),
                yaw=angles["yaw"],
                pitch=angles["pitch"],
                roll=angles["roll"],
                cheek_px=m["px"]["cheekbone"],
                mouth=m["mouthOpen"],
                angle_asym=m["angleAsymmetry"],
                forehead_skin=fh,
                **{k: m["ratios"][k] for k in FEATURE_KEYS},
                **extra_features(face, img.width, img.height),
                geo_pred=cls["shape"],
                geo_prob=cls["probability"],
                geo_margin=cls["margin"],
                geo_pred5=next(r["shape"] for r in cls["ranking"] if r["shape"] != "diamond"),
            )
            rows.append(row)
            lm_keys.append(rel)
            lm_faces.append(face.astype(np.float32))
            lm_mats.append(mat.astype(np.float32))
            if n % 250 == 0:
                print(f"{n} görüntü, {time.perf_counter() - t0:.0f} s", flush=True)

    fields = []
    for r in rows:
        fields += [k for k in r if k not in fields]
    with open(args.out / "features.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    np.savez_compressed(args.out / "landmarks.npz", keys=np.array(lm_keys), faces=np.stack(lm_faces), matrices=np.stack(lm_mats))
    total = time.perf_counter() - t0
    print(
        f"Bitti: {len(rows)} görüntü, {total:.1f} s toplam, tespit medyan {np.median(det_ms):.1f} ms "
        f"(p95 {np.percentile(det_ms, 95):.1f} ms)"
    )


if __name__ == "__main__":
    main()

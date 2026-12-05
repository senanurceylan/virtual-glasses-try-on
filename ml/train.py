"""Aşama 13: Random Forest ve SVM eğitimi, mevcut geometrik algoritmayla bilimsel karşılaştırma.

Girdi: extract_features.py ve audit.py çıktıları (ml/out/features.csv, landmarks.npz, duplicate_groups.json).
Çıktı:
    ml/results/metrics.json      tüm sayılar (Git'e eklenebilecek boyutta; görüntü/nokta içermez)
    ml/results/figures/*.png     grafikler
    ml/out/models/*.joblib       eğitilmiş modeller (Git dışında)

Kullanım (sanal-gozluk/ klasöründen):  ml/.venv/bin/python -I ml/train.py

Sızıntı önlemleri
- Bozuk, kopya ve çelişkili etiketli görüntüler eğitimden önce atılır.
- Gruplar: kopya grupları + hizalanmış yüz noktası uzaklığı ≤ 0.0065 olan çiftler (aynı çekim / büyük
  olasılıkla aynı kişi). Bir grup hiçbir zaman iki tarafa bölünmez. Bu, KİŞİ kimliği değildir: aynı
  kişinin farklı fotoğrafları farklı gruplara düşebilir (yüz tanıma kullanılmadı).
- Nihai test kümesi (%20) en başta, gruplu ve tabakalı olarak ayrılır; model ve özellik seti seçiminde
  kullanılmaz.
- Ölçekleme ve hiperparametre araması yalnızca eğitim verisinde, Pipeline + iç içe (nested) gruplu CV ile.
"""

from __future__ import annotations

import csv
import json
import platform
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit import aligned_shapes  # noqa: E402
from face_features import FEATURE_KEYS, width_profile  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "ml" / "out"
RES = ROOT / "ml" / "results"
SEED = 13
LABELS = ["heart", "oblong", "oval", "round", "square"]
GEO_LABELS = LABELS + ["diamond"]  # geometrik algoritma 6 sınıflı
EXTRA = ["temple", "eye_outer", "mid_jaw", "chin_height", "forehead_height", "lower_face"]
PROFILE = [f"w{int(round((0.05 + 0.1 * i) * 100)):02d}" for i in range(10)]
FEATURE_SETS = {
    "A_mevcut5": list(FEATURE_KEYS),
    "B_5+6oran": list(FEATURE_KEYS) + EXTRA,
    "C_B+profil": list(FEATURE_KEYS) + EXTRA + PROFILE,
}
GROUP_RMS = 0.0065
N_BOOT = 2000


# ---------------------------------------------------------------- veri


class UnionFind:
    def __init__(self, items):
        self.p = {x: x for x in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def load_clean() -> tuple[list[dict], dict]:
    rows = {r["path"]: r for r in csv.DictReader(open(OUT / "features.csv"))}
    groups = json.load(open(OUT / "duplicate_groups.json"))
    info = {"n_raw": len(rows)}
    drop_unreadable = {p for p, r in rows.items() if r["status"] == "unreadable"}
    drop_conflict, drop_dup = set(), set()
    for g in groups:
        if len({rows[p]["label"] for p in g}) > 1:
            drop_conflict |= set(g)  # hangi etiketin doğru olduğu bilinmediğinden hepsi atılır
        else:
            drop_dup |= set(sorted(g)[1:])  # gruptan bir temsilci kalır
    drop = drop_unreadable | drop_conflict | drop_dup
    info.update(
        dropped_unreadable=len(drop_unreadable),
        dropped_conflicting_label=len(drop_conflict),
        dropped_duplicates=len(drop_dup - drop_conflict),
    )
    keep = [r for p, r in rows.items() if p not in drop]
    info["n_clean"] = len(keep)
    return keep, info


def build_features(keep: list[dict]) -> tuple[np.ndarray, list[str]]:
    lm = np.load(OUT / "landmarks.npz")
    idx = {str(k): i for i, k in enumerate(lm["keys"])}
    faces = lm["faces"].astype(np.float64)
    for r in keep:
        f = faces[idx[r["path"]]]
        r.update(width_profile(f, int(r["width"]), int(r["height"])))
    cols = FEATURE_SETS["C_B+profil"]
    X = np.array([[float(r[c]) for c in cols] for r in keep])
    if not np.isfinite(X).all():
        raise SystemExit("Özelliklerde NaN/sonsuz değer var")
    return X, cols


def build_groups(keep: list[dict]) -> tuple[np.ndarray, dict]:
    lm = np.load(OUT / "landmarks.npz")
    idx = {str(k): i for i, k in enumerate(lm["keys"])}
    sel = np.array([idx[r["path"]] for r in keep])
    wh = np.array([[int(r["width"]), int(r["height"])] for r in keep], dtype=np.float64)
    shp = aligned_shapes(lm["faces"][sel], wh)
    sq = (shp**2).sum(1)
    rms = np.sqrt(np.maximum(sq[:, None] + sq[None, :] - 2 * shp @ shp.T, 0) / (shp.shape[1] / 2))
    uf = UnionFind(range(len(keep)))
    ii, jj = np.where(np.triu(rms <= GROUP_RMS, 1))
    for i, j in zip(ii, jj):
        uf.union(int(i), int(j))
    roots = [uf.find(i) for i in range(len(keep))]
    remap = {r: k for k, r in enumerate(dict.fromkeys(roots))}
    g = np.array([remap[r] for r in roots])
    sizes = Counter(Counter(g).values())
    mixed = sum(1 for gid in set(g) if len({keep[i]["label"] for i in np.where(g == gid)[0]}) > 1)
    return g, {
        "rule": f"hizalanmış nokta RMS ≤ {GROUP_RMS} (birleşim-bulma)",
        "n_groups": int(len(set(g))),
        "pairs_linked": int(len(ii)),
        "group_size_hist": {int(k): int(v) for k, v in sorted(sizes.items())},
        "groups_with_mixed_labels": mixed,
    }


# ---------------------------------------------------------------- ölçütler


def metrics(y, p) -> dict:
    pr, rc, f1, sup = precision_recall_fscore_support(y, p, labels=LABELS, zero_division=0)
    return {
        "accuracy": float(accuracy_score(y, p)),
        "macro_precision": float(pr.mean()),
        "macro_recall": float(rc.mean()),
        "macro_f1": float(f1.mean()),
        "f1_by_class": {c: float(v) for c, v in zip(LABELS, f1)},
        "recall_by_class": {c: float(v) for c, v in zip(LABELS, rc)},
        "n": int(len(y)),
    }


def group_bootstrap_ci(y, p, groups, rng, n_boot=N_BOOT) -> dict:
    """Grup düzeyinde yeniden örnekleme (aynı gruptaki örnekler birlikte çekilir); %95 yüzdelik aralık."""
    uniq = np.unique(groups)
    members = {g: np.where(groups == g)[0] for g in uniq}
    acc, mf1 = [], []
    for _ in range(n_boot):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        ix = np.concatenate([members[g] for g in pick])
        acc.append(accuracy_score(y[ix], p[ix]))
        mf1.append(f1_score(y[ix], p[ix], labels=LABELS, average="macro", zero_division=0))
    q = lambda a: [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]  # noqa: E731
    return {"accuracy_ci95": q(acc), "macro_f1_ci95": q(mf1)}


def t_ci(values) -> list[float]:
    """5 katın ortalaması için t dağılımına dayalı %95 güven aralığı (katlar tam bağımsız değildir;
    aralık yaklaşık ve iyimserdir)."""
    from scipy import stats

    v = np.asarray(values, dtype=float)
    h = stats.t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v))
    return [float(v.mean() - h), float(v.mean() + h)]


def mcnemar(y, a, b) -> dict:
    """Aynı örneklerde iki yöntemin doğru/yanlış farkı için kesin McNemar testi."""
    from scipy.stats import binomtest

    ca, cb = a == y, b == y
    n01, n10 = int((ca & ~cb).sum()), int((~ca & cb).sum())
    p = binomtest(n01, n01 + n10, 0.5).pvalue if n01 + n10 else 1.0
    return {"only_first_correct": n01, "only_second_correct": n10, "p_value": float(p)}


# ---------------------------------------------------------------- modeller


def rf_search(n_features: int, cv):
    pipe = Pipeline([("clf", RandomForestClassifier(n_estimators=300, random_state=SEED, n_jobs=1))])
    grid = {
        "clf__max_depth": [None, 10],
        "clf__min_samples_leaf": [1, 5, 15],
        "clf__max_features": ["sqrt", 0.5],
    }
    return GridSearchCV(pipe, grid, scoring="f1_macro", cv=cv, n_jobs=-1, refit=True)


def svm_search(n_features: int, cv):
    pipe = Pipeline([("scale", StandardScaler()), ("clf", SVC(kernel="rbf", random_state=SEED))])
    # StandardScaler sonrası gamma="scale" = 1/n_özellik; çevresindeki çarpanlar aranır.
    grid = {
        "clf__C": [0.3, 1, 3, 10, 30],
        "clf__gamma": [m / n_features for m in (0.25, 0.5, 1, 2, 4)],
    }
    return GridSearchCV(pipe, grid, scoring="f1_macro", cv=cv, n_jobs=-1, refit=True)


METHODS = {"RandomForest": rf_search, "SVM_RBF": svm_search}


def predict_timing(model, X, repeats=5) -> dict:
    """Toplu tahmin (1000 örnek başına ms) ve tek örnek gecikmesi (ms, medyan)."""
    Xb = np.resize(X, (1000, X.shape[1]))
    batch = []
    for _ in range(repeats):
        t = time.perf_counter()
        model.predict(Xb)
        batch.append((time.perf_counter() - t) * 1000)
    single = []
    for i in range(50):
        t = time.perf_counter()
        model.predict(X[i % len(X)][None, :])
        single.append((time.perf_counter() - t) * 1000)
    return {"batch_1000_ms": float(np.median(batch)), "single_ms": float(np.median(single))}


# ---------------------------------------------------------------- ana akış


def main() -> None:
    t_all = time.perf_counter()
    rng = np.random.default_rng(SEED)
    keep, data_info = load_clean()
    X_all, cols = build_features(keep)
    y = np.array([r["label"] for r in keep])
    geo = np.array([r["geo_pred"] for r in keep])
    gate_ok = np.array([r["status"] == "ok" for r in keep])
    groups, group_info = build_groups(keep)
    col_ix = {c: i for i, c in enumerate(cols)}

    # Nihai test kümesi: gruplu + tabakalı 5 katın ilki (%20). Model seçiminde kullanılmaz.
    outer_split = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    dev_ix, test_ix = next(outer_split.split(X_all, y, groups))
    assert not set(groups[dev_ix]) & set(groups[test_ix])
    split_info = {
        "dev": int(len(dev_ix)),
        "test": int(len(test_ix)),
        "dev_by_label": dict(Counter(y[dev_ix])),
        "test_by_label": dict(Counter(y[test_ix])),
        "test_gate_ok": int(gate_ok[test_ix].sum()),
        "shared_groups": 0,
    }

    yd, gd = y[dev_ix], groups[dev_ix]
    cv_outer = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED + 1).split(dev_ix, yd, gd))
    results = {"cv": {}, "test": {}, "timing": {}, "best_params": {}, "importance": {}}

    # --- geometrik algoritma (eğitimsiz) ve çoğunluk sınıfı: aynı CV katları ve aynı test kümesi
    for name, pred_fn in {
        "Geometrik": lambda tr, te: geo[dev_ix][te],
        "Cogunluk": lambda tr, te: np.full(len(te), Counter(yd[tr]).most_common(1)[0][0]),
    }.items():
        folds = [metrics(yd[te], pred_fn(tr, te)) for tr, te in cv_outer]
        folds_gate = [
            metrics(yd[te][gate_ok[dev_ix][te]], pred_fn(tr, te)[gate_ok[dev_ix][te]]) for tr, te in cv_outer
        ]
        results["cv"][name] = summarize_cv(folds, folds_gate)

    # --- RF ve SVM: iç içe gruplu CV (dış 5 kat: değerlendirme, iç 3 kat: hiperparametre)
    for fs, fcols in FEATURE_SETS.items():
        Xd = X_all[dev_ix][:, [col_ix[c] for c in fcols]]
        for mname, factory in METHODS.items():
            key = f"{mname}|{fs}"
            folds, folds_gate, perm, fit_s = [], [], [], 0.0
            for k, (tr, te) in enumerate(cv_outer):
                inner = list(StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=SEED + 10 + k).split(tr, yd[tr], gd[tr]))
                search = factory(len(fcols), inner)
                t = time.perf_counter()
                search.fit(Xd[tr], yd[tr])
                fit_s += time.perf_counter() - t
                p = search.predict(Xd[te])
                folds.append(metrics(yd[te], p))
                gm = gate_ok[dev_ix][te]
                folds_gate.append(metrics(yd[te][gm], p[gm]))
                pi = permutation_importance(
                    search.best_estimator_, Xd[te], yd[te], scoring="f1_macro", n_repeats=10, random_state=SEED, n_jobs=-1
                )
                perm.append(pi.importances_mean)
            results["cv"][key] = summarize_cv(folds, folds_gate)
            results["cv"][key]["nested_cv_fit_seconds"] = fit_s
            results["importance"][key] = {
                "permutation_macro_f1_drop_cv": {c: float(v) for c, v in zip(fcols, np.mean(perm, axis=0))}
            }
            print(f"{key:28s} CV makro F1 {results['cv'][key]['macro_f1_mean']:.3f}", flush=True)

    # --- model seçimi: YALNIZCA geliştirme kümesindeki iç içe CV makro F1'e göre
    cand = [k for k in results["cv"] if "|" in k]
    best_key = max(cand, key=lambda k: results["cv"][k]["macro_f1_mean"])
    best_per_method = {m: max((k for k in cand if k.startswith(m)), key=lambda k: results["cv"][k]["macro_f1_mean"]) for m in METHODS}
    results["selection"] = {
        "criterion": "geliştirme kümesinde iç içe 5 katlı gruplu CV ortalama makro F1 (test kümesi kullanılmadı)",
        "best_overall": best_key,
        "best_per_method": best_per_method,
    }

    # --- nihai modeller: tüm geliştirme kümesinde 5 katlı gruplu CV ile arama + yeniden eğitim; test bir kez
    (OUT / "models").mkdir(parents=True, exist_ok=True)
    preds_test = {"Geometrik": geo[test_ix], "Cogunluk": np.full(len(test_ix), Counter(yd).most_common(1)[0][0])}
    final_cv = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED + 2).split(dev_ix, yd, gd))
    for key in cand:
        mname, fs = key.split("|")
        fcols = FEATURE_SETS[fs]
        Xd = X_all[dev_ix][:, [col_ix[c] for c in fcols]]
        Xt = X_all[test_ix][:, [col_ix[c] for c in fcols]]
        search = METHODS[mname](len(fcols), final_cv)
        t = time.perf_counter()
        search.fit(Xd, yd)
        search_s = time.perf_counter() - t
        refit = clone(search.best_estimator_)
        t = time.perf_counter()
        refit.fit(Xd, yd)
        refit_s = time.perf_counter() - t
        preds_test[key] = search.predict(Xt)
        results["best_params"][key] = {k.replace("clf__", ""): v for k, v in search.best_params_.items()}
        results["timing"][key] = {"search_seconds": search_s, "single_fit_seconds": refit_s, **predict_timing(search, Xt)}
        if mname == "RandomForest":
            imp = search.best_estimator_.named_steps["clf"].feature_importances_
            results["importance"][key]["rf_impurity_final"] = {c: float(v) for c, v in zip(fcols, imp)}
        import joblib

        joblib.dump(search.best_estimator_, OUT / "models" / f"{mname}_{fs}.joblib")

    # geometrik algoritmanın tahmin süresi (Python karşılığı, tek örnek) bilgi amaçlı
    sys.path.insert(0, str(ROOT / "ml"))
    from face_features import classify_face_shape

    rat = [{k: float(X_all[i, col_ix[k]]) for k in FEATURE_KEYS} for i in test_ix[:1000]]
    t = time.perf_counter()
    for r in rat:
        classify_face_shape(r)
    results["timing"]["Geometrik"] = {
        "search_seconds": 0.0,
        "single_fit_seconds": 0.0,
        "batch_1000_ms": (time.perf_counter() - t) * 1000 * 1000 / len(rat),
        "single_ms": (time.perf_counter() - t) * 1000 / len(rat),
    }

    yt, gt, okt = y[test_ix], groups[test_ix], gate_ok[test_ix]
    for name, p in preds_test.items():
        res = {"all": metrics(yt, p), "gate_ok": metrics(yt[okt], p[okt])}
        res["all"].update(group_bootstrap_ci(yt, p, gt, rng))
        res["gate_ok"].update(group_bootstrap_ci(yt[okt], p[okt], gt[okt], rng))
        res["gate_ok"]["coverage"] = float(okt.mean())
        labels = GEO_LABELS if name == "Geometrik" else LABELS
        res["confusion_all"] = confusion_matrix(yt, p, labels=labels)[: len(LABELS)].tolist()
        res["confusion_gate_ok"] = confusion_matrix(yt[okt], p[okt], labels=labels)[: len(LABELS)].tolist()
        res["confusion_columns"] = labels
        if name == "Geometrik":
            res["diamond_predictions_all"] = int((p == "diamond").sum())
            res["diamond_predictions_gate_ok"] = int((p[okt] == "diamond").sum())
        results["test"][name] = res

    results["significance_test"] = {
        f"{best_key} vs Geometrik": mcnemar(yt, preds_test[best_key], preds_test["Geometrik"]),
        f"{best_per_method['RandomForest']} vs {best_per_method['SVM_RBF']}": mcnemar(
            yt, preds_test[best_per_method["RandomForest"]], preds_test[best_per_method["SVM_RBF"]]
        ),
    }

    import mediapipe
    import sklearn

    results["meta"] = {
        "seed": SEED,
        "data": data_info,
        "groups": group_info,
        "split": split_info,
        "feature_sets": FEATURE_SETS,
        "geometric_policy": (
            "Geometrik algoritma değiştirilmeden 6 sınıflı (elmas dahil) çalıştırıldı. Veri setinde elmas "
            "olmadığından elmas tahmini her zaman YANLIŞ sayılır; başka sınıfa çevrilmez, örnek çıkarılmaz. "
            "Makro ölçütler veri setinin 5 sınıfı üzerinden hesaplanır."
        ),
        "geometric_single_frame_note": (
            "Canlı sistem 30+ karenin medyanını ve kalite kapılarını kullanır; burada tek fotoğraf vardır."
        ),
        "total_seconds": time.perf_counter() - t_all,
        "machine": f"{platform.machine()} {platform.platform()}",
        "versions": {"python": platform.python_version(), "sklearn": sklearn.__version__, "numpy": np.__version__, "mediapipe": mediapipe.__version__},
    }
    RES.mkdir(parents=True, exist_ok=True)
    (RES / "metrics.json").write_text(json.dumps(results, indent=1, ensure_ascii=False, default=_json))
    print(f"Toplam süre {results['meta']['total_seconds']:.1f} s; en iyi (CV): {best_key}")


def summarize_cv(folds, folds_gate) -> dict:
    out = {"folds": folds, "folds_gate_ok": folds_gate}
    for m in ("accuracy", "macro_precision", "macro_recall", "macro_f1"):
        v = [f[m] for f in folds]
        out[f"{m}_mean"] = float(np.mean(v))
        out[f"{m}_std"] = float(np.std(v, ddof=1))
        out[f"{m}_ci95"] = t_ci(v)
        out[f"{m}_gate_ok_mean"] = float(np.mean([f[m] for f in folds_gate]))
    out["gate_ok_coverage"] = float(sum(f["n"] for f in folds_gate) / sum(f["n"] for f in folds))
    return out


def _json(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


if __name__ == "__main__":
    main()

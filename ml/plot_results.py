"""Aşama 13 grafikleri: ml/results/metrics.json → ml/results/figures/*.png

Kullanım (sanal-gozluk/ klasöründen):  ml/.venv/bin/python -I ml/plot_results.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "ml" / "results"
FIG = RES / "figures"

# Kategorik sıra (sabit): 1 mavi, 2 turuncu, 3 yeşil-mavi. Metin her zaman nötr mürekkep.
S1, S2, S3 = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SEQ = LinearSegmentedColormap.from_list("blue", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
TR = {"heart": "Kalp", "oblong": "Uzun", "oval": "Oval", "round": "Yuvarlak", "square": "Kare", "diamond": "Elmas"}
FS_TR = {"A_mevcut5": "A: mevcut 5", "B_5+6oran": "B: 5 + 6 oran", "C_B+profil": "C: B + profil"}

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "text.color": INK,
        "axes.labelcolor": INK2,
        "axes.edgecolor": AXIS,
        "axes.linewidth": 0.8,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.dpi": 150,
        "savefig.bbox": "tight",
        "savefig.facecolor": "white",
    }
)


def label(key: str) -> str:
    if "|" not in key:
        return {"Geometrik": "Geometrik (mevcut)", "Cogunluk": "Çoğunluk sınıfı"}[key]
    m, fs = key.split("|")
    return f"{'RF' if m == 'RandomForest' else 'SVM'} · {FS_TR[fs]}"


def grid_x(ax):
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def fig_comparison(r):
    keys = ["Cogunluk", "Geometrik"] + [k for k in r["test"] if "|" in k]
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    y = np.arange(len(keys))[::-1]
    for yi, k in zip(y, keys):
        t = r["test"][k]["all"]
        lo, hi = t["macro_f1_ci95"]
        ax.plot([lo, hi], [yi + 0.12] * 2, color=S1, linewidth=2, solid_capstyle="round")
        ax.plot(t["macro_f1"], yi + 0.12, "o", color=S1, markersize=8, markeredgecolor="white", markeredgewidth=2)
        cv = r["cv"][k]
        lo, hi = cv["macro_f1_ci95"]
        ax.plot([lo, hi], [yi - 0.12] * 2, color=S2, linewidth=2, solid_capstyle="round")
        ax.plot(cv["macro_f1_mean"], yi - 0.12, "s", color=S2, markersize=8, markeredgecolor="white", markeredgewidth=2)
        ax.text(1.0, yi, f"{t['macro_f1']:.3f}", va="center", ha="right", color=INK, fontsize=9)
    ax.set_yticks(y, [label(k) for k in keys])
    ax.set_xlim(0, 1.0)
    ax.set_xlabel("Makro F1 (veri seti etiketleriyle uyum)")
    ax.axvline(0.2, color=AXIS, linewidth=0.8, linestyle=(0, (3, 3)))
    ax.text(0.205, y[-1] - 0.55, "rastgele ≈ 0,20", color=INK2, fontsize=8)
    grid_x(ax)
    ax.plot([], [], "o-", color=S1, label="Nihai test (%95 grup bootstrap GA)")
    ax.plot([], [], "s-", color=S2, label="İç içe 5 katlı CV ortalaması (%95 t GA)")
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.16), ncol=2, frameon=False, fontsize=8)
    ax.set_ylim(y[-1] - 0.7, y[0] + 0.5)
    ax.set_title("Yöntem karşılaştırması: makro F1 (sağdaki sayı: nihai test)", loc="left", fontsize=11, color=INK)
    fig.savefig(FIG / "01_model_karsilastirma.png")
    plt.close(fig)


def fig_confusion(r, key, fname, subset="all"):
    res = r["test"][key]
    cm = np.array(res["confusion_all" if subset == "all" else "confusion_gate_ok"], dtype=float)
    cols = res["confusion_columns"]
    rows = cols[:5]
    norm = cm / np.maximum(cm.sum(1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(1.0 * len(cols) + 1.6, 4.3))
    ax.imshow(norm, cmap=SEQ, vmin=0, vmax=1, aspect="auto")
    for i in range(len(rows)):
        for j in range(len(cols)):
            v = norm[i, j]
            ax.text(j, i, f"{v:.0%}\n({int(cm[i, j])})", ha="center", va="center", fontsize=8, color="white" if v > 0.55 else INK)
    ax.set_xticks(range(len(cols)), [TR[c] for c in cols])
    ax.set_yticks(range(len(rows)), [TR[c] for c in rows])
    ax.set_xlabel("Tahmin")
    ax.set_ylabel("Veri seti etiketi")
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    n = int(cm.sum())
    ax.set_title(f"{label(key)} — nihai test (n={n}, satır %)", loc="left", fontsize=10, color=INK)
    fig.savefig(FIG / fname)
    plt.close(fig)


def fig_f1_by_class(r, keys):
    classes = ["heart", "oblong", "oval", "round", "square"]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    w = 0.26
    x = np.arange(len(classes))
    for k, (key, col) in enumerate(zip(keys, (S1, S2, S3))):
        v = [r["test"][key]["all"]["f1_by_class"][c] for c in classes]
        ax.bar(x + (k - 1) * (w + 0.01), v, width=w, color=col, label=label(key), edgecolor="white", linewidth=1)
    ax.set_xticks(x, [TR[c] for c in classes])
    ax.set_ylim(0, 1)
    ax.set_ylabel("F1 (nihai test)")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper left", bbox_to_anchor=(0, 1.12))
    fig.savefig(FIG / "03_sinif_bazli_f1.png")
    plt.close(fig)


def fig_importance(r, key, top=16):
    imp = r["importance"][key]["permutation_macro_f1_drop_cv"]
    items = sorted(imp.items(), key=lambda kv: kv[1], reverse=True)[:top][::-1]
    fig, ax = plt.subplots(figsize=(6.5, 0.28 * len(items) + 1.2))
    ax.barh([k for k, _ in items], [v for _, v in items], color=S1, height=0.6)
    for i, (_, v) in enumerate(items):
        ax.text(max(v, 0) + 0.002, i, f"{v:.3f}", va="center", fontsize=8, color=INK)
    ax.set_xlabel("Makro F1 düşüşü (özellik karıştırıldığında, CV dış katları ortalaması)")
    ax.axvline(0, color=AXIS, linewidth=0.8)
    grid_x(ax)
    ax.set_title(f"Permütasyon önem analizi — {label(key)}", loc="left", fontsize=10, color=INK)
    fig.savefig(FIG / "04_ozellik_onemi.png")
    plt.close(fig)


def fig_timing(r):
    keys = ["Geometrik"] + [k for k in r["timing"] if "|" in k]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    y = np.arange(len(keys))[::-1]
    tr = [r["timing"][k]["single_fit_seconds"] for k in keys]
    pr = [r["timing"][k]["batch_1000_ms"] for k in keys]
    a1.barh(y, tr, color=S1, height=0.6)
    a2.barh(y, pr, color=S1, height=0.6)
    for i, v in zip(y, tr):
        a1.text(v, i, f" {v:.2f} s", va="center", fontsize=8, color=INK)
    for i, v in zip(y, pr):
        a2.text(v, i, f" {v:.1f} ms", va="center", fontsize=8, color=INK)
    a1.set_yticks(y, [label(k) for k in keys])
    a1.set_xlabel("Tek eğitim (en iyi parametrelerle), s")
    a2.set_xlabel("1000 örnek tahmini, ms")
    for a in (a1, a2):
        grid_x(a)
        a.set_xlim(0, max(a.get_xlim()[1], 0.01) * 1.25)
    fig.suptitle("Eğitim ve tahmin süreleri (M2, CPU)", x=0.02, ha="left", fontsize=11, color=INK)
    fig.savefig(FIG / "05_sureler.png")
    plt.close(fig)


def fig_gate(r, keys):
    fig, ax = plt.subplots(figsize=(7, 2.8))
    y = np.arange(len(keys))[::-1]
    for yi, k in zip(y, keys):
        a = r["test"][k]["all"]["macro_f1"]
        g = r["test"][k]["gate_ok"]["macro_f1"]
        ax.plot([a, g], [yi, yi], color=AXIS, linewidth=2)
        ax.plot(a, yi, "o", color=S1, markersize=8, markeredgecolor="white", markeredgewidth=2)
        ax.plot(g, yi, "s", color=S2, markersize=8, markeredgecolor="white", markeredgewidth=2)
    cov = r["test"][keys[0]]["gate_ok"]["coverage"]
    ax.plot([], [], "o", color=S1, label="Tüm test")
    ax.plot([], [], "s", color=S2, label=f"Kalite kapılarından geçen ({cov:.0%} kapsama)")
    ax.set_yticks(y, [label(k) for k in keys])
    ax.set_xlim(0, 1)
    ax.set_xlabel("Makro F1 (nihai test)")
    grid_x(ax)
    ax.set_ylim(y[-1] - 0.5, y[0] + 0.5)
    ax.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0, -0.25), ncol=2)
    ax.set_title("Tüm test ve canlı kalite kapılarından geçen alt küme", loc="left", fontsize=10, color=INK)
    fig.savefig(FIG / "06_kalite_kapilari.png")
    plt.close(fig)


def main():
    r = json.loads((RES / "metrics.json").read_text())
    FIG.mkdir(parents=True, exist_ok=True)
    best_rf = r["selection"]["best_per_method"]["RandomForest"]
    best_svm = r["selection"]["best_per_method"]["SVM_RBF"]
    fig_comparison(r)
    fig_confusion(r, "Geometrik", "02a_karisiklik_geometrik.png")
    fig_confusion(r, best_rf, "02b_karisiklik_rf.png")
    fig_confusion(r, best_svm, "02c_karisiklik_svm.png")
    fig_f1_by_class(r, ["Geometrik", best_rf, best_svm])
    fig_importance(r, r["selection"]["best_overall"])
    fig_timing(r)
    fig_gate(r, ["Geometrik", best_rf, best_svm])
    print("Grafikler:", sorted(p.name for p in FIG.glob("*.png")))


if __name__ == "__main__":
    main()

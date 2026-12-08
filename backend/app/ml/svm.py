"""RBF çekirdekli SVM tahmini (saf Python; scikit-learn veya numpy gerektirmez).

Model, eğitim ortamında (ml/export_model.py) scikit-learn'ün `Pipeline(StandardScaler, SVC)` nesnesinden
JSON'a aktarılır. Pickle/joblib KULLANILMAZ: JSON yalnızca sayı içerir, yüklenirken kod çalıştırılmaz.

Tahmin, libsvm'in (scikit-learn SVC'nin altındaki kütüphane) bire-bir (one-vs-one) oylamasıyla aynıdır:
    z      = (x − ortalama) / ölçek                                  (StandardScaler)
    K(s,z) = exp(−γ · ‖s − z‖²)                                     (RBF çekirdeği)
    i < j sınıf çifti için karar değeri:
        f_ij = Σ_{s∈i} α_s^{(j−1)} K(s,z) + Σ_{s∈j} α_s^{(i)} K(s,z) + b_ij
    f_ij > 0 → i sınıfına oy, aksi halde j'ye. En çok oyu alan sınıf tahmindir (eşitlikte sıradaki ilk).

Karar değerleri OLASILIK DEĞİLDİR: model olasılık kalibrasyonu ile eğitilmedi. Bu yüzden API güven
yüzdesi döndürmez; yalnızca oy sayılarını ve ham karar değerlerini (açıklama amaçlı) verir.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


class ModelFormatError(ValueError):
    """Model dosyası beklenen yapıda değil."""


def _finite_list(value, name: str, length: int | None = None) -> list[float]:
    if not isinstance(value, list) or (length is not None and len(value) != length):
        raise ModelFormatError(f"{name}: {length} elemanlı sayı listesi bekleniyordu")
    out = []
    for v in value:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ModelFormatError(f"{name}: sonlu sayı olmayan değer")
        out.append(float(v))
    return out


@dataclass(frozen=True)
class SvmModel:
    version: str
    features: tuple[str, ...]
    classes: tuple[str, ...]
    mean: tuple[float, ...]
    scale: tuple[float, ...]
    gamma: float
    support_vectors: tuple[tuple[float, ...], ...]
    dual_coef: tuple[tuple[float, ...], ...]  # (n_sınıf − 1) × n_destek_vektörü
    intercept: tuple[float, ...]  # n_sınıf·(n_sınıf − 1)/2
    n_support: tuple[int, ...]

    @classmethod
    def from_dict(cls, d: dict) -> "SvmModel":
        try:
            if d.get("format") != "sanal-gozluk/svm-rbf-ovo@1":
                raise ModelFormatError("Bilinmeyen model biçimi")
            features = tuple(d["features"])
            classes = tuple(d["classes"])
            nf, nc = len(features), len(classes)
            if nf == 0 or nc < 2 or len(set(features)) != nf or len(set(classes)) != nc:
                raise ModelFormatError("Özellik veya sınıf listesi geçersiz")
            if not all(isinstance(x, str) and x for x in features + classes):
                raise ModelFormatError("Özellik ve sınıf adları metin olmalı")
            scaler, svm = d["scaler"], d["svm"]
            mean = _finite_list(scaler["mean"], "scaler.mean", nf)
            scale = _finite_list(scaler["scale"], "scaler.scale", nf)
            if any(s <= 0 for s in scale):
                raise ModelFormatError("scaler.scale pozitif olmalı")
            n_support = svm["n_support"]
            if not isinstance(n_support, list) or len(n_support) != nc or not all(isinstance(n, int) and n > 0 for n in n_support):
                raise ModelFormatError("svm.n_support geçersiz")
            n_sv = sum(n_support)
            sv = svm["support_vectors"]
            if not isinstance(sv, list) or len(sv) != n_sv:
                raise ModelFormatError("svm.support_vectors sayısı n_support toplamıyla uyuşmuyor")
            support_vectors = tuple(tuple(_finite_list(row, "svm.support_vectors", nf)) for row in sv)
            dual = svm["dual_coef"]
            if not isinstance(dual, list) or len(dual) != nc - 1:
                raise ModelFormatError("svm.dual_coef satır sayısı geçersiz")
            dual_coef = tuple(tuple(_finite_list(row, "svm.dual_coef", n_sv)) for row in dual)
            intercept = tuple(_finite_list(svm["intercept"], "svm.intercept", nc * (nc - 1) // 2))
            gamma = float(svm["gamma"])
            if not math.isfinite(gamma) or gamma <= 0:
                raise ModelFormatError("svm.gamma pozitif olmalı")
            version = str(d["version"])
        except (KeyError, TypeError) as exc:
            raise ModelFormatError(f"Eksik ya da hatalı alan: {exc}") from exc
        return cls(version, features, classes, tuple(mean), tuple(scale), gamma, support_vectors, dual_coef, intercept, tuple(n_support))

    def standardize(self, x: list[float]) -> list[float]:
        return [(v - m) / s for v, m, s in zip(x, self.mean, self.scale)]

    def decision(self, x: list[float]) -> tuple[list[int], list[float]]:
        """Oylar (sınıf sırasıyla) ve çift karar değerleri (libsvm sırası: (0,1), (0,2), …, (1,2), …)."""
        if len(x) != len(self.features):
            raise ValueError("Özellik sayısı modelle uyuşmuyor")
        z = self.standardize(x)
        g = self.gamma
        kernel = [math.exp(-g * sum((a - b) ** 2 for a, b in zip(sv, z))) for sv in self.support_vectors]
        starts = [0]
        for n in self.n_support:
            starts.append(starts[-1] + n)
        nc = len(self.classes)
        votes = [0] * nc
        values = []
        p = 0
        for i in range(nc):
            for j in range(i + 1, nc):
                si, ei, sj, ej = starts[i], starts[i + 1], starts[j], starts[j + 1]
                s = sum(self.dual_coef[j - 1][k] * kernel[k] for k in range(si, ei))
                s += sum(self.dual_coef[i][k] * kernel[k] for k in range(sj, ej))
                s += self.intercept[p]
                values.append(s)
                votes[i if s > 0 else j] += 1
                p += 1
        return votes, values

    def predict(self, x: list[float]) -> dict:
        votes, values = self.decision(x)
        best = max(range(len(votes)), key=lambda k: (votes[k], -k))  # eşitlikte ilk sınıf (libsvm ile aynı)
        return {"label": self.classes[best], "votes": dict(zip(self.classes, votes)), "pairwise_decision": values}

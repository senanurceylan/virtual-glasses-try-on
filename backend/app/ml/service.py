"""Yüz şekli ML tahmin servisi: modeli uygulama başlangıcında BİR KEZ yükler ve bellekte tutar.

Model dosyası yoksa, bozuksa ya da manifest'teki SHA-256 ile uyuşmuyorsa uygulama çökmez: servis
"kullanılamıyor" durumuna geçer, /api/ml uçları 503 döner, diğer her şey (katalog, hesaplar, admin) ve
tarayıcıdaki geometrik analiz çalışmaya devam eder.

Gizlilik: gönderilen 21 özellik yalnızca bellekte işlenir; veri tabanına yazılmaz ve günlüğe kaydedilmez.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from app.ml.svm import ModelFormatError, SvmModel

log = logging.getLogger("sanal_gozluk.ml")

MANIFEST_PATH = Path(__file__).resolve().parent / "model_manifest.json"


@dataclass
class ModelStore:
    model: SvmModel | None = None
    manifest: dict = field(default_factory=dict)
    error: str | None = None

    @property
    def available(self) -> bool:
        return self.model is not None


def load_model(model_path: Path, manifest_path: Path = MANIFEST_PATH) -> ModelStore:
    """Manifest'i ve modeli okur, bütünlüğü ve uyumu denetler. Hata fırlatmaz; hatayı ModelStore.error'a yazar."""
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log.warning("ML manifest okunamadı: %s", type(exc).__name__)
        return ModelStore(error="Model bilgisi (manifest) okunamadı.")
    if not model_path.is_file():
        log.warning("ML model dosyası bulunamadı: %s", model_path.name)
        return ModelStore(manifest=manifest, error="Model dosyası bulunamadı. Kurulum: backend/README.md → ML modeli.")
    raw = model_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest.get("sha256"):
        log.warning("ML model dosyasının SHA-256 özeti manifest ile uyuşmuyor")
        return ModelStore(manifest=manifest, error="Model dosyası doğrulanamadı (SHA-256 uyuşmuyor).")
    try:
        model = SvmModel.from_dict(json.loads(raw))
    except (ValueError, ModelFormatError) as exc:
        log.warning("ML model dosyası geçersiz: %s", exc)
        return ModelStore(manifest=manifest, error="Model dosyası geçersiz.")
    if (
        model.version != manifest.get("version")
        or list(model.features) != manifest.get("features")
        or list(model.classes) != manifest.get("classes")
    ):
        return ModelStore(manifest=manifest, error="Model dosyası manifest ile uyuşmuyor (sürüm, özellik ya da sınıf).")
    log.info("ML modeli yüklendi: %s (%d destek vektörü)", model.version, len(model.support_vectors))
    return ModelStore(model=model, manifest=manifest)

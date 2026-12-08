"""ML yüz şekli tahmini (Aşama 14): SVM (RBF) + 21 geometrik özellik.

- Model uygulama başlangıcında bir kez yüklenir (app.main lifespan → app.state.ml).
- Yalnızca tarayıcıda hesaplanmış 21 özellik alınır; kamera görüntüsü ve yüz noktaları gönderilmez.
- Özellikler veri tabanına yazılmaz, günlüğe kaydedilmez; yanıt önbelleğe alınmaz (Cache-Control: no-store).
- Model 5 sınıflıdır (elmas yok) ve olasılık kalibrasyonu yoktur: yanıtta güven yüzdesi bulunmaz.
"""

import math

from fastapi import APIRouter, Depends, HTTPException, Request

from app.config import get_settings
from app.ml.service import ModelStore
from app.schemas import MlFeatureInfo, MlModelInfo, MlPairwise, MlPredictRequest, MlPrediction
from app.security import RateLimiter

router = APIRouter(prefix="/api/ml/face-shape", tags=["ml"])

PRIVACY = (
    "Tahmin için tarayıcı yalnızca 21 geometrik oranı (çok karenin medyanı) gönderir. Kamera görüntüsü ve yüz "
    "noktaları gönderilmez. Özellikler yalnızca bellekte işlenir; veri tabanına yazılmaz ve günlüğe kaydedilmez."
)

# Fiziksel olarak makul aralıklar (eğitim verisindeki aralıktan çok daha geniş; yalnızca bozuk girdiyi reddeder).
ANGLE_FEATURES = {"A"}
BOUNDS_ANGLE = (60.0, 180.0)
BOUNDS_RATIO = (0.01, 3.0)

ml_limiter = RateLimiter(get_settings().ml_rate_limit_per_minute)


def bounds(key: str) -> tuple[float, float]:
    return BOUNDS_ANGLE if key in ANGLE_FEATURES else BOUNDS_RATIO


def get_store(request: Request) -> ModelStore:
    store = getattr(request.app.state, "ml", None)
    return store if store is not None else ModelStore(error="Model yüklenmedi.")


def limit_ml(request: Request) -> None:
    if not ml_limiter.check(request.client.host if request.client else "unknown"):
        raise HTTPException(status_code=429, detail="Çok fazla tahmin isteği; lütfen biraz bekleyin.")


@router.get("/model", response_model=MlModelInfo, summary="Model sürümü, sınıflar, özellik sırası ve durum")
def model_info(store: ModelStore = Depends(get_store)) -> MlModelInfo:
    m = store.model
    feats = list(m.features) if m else store.manifest.get("features", [])
    return MlModelInfo(
        available=store.available,
        error=store.error,
        version=m.version if m else store.manifest.get("version"),
        classes=list(m.classes) if m else store.manifest.get("classes", []),
        features=[MlFeatureInfo(key=k, min=bounds(k)[0], max=bounds(k)[1]) for k in feats],
        supports_diamond=False,
        probability_calibrated=False,
        evaluation=store.manifest.get("evaluation"),
        privacy=PRIVACY,
    )


@router.post(
    "/predict",
    response_model=MlPrediction,
    summary="21 özellikten yüz şekli tahmini (SVM)",
    responses={
        409: {"description": "İstemcinin beklediği model sürümü farklı"},
        422: {"description": "Eksik, fazla ya da aralık dışı özellik"},
        429: {"description": "Hız sınırı"},
        503: {"description": "Model kullanılamıyor (geometrik analiz tarayıcıda çalışmaya devam eder)"},
    },
    dependencies=[Depends(limit_ml)],
)
def predict(payload: MlPredictRequest, store: ModelStore = Depends(get_store)) -> MlPrediction:
    model = store.model
    if model is None:
        raise HTTPException(status_code=503, detail=store.error or "Model kullanılamıyor.")
    if payload.model_version is not None and payload.model_version != model.version:
        raise HTTPException(status_code=409, detail=f"Model sürümü uyuşmuyor (sunucu: {model.version}).")

    expected = set(model.features)
    got = set(payload.features)
    if got != expected:
        missing, extra = sorted(expected - got), sorted(got - expected)
        raise HTTPException(
            status_code=422,
            detail={"message": "Özellik listesi modelle uyuşmuyor.", "missing": missing, "unexpected": extra},
        )
    out_of_range = [
        k for k, v in payload.features.items() if not (math.isfinite(v) and bounds(k)[0] <= v <= bounds(k)[1])
    ]
    if out_of_range:
        raise HTTPException(status_code=422, detail={"message": "Aralık dışı özellik değeri.", "features": sorted(out_of_range)})

    # Eğitimdeki sıraya göre diz (istemcideki sıra önemsiz).
    x = [float(payload.features[k]) for k in model.features]
    result = model.predict(x)
    cls = model.classes
    pairs = [(cls[i], cls[j]) for i in range(len(cls)) for j in range(i + 1, len(cls))]
    return MlPrediction(
        model_version=model.version,
        label=result["label"],
        votes=result["votes"],
        pairwise=[MlPairwise(pair=p, decision=v) for p, v in zip(pairs, result["pairwise_decision"])],
    )

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api } from '../api/client.js';
import { ML_POLICY } from '../core/mlFeatureWindow.js';
import { MlPredictor } from '../core/mlPredictor.js';

const TICK_MS = 500;
const OFFLINE_RETRY_MS = 15000;

const INITIAL = { status: 'off', info: null, result: null, stale: false, error: null, latency: null, counts: null, reason: null };

/**
 * SVM yüz şekli tahmini (Aşama 14). Yalnızca `enabled` iken çalışır (SVM ya da karşılaştırma modu).
 *
 * status: 'off' | 'loading' | 'ready' | 'unavailable' (model kurulu değil) | 'offline' (backend kapalı)
 * result: { label, votes, pairwise, modelVersion, samples, at, epoch } | null
 * stale : sonuç var ama şu an geçerli ölçüm yok (ör. baş dönük)
 *
 * İstek politikası, sıra/dönem güvenliği ve gecikme ölçümü MlPredictor'dadır (core/mlPredictor.js).
 */
export function useMlFaceShape({ enabled, faceShapeRef, mlWindowRef, policy = ML_POLICY, client = api }) {
  const [view, setView] = useState(INITIAL);
  const infoRef = useRef(null);

  const loadInfo = useCallback(
    (isCancelled = () => false) => {
      setView((v) => ({ ...v, status: 'loading', error: null }));
      client
        .mlModel()
        .then((info) => {
          if (isCancelled()) return;
          infoRef.current = info;
          setView((v) => ({ ...v, info, status: info.available ? 'ready' : 'unavailable', error: info.available ? null : info.error }));
        })
        .catch((err) => {
          if (!isCancelled()) setView((v) => ({ ...v, status: err.status === 0 ? 'offline' : 'unavailable', error: err.message }));
        });
    },
    [client],
  );

  const predictor = useMemo(
    () =>
      new MlPredictor({
        client,
        policy,
        onChange: (patch) => setView((v) => ({ ...v, ...patch })),
        onVersionMismatch: () => loadInfo(),
      }),
    [client, policy, loadInfo],
  );

  // Model bilgisi: mod açılınca bir kez.
  useEffect(() => {
    if (!enabled) {
      predictor.reset();
      setView((v) => ({ ...v, status: 'off', result: null, stale: false, error: null, reason: null }));
      return undefined;
    }
    let cancelled = false;
    loadInfo(() => cancelled);
    return () => {
      cancelled = true;
    };
  }, [enabled, loadInfo, predictor]);

  // Backend kapalıysa ara ara yeniden dene (geometrik analiz bu sırada çalışmaya devam eder).
  useEffect(() => {
    if (!enabled || view.status !== 'offline') return undefined;
    const id = setTimeout(() => loadInfo(), OFFLINE_RETRY_MS);
    return () => clearTimeout(id);
  }, [enabled, view.status, loadInfo]);

  const ready = enabled && view.status === 'ready';
  useEffect(() => {
    if (!ready) return undefined;
    predictor.setVersion(infoRef.current?.version ?? null);
    const id = setInterval(() => {
      const est = faceShapeRef.current;
      const win = mlWindowRef.current;
      if (!est || !win) return;
      const { reason } = predictor.tick({ geoStatus: est.state.status, features: win.median(), epoch: win.epoch, samples: win.size });
      setView((v) => (v.reason === reason ? v : { ...v, reason }));
    }, TICK_MS);
    return () => {
      clearInterval(id);
      predictor.abort();
    };
  }, [ready, predictor, faceShapeRef, mlWindowRef]);

  /** Backend geri geldiyse ya da model kurulduysa elle yeniden dene. */
  const retry = useCallback(() => loadInfo(), [loadInfo]);

  return { ...view, retry };
}

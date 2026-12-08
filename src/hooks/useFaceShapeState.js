import { useEffect, useMemo, useState } from 'react';
import { SHAPES } from '../core/faceShape.js';
import { FRAME_STYLES } from '../core/frameStyles.js';
import { recommendFrames } from '../core/recommendations.js';

const REFRESH_MS = 300;

/**
 * Yüz şekli tahmincisinin durumunu periyodik okur ve önerileri hesaplar.
 * Hem yüz analizi paneli hem gözlük kataloğu ("Önerilen" rozetleri) aynı sonucu kullanır.
 * options.styles / options.rules: backend'den gelen çerçeveler ve veri tabanındaki öneri kuralları
 * (verilmezse yerel tanımlar).
 *
 * Öneri temeli (Aşama 14):
 *   basis 'geometric' : kişinin ölçülen oranları (önceki davranış, değişmedi)
 *   basis 'ml'        : SVM'in tahmin ettiği sınıfın tipik oranları (faceShape.js prototipleri). SVM yalnızca bir
 *                       sınıf etiketi verdiği için öneriler o şeklin tanımına göre hesaplanır.
 *
 * @returns {{ state, shown, stale, recommendations, basis }}
 *   shown : gösterilecek geometrik sonuç (güncel ya da son geçerli)
 *   stale : gösterilen sonuç güncel ölçüm değil (ör. baş dönük, ağız açık)
 */
export function useFaceShapeState(faceShapeRef, options) {
  const [state, setState] = useState(() => ({ ...faceShapeRef.current.state }));

  useEffect(() => {
    const id = setInterval(() => setState({ ...faceShapeRef.current.state }), REFRESH_MS);
    return () => clearInterval(id);
  }, [faceShapeRef]);

  return useFaceShapeView(state, options);
}

/** Öneri hesabında kullanılacak oranlar (yoksa null). */
export function recommendationRatios({ basis, shown, mlLabel }) {
  if (basis === 'ml') return mlLabel && SHAPES[mlLabel] ? SHAPES[mlLabel].proto : null;
  return shown?.ratios ?? null;
}

/** Durumdan görünüm verisi (React'e bağlı ama polling'den bağımsız; testlerde doğrudan kullanılır). */
export function useFaceShapeView(state, { styles = FRAME_STYLES, rules, basis = 'geometric', mlLabel = null } = {}) {
  const shown = state?.result ?? state?.last ?? null;
  const stale = Boolean(shown && !state?.result);
  const ratios = recommendationRatios({ basis, shown, mlLabel });
  // Öneriler oranlar anlamlı ölçüde değişince yeniden hesaplanır (kartlar titremesin).
  const ratiosKey = ratios ? `${basis}:${Object.values(ratios).map((v) => v.toFixed(2)).join()}` : '';
  const recommendations = useMemo(
    () => (ratios ? recommendFrames(ratios, styles, 3, rules) : []),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ratiosKey, styles, rules],
  );
  return { state, shown, stale, recommendations, basis };
}

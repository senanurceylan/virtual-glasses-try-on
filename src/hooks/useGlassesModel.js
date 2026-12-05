import { useEffect, useState } from 'react';
import { GLASSES, loadImage } from '../render/glassesCatalog.js';

const cache = new Map(); // "id|src" → Promise<HTMLImageElement> (admin görseli değiştirirse yeni anahtar)

/**
 * Seçili gözlük modelinin görselini yükler. Model değişince yeni görsel yüklenene kadar
 * önceki gözlük gösterilmeye devam eder (geçişte boş kare olmaz). İlk yüklemede `glasses` null'dır.
 * catalog: backend'den gelen katalog; yoksa yerel GLASSES.
 */
export function useGlassesModel(id, catalog = GLASSES) {
  const model = catalog.find((g) => g.id === id) ?? catalog[0];
  const [state, setState] = useState({ glasses: null, error: null });

  useEffect(() => {
    let cancelled = false;
    const key = `${model.id}|${model.src}`;
    if (!cache.has(key)) cache.set(key, loadImage(model.src));
    cache
      .get(key)
      .then((image) => !cancelled && setState({ glasses: { ...model, image }, error: null }))
      .catch((err) => {
        cache.delete(key);
        if (!cancelled) setState((s) => ({ ...s, error: err.message }));
      });
    return () => {
      cancelled = true;
    };
  }, [model]);

  return { model, ...state };
}

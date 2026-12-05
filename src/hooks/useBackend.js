import { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client.js';
import { catalogFromApi, ratingsFromApi } from '../core/catalogData.js';
import { DEFAULT_RULES, rulesFromApi } from '../core/recommendations.js';
import { GLASSES } from '../render/glassesCatalog.js';

/** Başlangıç durumu: yerel katalog ve yerleşik kurallar (backend yanıtı gelene kadar ya da hiç gelmezse). */
export const LOCAL_BACKEND_STATE = { status: 'loading', catalog: GLASSES, ratings: {}, rules: DEFAULT_RULES, error: null };

/**
 * Katalog, puan özetleri ve öneri kurallarını backend'den BİR KEZ yükler (kamera karelerinden bağımsız).
 * Backend kapalıysa status 'offline' olur ve yerel katalog/kurallarla devam edilir;
 * kamera ve gözlük deneme işlevleri etkilenmez.
 */
export function useBackend() {
  const [state, setState] = useState(LOCAL_BACKEND_STATE);

  const load = useCallback(async () => {
    setState((s) => ({ ...s, status: 'loading', error: null }));
    try {
      const [items, rules] = await Promise.all([api.catalog(), api.recommendationRules()]);
      setState({
        status: 'online',
        catalog: catalogFromApi(items),
        ratings: ratingsFromApi(items),
        rules: rulesFromApi(rules?.rules),
        error: null,
      });
    } catch (err) {
      // Yerel veriler korunur (önceden yüklenmiş API verisi varsa o da).
      setState((s) => ({ ...s, status: 'offline', error: err.message }));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  /** Yeni değerlendirmeden sonra tek gözlüğün puan özetini günceller (tüm kataloğu yeniden çekmeden). */
  const setRating = useCallback((slug, rating) => setState((s) => ({ ...s, ratings: { ...s.ratings, [slug]: rating } })), []);

  return { ...state, reload: load, setRating };
}

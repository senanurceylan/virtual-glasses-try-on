import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api/client.js';

/**
 * Oturum durumu ve favoriler (Aşama 11).
 *
 * status: 'loading' | 'ready' | 'offline' (backend kapalı: herkes misafir sayılır)
 * user  : null (misafir) ya da { id, email, display_name, role }
 *
 * Misafirler kamera, gözlük deneme, yüz şekli analizi ve önerileri girişsiz kullanır; bu hook yalnızca
 * puan/yorum, favori, profil ve admin paneli için gereklidir. Oturum anahtarı HttpOnly çerezdedir;
 * burada saklanmaz. Arayüzdeki rol yalnızca görünüm içindir: yetkiyi her istekte sunucu denetler.
 */
export function useAuth() {
  const [state, setState] = useState({ status: 'loading', user: null, favorites: new Set() });
  // Güncel favoriler (setState güncelleyicisi gecikmeli çalışabildiği için karar buradan okunur).
  const favoritesRef = useRef(state.favorites);
  useEffect(() => {
    favoritesRef.current = state.favorites;
  }, [state.favorites]);

  const loadFavorites = useCallback(async () => {
    try {
      const { slugs } = await api.favorites();
      setState((s) => ({ ...s, favorites: new Set(slugs) }));
    } catch {
      // favoriler yüklenemezse boş kalır; oturum etkilenmez
    }
  }, []);

  const applyUser = useCallback(
    (user) => {
      setState({ status: 'ready', user, favorites: new Set() });
      if (user) loadFavorites();
    },
    [loadFavorites],
  );

  const refresh = useCallback(async () => {
    try {
      const { user } = await api.session();
      applyUser(user);
    } catch {
      setState({ status: 'offline', user: null, favorites: new Set() });
    }
  }, [applyUser]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = useCallback(async (form) => applyUser((await api.login(form)).user), [applyUser]);
  const register = useCallback(async (form) => applyUser((await api.register(form)).user), [applyUser]);
  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      applyUser(null);
    }
  }, [applyUser]);

  /** Favori ekle/çıkar. Arayüz hemen güncellenir; sunucu hata verirse geri alınır. */
  const toggleFavorite = useCallback(async (slug) => {
    const adding = !favoritesRef.current.has(slug);
    const set = (has) => {
      const next = new Set(favoritesRef.current);
      if (has) next.add(slug);
      else next.delete(slug);
      favoritesRef.current = next; // art arda hızlı tıklamada da doğru karar verilsin
      setState((s) => ({ ...s, favorites: next }));
    };
    set(adding);
    try {
      await (adding ? api.addFavorite(slug) : api.removeFavorite(slug));
    } catch (err) {
      set(!adding);
      throw err;
    }
  }, []);

  /** Bir istek 401 dönerse (oturum süresi doldu, hesap pasife alındı) arayüzü misafire çevirir. */
  const handleAuthError = useCallback(
    (err) => {
      if (err?.status === 401) applyUser(null);
    },
    [applyUser],
  );

  return {
    ...state,
    isAdmin: state.user?.role === 'admin',
    login,
    register,
    logout,
    refresh,
    toggleFavorite,
    reloadFavorites: loadFavorites,
    handleAuthError,
  };
}

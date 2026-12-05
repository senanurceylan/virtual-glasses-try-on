import { useCallback, useEffect, useState } from 'react';

/** Uygulamanın sayfaları. Ek yönlendirme kütüphanesi kullanılmaz; adres çubuğunda #/profil gibi görünür. */
export const PAGES = { try: '', profile: 'profil', admin: 'admin' };

export function pageFromHash(hash) {
  const name = (hash ?? '').replace(/^#\/?/, '').split(/[/?]/)[0];
  return Object.keys(PAGES).find((k) => PAGES[k] === name && name) ?? 'try';
}

/**
 * Basit hash yönlendirmesi. Sayfa değişse de deneme ekranı DOM'dan kaldırılmaz (yalnızca gizlenir);
 * böylece kamera akışı ve yüz takibi kesilmez.
 */
export function useHashRoute() {
  const [page, setPage] = useState(() => (typeof window === 'undefined' ? 'try' : pageFromHash(window.location.hash)));

  useEffect(() => {
    const onChange = () => setPage(pageFromHash(window.location.hash));
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);

  const navigate = useCallback((next) => {
    const hash = PAGES[next] ? `#/${PAGES[next]}` : '#/';
    if (window.location.hash !== hash) window.location.hash = hash;
    setPage(next in PAGES ? next : 'try');
    window.scrollTo?.({ top: 0 });
  }, []);

  return { page, navigate };
}

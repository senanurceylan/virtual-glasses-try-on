// Aşama 11: hesaplar, favoriler, profil ve admin paneli (frontend).
// Ağ yoktur: fetch sahte fonksiyonla değiştirilir; bileşenler sunucu tarafında HTML'e çizilerek denetlenir.
// Gerçek PostgreSQL ile uçtan uca yetki testleri backend/tests altındadır.
import { createElement as h } from 'react';
import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { api, errorMessage } from '../src/api/client.js';
import { AuthDialog, validateAuthForm } from '../src/components/AuthDialog.jsx';
import { GlassesCatalog } from '../src/components/GlassesCatalog.jsx';
import { ReviewsPanel } from '../src/components/ReviewsPanel.jsx';
import { UserMenu } from '../src/components/UserMenu.jsx';
import { emptyForm, formToPayload, glassesToForm, NUMBER_FIELDS, slugify } from '../src/core/adminCatalog.js';
import { pageFromHash } from '../src/hooks/useHashRoute.js';
import { CatalogTable, GlassesForm, StatsView, UsersTable } from '../src/pages/AdminPage.jsx';
import { ProfileView } from '../src/pages/ProfilePage.jsx';
import { GLASSES } from '../src/render/glassesCatalog.js';

const html = (el) => renderToString(el).replace(/<!-- -->/g, '');
const fake = (status, body, calls = []) => async (url, init) => {
  calls.push({ url, init });
  return { ok: status < 400, status, json: async () => (body === undefined ? Promise.reject(new Error('gövde yok')) : body) };
};
const USER = { id: 7, email: 'ayse@ornek.com', display_name: 'Ayşe', role: 'user', created_at: '2026-12-05T10:00:00Z' };
const ADMIN = { ...USER, id: 1, display_name: 'Yönetici', role: 'admin' };

/** GLASSES öğesi → admin API yanıtı (AdminGlasses). */
const adminItem = (g, extra = {}) => ({
  slug: g.id,
  name: g.name,
  description: g.description,
  image_path: g.src,
  modes: g.modes,
  anchors: g.anchors,
  lens: g.style.lens,
  bridge: g.style.bridge,
  rim: g.style.rim,
  traits: g.style.traits,
  double_bridge: Boolean(g.style.doubleBridge),
  hand_drawn_svg: Boolean(g.style.handDrawnSvg),
  rating: { average: null, count: 0 },
  is_active: true,
  sort_order: 1,
  favorites: 0,
  ...extra,
});

describe('API istemcisi: hesap ve admin', () => {
  it('giriş/kayıt yalnızca gerekli alanları gönderir, çerez aynı kökenle sınırlı', async () => {
    const calls = [];
    await api.register({ email: 'a@b.co', password: 'parola-123', displayName: 'Ali', role: 'admin' }, { fetchImpl: fake(201, { user: USER }, calls) });
    expect(calls[0].url).toBe('/api/auth/register');
    expect(JSON.parse(calls[0].init.body)).toEqual({ email: 'a@b.co', password: 'parola-123', display_name: 'Ali' });
    expect(calls[0].init.credentials).toBe('same-origin');
    await api.login({ email: 'a@b.co', password: 'x' }, { fetchImpl: fake(200, { user: USER }, calls) });
    expect(calls[1]).toMatchObject({ url: '/api/auth/login', init: { method: 'POST' } });
  });

  it('204 yanıtı null döner (çıkış, favori, silme)', async () => {
    const calls = [];
    expect(await api.logout({ fetchImpl: fake(204, undefined, calls) })).toBeNull();
    expect(await api.addFavorite('a b', { fetchImpl: fake(204, undefined, calls) })).toBeNull();
    expect(await api.removeFavorite('round-gold', { fetchImpl: fake(204, undefined, calls) })).toBeNull();
    expect(await api.deleteReview(5, { fetchImpl: fake(204, undefined, calls) })).toBeNull();
    expect(calls.map((c) => `${c.init.method} ${c.url}`)).toEqual([
      'POST /api/auth/logout',
      'PUT /api/me/favorites/a%20b',
      'DELETE /api/me/favorites/round-gold',
      'DELETE /api/reviews/5',
    ]);
  });

  it('kendi değerlendirmesi yoksa null; düzenleme yalnızca puan ve yorum gönderir', async () => {
    expect(await api.myReview('round-gold', { fetchImpl: fake(200, null) })).toBeNull();
    const calls = [];
    await api.updateReview(3, { rating: 4, comment: '  iyi  ', user_id: 9 }, { fetchImpl: fake(200, {}, calls) });
    expect(calls[0]).toMatchObject({ url: '/api/reviews/3', init: { method: 'PATCH' } });
    expect(JSON.parse(calls[0].init.body)).toEqual({ rating: 4, comment: 'iyi' });
  });

  it('admin çağrıları doğru uçlara gider; arama parametresi kodlanır', async () => {
    const calls = [];
    const f = { fetchImpl: fake(200, {}, calls) };
    await api.admin.users({ q: 'ali&x=1', offset: 25 }, f);
    await api.admin.users({}, f);
    await api.admin.setUserActive(4, false, f);
    await api.admin.updateGlasses('round-gold', { is_active: false }, f);
    expect(calls[0].url).toBe('/api/admin/users?q=ali%26x%3D1&limit=50&offset=25');
    expect(calls[1].url).toBe('/api/admin/users?limit=50&offset=0');
    expect(JSON.parse(calls[2].init.body)).toEqual({ is_active: false });
    expect(calls[3]).toMatchObject({ url: '/api/admin/glasses/round-gold', init: { method: 'PATCH' } });
  });

  it('yetki ve doğrulama hataları Türkçe mesaja çevrilir', async () => {
    await expect(api.profile({ fetchImpl: fake(401, {}) })).rejects.toMatchObject({ status: 401, message: 'Bu işlem için giriş yapmalısınız.' });
    expect(errorMessage(403, {})).toBe('Bu işlem için yetkiniz yok.');
    expect(errorMessage(409, { detail: 'Bu e-posta adresiyle zaten bir hesap var.' })).toMatch('zaten');
    expect(errorMessage(422, { detail: [{ loc: ['body', 'password'] }] })).toMatch('8–128');
    expect(errorMessage(422, { detail: [{ loc: ['body', 'lens', 'width'] }] })).toBe('Geçersiz değer: lens.width izin verilen aralığın dışında.');
  });
});

describe('sayfa yönlendirme', () => {
  it('hash → sayfa; bilinmeyen adres deneme ekranına düşer', () => {
    expect(pageFromHash('')).toBe('try');
    expect(pageFromHash('#/')).toBe('try');
    expect(pageFromHash('#/profil')).toBe('profile');
    expect(pageFromHash('#/admin')).toBe('admin');
    expect(pageFromHash('#/admin?x=1')).toBe('admin');
    expect(pageFromHash('#/yok')).toBe('try');
  });
});

describe('admin katalog formu', () => {
  it('katalogdaki tüm gözlükler form üzerinden kayıpsız gidip gelir (çokgen cam, çerçeve tipi gibi ek parametreler dahil)', () => {
    for (const g of GLASSES) {
      const { body, error } = formToPayload(glassesToForm(adminItem(g)), { create: true });
      expect(error).toBeUndefined();
      expect(body.slug).toBe(g.id);
      expect(body.lens).toEqual(Object.fromEntries(Object.entries(g.style.lens)));
      expect(body.rim).toEqual(g.style.rim);
      expect(body.traits).toEqual(g.style.traits);
      expect(body.bridge).toBe(g.style.bridge);
      expect(body.modes).toEqual(g.modes);
      expect(body.double_bridge).toBe(Boolean(g.style.doubleBridge));
    }
  });

  it('düzenlemede slug gönderilmez; aralık dışı değerler anlaşılır hatayla durdurulur', () => {
    const form = glassesToForm(adminItem(GLASSES[0]));
    expect(formToPayload(form, { create: false }).body.slug).toBeUndefined();
    expect(formToPayload({ ...form, 'lens.width': '20' }, { create: false }).error).toMatch('Cam genişliği');
    expect(formToPayload({ ...form, 'lens.p': 'abc' }, { create: false }).error).toMatch('Köşelilik');
    expect(formToPayload({ ...form, 'lens.width': '5,4' }, { create: false }).body.lens.width).toBe(5.4);
    expect(formToPayload({ ...form, modes: { '2d': false, '3d': false } }, { create: false }).error).toMatch('mod');
    expect(formToPayload({ ...form, 'rim.color': 'red' }, { create: false }).error).toMatch('Renk');
    expect(formToPayload({ ...form, name: '  ' }, { create: false }).error).toMatch('Ad');
    expect(formToPayload({ ...form, slug: 'Büyük Harf' }, { create: true }).error).toMatch('Kısa ad');
    expect(formToPayload({ ...form, sort_order: '1.5' }, { create: false }).error).toMatch('Sıra');
  });

  it('boş form makul varsayılanlarla geçerli; isteğe bağlı damla alanı boşsa gönderilmez', () => {
    const form = { ...emptyForm('/glasses/round-gold.png'), slug: 'yeni-model', name: 'Yeni', description: 'Deneme' };
    const { body } = formToPayload(form, { create: true });
    expect(body.lens).not.toHaveProperty('teardrop');
    expect(body.is_active).toBe(true);
    expect(NUMBER_FIELDS.length).toBe(13);
  });

  it('Türkçe addan slug önerisi', () => {
    expect(slugify('Yeşil Yuvarlak Çerçeve')).toBe('yesil-yuvarlak-cerceve');
    expect(slugify('  İnce Ğüz  ')).toBe('ince-guz');
    expect(slugify('***')).toBe('');
  });
});

describe('giriş penceresi', () => {
  it('ön denetim', () => {
    expect(validateAuthForm('login', { email: 'x', password: 'a', displayName: '' })).toMatch('e-posta');
    expect(validateAuthForm('login', { email: 'a@b.co', password: '', displayName: '' })).toMatch('Parola');
    expect(validateAuthForm('register', { email: 'a@b.co', password: 'kisa', displayName: 'Ali' })).toMatch('8');
    expect(validateAuthForm('register', { email: 'a@b.co', password: 'uzun-parola', displayName: 'A' })).toMatch('Adınız');
    expect(validateAuthForm('register', { email: 'a@b.co', password: 'uzun-parola', displayName: 'Ali' })).toBeNull();
  });

  it('kapalıyken çizilmez; açıkken parola alanı ve misafir bilgisi var', () => {
    expect(html(h(AuthDialog, { open: false }))).toBe('');
    const out = html(h(AuthDialog, { open: true, initialMode: 'login', onClose: () => {} }));
    expect(out).toContain('type="password"');
    expect(out).toContain('autoComplete="current-password"');
    expect(out).toContain('giriş yapmadan da kullanılabilir');
    expect(out).toContain('Kamera görüntüsü ve yüz verisi hesabınıza kaydedilmez');
  });
});

describe('başlık menüsü', () => {
  const base = { logout: () => {}, favorites: new Set() };
  it('misafire giriş düğmesi, kullanıcıya profil, admine ayrıca admin paneli', () => {
    expect(html(h(UserMenu, { auth: { ...base, status: 'ready', user: null } }))).toContain('Giriş yap');
    const user = html(h(UserMenu, { auth: { ...base, status: 'ready', user: USER, isAdmin: false }, page: 'try' }));
    expect(user).toContain('Ayşe');
    expect(user).toContain('Çıkış');
    expect(user).not.toContain('Admin paneli');
    const admin = html(h(UserMenu, { auth: { ...base, status: 'ready', user: ADMIN, isAdmin: true }, page: 'admin' }));
    expect(admin).toContain('Admin paneli');
    expect(admin).toMatch(/aria-current="page"[^>]*>Admin paneli/);
  });

  it('backend kapalıyken misafir yazar; yüklenirken hiçbir şey çizmez', () => {
    expect(html(h(UserMenu, { auth: { ...base, status: 'offline', user: null } }))).toContain('Misafir');
    expect(html(h(UserMenu, { auth: { ...base, status: 'loading', user: null } }))).toBe('');
  });
});

describe('değerlendirme paneli ve favoriler', () => {
  const props = { glasses: GLASSES[1], backendStatus: 'online', rating: { average: null, count: 0 }, onRated: () => {} };

  it('misafir yorumları okur ama form yerine giriş daveti görür', () => {
    const out = html(h(ReviewsPanel, { ...props, user: null }));
    expect(out).not.toContain('<textarea');
    expect(out).toContain('Puan vermek ve yorum yazmak için giriş yapın');
    expect(out).toContain('Favorilere ekle');
  });

  it('girişli kullanıcı formu ve favori durumunu görür', () => {
    const out = html(h(ReviewsPanel, { ...props, user: USER, isFavorite: true }));
    expect(out).toContain('<textarea');
    expect(out).toContain('aria-pressed="true"');
    expect(out).toContain('Favorilerde');
  });

  it('katalog kartlarında favori işareti yalnızca girişli kullanıcıya', () => {
    const base = { recommendations: [], selectedId: 'classic-black', onSelect: () => {}, catalog: GLASSES };
    expect(html(h(GlassesCatalog, base))).not.toContain('badge-fav');
    const out = html(h(GlassesCatalog, { ...base, favorites: new Set(['round-gold', 'aviator-silver']) }));
    expect(out.match(/class="badge-fav"/g)).toHaveLength(2);
  });
});

describe('profil', () => {
  it('hesap bilgisi, favoriler ve değerlendirmeler; kaldırılmış gözlük işaretli', () => {
    const profile = {
      user: USER,
      favorites: [{ slug: 'round-gold', name: 'Yuvarlak', image_path: '/glasses/round-gold.png', rating: { average: 4.5, count: 2 } }],
      reviews: [
        { id: 1, glasses_slug: 'round-gold', glasses_name: 'Yuvarlak', glasses_active: true, rating: 4, comment: '<b>güzel</b>', created_at: '2026-12-05T10:00:00Z', updated_at: null },
        { id: 2, glasses_slug: 'eski', glasses_name: 'Eski', glasses_active: false, rating: 2, comment: null, created_at: '2026-12-05T10:00:00Z', updated_at: '2026-12-05T11:00:00Z' },
      ],
    };
    const out = html(h(ProfileView, { profile, onTry: () => {}, onRemoveFavorite: () => {}, onDeleteReview: () => {} }));
    expect(out).toContain('ayse@ornek.com');
    expect(out).toContain('Kullanıcı');
    expect(out).toContain('Favori gözlüklerim (1)');
    expect(out).toContain('★ 4.5 · 2 değerlendirme');
    expect(out).toContain('Değerlendirmelerim (2)');
    expect(out).toContain('katalogdan kaldırıldı');
    expect(out).toContain('düzenlendi');
    expect(out).toContain('&lt;b&gt;güzel&lt;/b&gt;'); // yorum HTML olarak çalıştırılmaz
    expect(out).not.toContain('password');
  });
});

describe('admin paneli', () => {
  it('istatistik kutuları', () => {
    const stats = { users_total: 12, users_active: 11, admins: 1, glasses_total: 7, glasses_active: 6, reviews_total: 30, average_rating: 4.236, favorites_total: 9 };
    const out = html(h(StatsView, { stats }));
    for (const text of ['Kullanıcı', '12', '11 etkin · 1 yönetici', '7', '6 katalogda', '30', '4.24']) expect(out).toContain(text);
    expect(html(h(StatsView, { stats: { ...stats, average_rating: null } }))).toContain('–');
  });

  it('katalog tablosu pasif gözlüğü işaretler, etkinleştirme düğmesi sunar', () => {
    const items = [adminItem(GLASSES[0]), adminItem(GLASSES[1], { is_active: false, favorites: 3 })];
    const out = html(h(CatalogTable, { items, onEdit: () => {}, onToggle: () => {} }));
    expect(out).toContain('Pasife al');
    expect(out).toContain('Etkinleştir');
    expect(out).toContain('class="is-inactive"');
  });

  it('gözlük formu: görsel listesi, şablon, 13 sayısal parametre; düzenlemede slug kilitli', () => {
    const images = ['/glasses/classic-black.png', '/glasses/round-gold.png'];
    const create = html(h(GlassesForm, { create: true, images, templates: [adminItem(GLASSES[0])], onSubmit: () => {}, onCancel: () => {} }));
    expect(create.match(/type="number"/g)).toHaveLength(13);
    expect(create).toContain('Parametreleri kopyala');
    expect(create).toContain('round-gold.png');
    expect(create).toContain('Gözlüğü ekle');
    const edit = html(h(GlassesForm, { create: false, initial: adminItem(GLASSES[4]), images, templates: [], onSubmit: () => {}, onCancel: () => {} }));
    expect(edit).toMatch(/<input[^>]*disabled=""[^>]*value="aviator-silver"/);
    expect(edit).toContain('<option value="/glasses/aviator-silver.png" selected="">'); // listede olmasa da mevcut görsel seçili
    expect(edit).toContain('value="0.18"'); // aviator damla parametresi forma gelir
  });

  it('kullanıcı tablosu: admin kendini pasife alamaz', () => {
    const items = [
      { id: 1, email: 'admin@ornek.com', display_name: 'Yönetici', role: 'admin', is_active: true, created_at: '2026-12-05T10:00:00Z', last_login_at: null, reviews: 0, favorites: 0 },
      { id: 2, email: 'ali@ornek.com', display_name: 'Ali', role: 'user', is_active: false, created_at: '2026-12-05T10:00:00Z', last_login_at: '2026-12-05T12:00:00Z', reviews: 2, favorites: 1 },
    ];
    const out = html(h(UsersTable, { items, meId: 1, onToggle: () => {} }));
    expect(out.match(/Pasife al/g)).toBeNull();
    expect(out).toContain('Etkinleştir');
    expect(out).toContain('siz');
    expect(out).toContain('hiç giriş yok');
  });
});

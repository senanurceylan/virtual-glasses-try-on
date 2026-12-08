// Backend API istemcisi.
//
// İstekler aynı kökene (/api) gider; geliştirmede Vite bunları backend'e (127.0.0.1:8000) yönlendirir,
// böylece CORS açmaya gerek kalmaz. Bu modül katalog, değerlendirme, öneri kuralı, hesap ve admin
// verisi taşır: kamera görüntüsü ve yüz noktaları ASLA gönderilmez. Tek istisna (Aşama 14): kullanıcı SVM ya da
// karşılaştırma modunu seçerse, ML tahmini için yalnızca 21 geometrik oranın çok kareli medyanı gönderilir
// (api.mlPredict); sunucu bunları saklamaz ve günlüğe yazmaz.
//
// Oturum (Aşama 11): sunucu HttpOnly + SameSite=Strict bir çerez verir; tarayıcı bunu aynı kökene giden
// isteklere kendisi ekler. JavaScript çereze erişemez, anahtar localStorage'a da yazılmaz.

const BASE = (typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_BASE) || '';
const TIMEOUT_MS = 5000;

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = 'ApiError';
    this.status = status; // 0 = sunucuya ulaşılamadı
  }
}

const FIELD_MESSAGES = {
  rating: 'Lütfen 1 ile 5 arasında bir puan seçin.',
  comment: 'Yorum en fazla 1000 karakter olabilir ve özel kontrol karakteri içeremez.',
  email: 'Geçerli bir e-posta adresi girin.',
  password: 'Parola 8–128 karakter olmalı.',
  display_name: 'Ad 2–50 karakter olmalı ve tek satır olmalı.',
  slug: 'Kısa ad yalnızca küçük harf, rakam ve tire içerebilir (ör. yesil-yuvarlak).',
  image_path: '2D görsel listeden seçilmeli.',
  modes: 'En az bir mod (2D veya 3D) seçin.',
  name: 'Ad boş olamaz (en fazla 100 karakter).',
  description: 'Açıklama boş olamaz (en fazla 500 karakter).',
};

const RANGE_FIELDS = ['lens', 'rim', 'traits', 'bridge', 'anchors'];

/** Sunucu hata yanıtından kullanıcıya gösterilecek Türkçe mesajı çıkarır. */
export function errorMessage(status, body) {
  if (status === 422 && Array.isArray(body?.detail)) {
    const locs = body.detail.map((d) => d.loc ?? []);
    const field = locs.flat().find((f) => FIELD_MESSAGES[f]);
    if (field) return FIELD_MESSAGES[field];
    const range = locs.find((loc) => RANGE_FIELDS.includes(loc[1]));
    if (range) return `Geçersiz değer: ${range.slice(1).join('.')} izin verilen aralığın dışında.`;
    return 'Gönderilen bilgiler geçersiz.';
  }
  if (typeof body?.detail === 'string') return body.detail;
  if (status === 401) return 'Bu işlem için giriş yapmalısınız.';
  if (status === 403) return 'Bu işlem için yetkiniz yok.';
  if (status === 429) return 'Çok fazla istek gönderildi; lütfen biraz sonra tekrar deneyin.';
  if (status >= 500) return 'Sunucu şu anda yanıt veremiyor.';
  return `Beklenmeyen yanıt (${status}).`;
}

async function request(path, { method = 'GET', body, timeout = TIMEOUT_MS, fetchImpl = globalThis.fetch, allowNull = false, signal } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  // Dışarıdan iptal (ör. yeni bir ML isteği eskisinin yerini aldı)
  const onAbort = () => controller.abort();
  signal?.addEventListener('abort', onAbort);
  let res;
  try {
    res = await fetchImpl(`${BASE}${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json', Accept: 'application/json' } : { Accept: 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
      credentials: 'same-origin',
      signal: controller.signal,
    });
  } catch {
    if (signal?.aborted) throw new ApiError('İstek iptal edildi.', -1);
    throw new ApiError('Sunucuya ulaşılamadı.', 0);
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', onAbort);
  }
  let data = null;
  try {
    data = await res.json();
  } catch {
    // gövdesiz ya da JSON olmayan yanıt (ör. proxy hata sayfası)
  }
  if (!res.ok) {
    // Vite proxy backend kapalıyken 502/504 döndürür: bunu "ulaşılamadı" sayıyoruz.
    if (res.status === 502 || res.status === 504) throw new ApiError('Sunucuya ulaşılamadı.', 0);
    throw new ApiError(errorMessage(res.status, data), res.status);
  }
  if (res.status === 204) return null;
  if (data === null && !allowNull) throw new ApiError('Sunucudan geçersiz yanıt alındı.', res.status);
  return data;
}

const enc = encodeURIComponent;
const slugPath = (slug) => `/api/glasses/${enc(slug)}`;
const query = (params) =>
  new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '')).toString();

export const api = {
  catalog: (opts) => request('/api/catalog', opts),
  recommendationRules: (opts) => request('/api/recommendation-rules', opts),
  reviews: (slug, { limit = 5, offset = 0, ...opts } = {}) => request(`${slugPath(slug)}/reviews?limit=${limit}&offset=${offset}`, opts),
  myReview: (slug, opts) => request(`${slugPath(slug)}/reviews/mine`, { ...opts, allowNull: true }),
  postReview: (slug, { rating, comment }, opts) =>
    request(`${slugPath(slug)}/reviews`, { ...opts, method: 'POST', body: { rating, comment: comment?.trim() || null } }),
  updateReview: (id, { rating, comment }, opts) =>
    request(`/api/reviews/${enc(id)}`, { ...opts, method: 'PATCH', body: { rating, comment: comment?.trim() || null } }),
  deleteReview: (id, opts) => request(`/api/reviews/${enc(id)}`, { ...opts, method: 'DELETE' }),

  // Hesap (Aşama 11)
  session: (opts) => request('/api/auth/me', opts),
  register: ({ email, password, displayName }, opts) =>
    request('/api/auth/register', { ...opts, method: 'POST', body: { email, password, display_name: displayName } }),
  login: ({ email, password }, opts) => request('/api/auth/login', { ...opts, method: 'POST', body: { email, password } }),
  logout: (opts) => request('/api/auth/logout', { ...opts, method: 'POST' }),
  profile: (opts) => request('/api/me/profile', opts),
  favorites: (opts) => request('/api/me/favorites', opts),
  addFavorite: (slug, opts) => request(`/api/me/favorites/${enc(slug)}`, { ...opts, method: 'PUT' }),
  removeFavorite: (slug, opts) => request(`/api/me/favorites/${enc(slug)}`, { ...opts, method: 'DELETE' }),

  // ML yüz şekli tahmini (Aşama 14). Özellikler adlarıyla gönderilir; sunucu eğitim sırasına kendisi dizer.
  mlModel: (opts) => request('/api/ml/face-shape/model', opts),
  mlPredict: (features, modelVersion, opts) =>
    request('/api/ml/face-shape/predict', { ...opts, method: 'POST', body: { features, model_version: modelVersion ?? null } }),

  // Admin (yalnızca admin rolü; sunucu her istekte yetkiyi yeniden denetler)
  admin: {
    stats: (opts) => request('/api/admin/stats', opts),
    glasses: (opts) => request('/api/admin/glasses', opts),
    assets: (opts) => request('/api/admin/assets', opts),
    createGlasses: (body, opts) => request('/api/admin/glasses', { ...opts, method: 'POST', body }),
    updateGlasses: (slug, body, opts) => request(`/api/admin/glasses/${enc(slug)}`, { ...opts, method: 'PATCH', body }),
    users: ({ q, limit = 50, offset = 0 } = {}, opts) => request(`/api/admin/users?${query({ q, limit, offset })}`, opts),
    setUserActive: (id, isActive, opts) =>
      request(`/api/admin/users/${enc(id)}`, { ...opts, method: 'PATCH', body: { is_active: isActive } }),
    reviews: ({ limit = 50, offset = 0 } = {}, opts) => request(`/api/admin/reviews?${query({ limit, offset })}`, opts),
  },
};

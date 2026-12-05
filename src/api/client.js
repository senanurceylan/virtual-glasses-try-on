// Backend API istemcisi.
//
// İstekler aynı kökene (/api) gider; geliştirmede Vite bunları backend'e (127.0.0.1:8000) yönlendirir,
// böylece CORS açmaya gerek kalmaz. Bu modül yalnızca katalog, değerlendirme ve öneri kuralı
// verisi taşır: kamera görüntüsü, yüz noktaları ya da yüz oranları ASLA gönderilmez.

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
};

/** Sunucu hata yanıtından kullanıcıya gösterilecek Türkçe mesajı çıkarır. */
export function errorMessage(status, body) {
  if (status === 422 && Array.isArray(body?.detail)) {
    const field = body.detail.map((d) => d.loc?.[d.loc.length - 1]).find((f) => FIELD_MESSAGES[f]);
    return FIELD_MESSAGES[field] ?? 'Gönderilen bilgiler geçersiz.';
  }
  if (typeof body?.detail === 'string') return body.detail;
  if (status === 429) return 'Çok fazla değerlendirme gönderildi; lütfen biraz sonra tekrar deneyin.';
  if (status >= 500) return 'Sunucu şu anda yanıt veremiyor.';
  return `Beklenmeyen yanıt (${status}).`;
}

async function request(path, { method = 'GET', body, timeout = TIMEOUT_MS, fetchImpl = globalThis.fetch } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  let res;
  try {
    res = await fetchImpl(`${BASE}${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json', Accept: 'application/json' } : { Accept: 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch {
    throw new ApiError('Sunucuya ulaşılamadı.', 0);
  } finally {
    clearTimeout(timer);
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
  if (data === null) throw new ApiError('Sunucudan geçersiz yanıt alındı.', res.status);
  return data;
}

const slugPath = (slug) => `/api/glasses/${encodeURIComponent(slug)}`;

export const api = {
  catalog: (opts) => request('/api/catalog', opts),
  recommendationRules: (opts) => request('/api/recommendation-rules', opts),
  reviews: (slug, { limit = 5, offset = 0, ...opts } = {}) => request(`${slugPath(slug)}/reviews?limit=${limit}&offset=${offset}`, opts),
  postReview: (slug, { rating, comment }, opts) =>
    request(`${slugPath(slug)}/reviews`, { ...opts, method: 'POST', body: { rating, comment: comment?.trim() || null } }),
};

// Aşama 10: backend entegrasyonu (API istemcisi, katalog dönüşümü, veri tabanı kuralları, arayüz).
// Ağ yoktur: fetch sahte (fake) fonksiyonla değiştirilir. Gerçek PostgreSQL testleri backend/tests altında.
import { readFileSync } from 'node:fs';
import { createElement as h } from 'react';
import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { api, ApiError, errorMessage } from '../src/api/client.js';
import { BackendNotice } from '../src/components/BackendNotice.jsx';
import { GlassesCatalog } from '../src/components/GlassesCatalog.jsx';
import { ReviewsPanel } from '../src/components/ReviewsPanel.jsx';
import { catalogFromApi, ratingLabel, ratingsFromApi } from '../src/core/catalogData.js';
import { SHAPES } from '../src/core/faceShape.js';
import { FRAME_STYLES } from '../src/core/frameStyles.js';
import { DEFAULT_RULES, recommendFrames, rulesFromApi } from '../src/core/recommendations.js';
import { GLASSES } from '../src/render/glassesCatalog.js';

const html = (el) => renderToString(el).replace(/<!-- -->/g, '');
const DB_RULES = JSON.parse(readFileSync(new URL('../backend/app/seed/data/recommendation_rules.json', import.meta.url)));

/** GLASSES → /api/catalog yanıtı (backend'in döndürdüğü biçim). */
const apiItem = (g, rating = { average: null, count: 0 }) => ({
  slug: g.id,
  name: g.name,
  description: g.description,
  image_path: g.src,
  modes: g.modes,
  material: g.style.rim.material,
  color: g.style.rim.color,
  rating,
  anchors: g.anchors,
  lens: g.style.lens,
  bridge: g.style.bridge,
  rim: g.style.rim,
  traits: g.style.traits,
  double_bridge: Boolean(g.style.doubleBridge),
  hand_drawn_svg: Boolean(g.style.handDrawnSvg),
});
const API_CATALOG = GLASSES.map((g) => apiItem(g));

describe('katalog dönüşümü (API → GLASSES biçimi)', () => {
  it('altı gözlük 2D/3D alanlarıyla kayıpsız dönüşür', () => {
    expect(catalogFromApi(API_CATALOG)).toEqual(GLASSES);
  });

  it('bozuk kayıtlar atlanır, hiç geçerli kayıt yoksa hata verilir', () => {
    const broken = [{ ...API_CATALOG[0], lens: null }, { ...API_CATALOG[1], slug: '../x' }, API_CATALOG[2]];
    expect(catalogFromApi(broken).map((g) => g.id)).toEqual(['square-tortoise']);
    expect(() => catalogFromApi([{ slug: 'x' }])).toThrow();
    expect(() => catalogFromApi(null)).toThrow();
  });

  it('puan özetleri ve etiketleri', () => {
    const items = [apiItem(GLASSES[0], { average: 4.5, count: 2 }), apiItem(GLASSES[1])];
    const ratings = ratingsFromApi(items);
    expect(ratings).toEqual({ 'classic-black': { average: 4.5, count: 2 }, 'round-gold': { average: null, count: 0 } });
    expect(ratingLabel(ratings['classic-black'])).toBe('★ 4.5 · 2 değerlendirme');
    expect(ratingLabel(ratings['round-gold'])).toBe('Henüz değerlendirme yok');
    expect(ratingLabel(undefined)).toBeNull();
  });
});

describe('öneri kuralları veri tabanından', () => {
  const rules = rulesFromApi(DB_RULES);

  it('veri tabanındaki kurallar yerleşik kurallarla aynı önerileri üretir (tüm yüz şekilleri)', () => {
    expect(rules.map((r) => r.key)).toEqual(['contrast', 'length', 'balance', 'cheek']);
    expect(rules.every((r) => r.source === 'database')).toBe(true);
    for (const shape of Object.values(SHAPES)) {
      expect(recommendFrames(shape.proto, FRAME_STYLES, 6, rules)).toEqual(recommendFrames(shape.proto, FRAME_STYLES, 6));
    }
  });

  it('ağırlık ve metin değişikliği veri tabanından uygulanır', () => {
    const changed = DB_RULES.map((r) => (r.key === 'contrast' ? { ...r, weight: 0, positive_face_reason: 'X' } : r));
    const a = recommendFrames(SHAPES.square.proto, FRAME_STYLES, 6, rulesFromApi(changed));
    const b = recommendFrames(SHAPES.square.proto, FRAME_STYLES, 6);
    expect(a.map((r) => r.score)).not.toEqual(b.map((r) => r.score));
  });

  it('bilinmeyen anahtar ve formül metni çalıştırılmaz; geçerli kural yoksa yerleşik kurallar', () => {
    const evil = [{ ...DB_RULES[0], key: 'hack', frame_term_formula: 'globalThis.pwned = 1' }];
    expect(rulesFromApi(evil)).toBe(DEFAULT_RULES);
    expect(globalThis.pwned).toBeUndefined();
    expect(rulesFromApi(undefined)).toBe(DEFAULT_RULES);
    expect(rulesFromApi([{ ...DB_RULES[0], weight: 'çok' }])).toBe(DEFAULT_RULES);
  });
});

describe('API istemcisi', () => {
  const fake = (status, body, calls = []) => async (url, init) => {
    calls.push({ url, init });
    return { ok: status < 400, status, json: async () => body };
  };

  it('sunucuya ulaşılamazsa status 0 hatası', async () => {
    const down = async () => {
      throw new TypeError('fetch failed');
    };
    await expect(api.catalog({ fetchImpl: down })).rejects.toMatchObject({ name: 'ApiError', status: 0 });
    await expect(api.catalog({ fetchImpl: fake(502, null) })).rejects.toMatchObject({ status: 0 });
  });

  it('değerlendirme yalnızca puan ve yorum gönderir (kimlik/yüz verisi yok)', async () => {
    const calls = [];
    await api.postReview('round-gold', { rating: 4, comment: '  güzel  ', extra: 'x' }, { fetchImpl: fake(201, {}, calls) });
    expect(calls[0].url).toBe('/api/glasses/round-gold/reviews');
    expect(calls[0].init.method).toBe('POST');
    expect(JSON.parse(calls[0].init.body)).toEqual({ rating: 4, comment: 'güzel' });
  });

  it('boş yorum null olarak gönderilir, slug URL için kodlanır', async () => {
    const calls = [];
    await api.postReview('a b', { rating: 5, comment: '   ' }, { fetchImpl: fake(201, {}, calls) });
    expect(calls[0].url).toBe('/api/glasses/a%20b/reviews');
    expect(JSON.parse(calls[0].init.body).comment).toBeNull();
  });

  it('doğrulama hataları anlaşılır Türkçe mesaja çevrilir', async () => {
    const body = { detail: [{ loc: ['body', 'rating'], msg: 'x' }] };
    await expect(api.postReview('x', { rating: 9 }, { fetchImpl: fake(422, body) })).rejects.toThrow('1 ile 5');
    expect(errorMessage(404, { detail: 'Gözlük bulunamadı' })).toBe('Gözlük bulunamadı');
    expect(errorMessage(429, null)).toMatch('Çok fazla');
    expect(errorMessage(503, null)).toMatch('Sunucu');
    expect(new ApiError('m', 0).status).toBe(0);
  });
});

describe('arayüz', () => {
  it('katalog kartlarında ortalama puan ve değerlendirme sayısı', () => {
    const ratings = { 'classic-black': { average: 4.25, count: 4 }, 'round-gold': { average: null, count: 0 } };
    const out = html(h(GlassesCatalog, { recommendations: [], selectedId: 'classic-black', onSelect: () => {}, catalog: GLASSES, ratings }));
    expect(out).toContain('★ 4.3 · 4 değerlendirme');
    expect(out).toContain('Henüz değerlendirme yok');
    expect(out.match(/class="glasses-card[ "]/g)).toHaveLength(30);
  });

  it('backend kapalıyken anlaşılır uyarı; açıkken uyarı yok', () => {
    const off = html(h(BackendNotice, { status: 'offline', onRetry: () => {} }));
    expect(off).toContain('role="alert"');
    expect(off).toContain('Sunucuya bağlanılamadı');
    expect(off).toContain('Kamera ve gözlük deneme normal çalışıyor');
    expect(off).toContain('Tekrar dene');
    expect(html(h(BackendNotice, { status: 'online' }))).toBe('');
    expect(html(h(BackendNotice, { status: 'loading' }))).toBe('');
  });

  it('değerlendirme paneli: giriş yapmış kullanıcıya 1–5 yıldız ve isteğe bağlı yorum formu', () => {
    const user = { id: 1, display_name: 'Ayşe', role: 'user' };
    const out = html(h(ReviewsPanel, { glasses: GLASSES[4], backendStatus: 'online', rating: { average: 4, count: 1 }, onRated: () => {}, user }));
    expect(out).toContain('Değerlendirmeler — Aviator');
    expect(out.match(/type="radio"/g)).toHaveLength(5);
    expect(out).toContain('<textarea');
    expect(out).toContain('maxLength="1000"');
    expect(out).toContain('isteğe bağlı');
    expect(out).toContain('★ 4.0 · 1 değerlendirme');
    expect(out).not.toMatch(/e-posta"|name="email"|type="email"/);
  });

  it('değerlendirme paneli: çevrim dışıyken form yerine bilgi', () => {
    const out = html(h(ReviewsPanel, { glasses: GLASSES[0], backendStatus: 'offline' }));
    expect(out).not.toContain('<textarea');
    expect(out).toContain('Sunucuya bağlanılamadığı');
  });
});

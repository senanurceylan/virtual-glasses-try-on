// Backend'den gelen katalog verisini frontend'in gözlük modeli biçimine çevirir.
// Biçim glassesCatalog.js'deki GLASSES ile birebir aynıdır; böylece 2D yerleştirme (anchors, src)
// ve 3D model (style) değişmeden çalışır. Eksik/bozuk kayıtlar atlanır.

const isNum = (v) => typeof v === 'number' && Number.isFinite(v);
const isPoint = (p) => p && isNum(p.x) && isNum(p.y);

function isValidItem(g) {
  return (
    g &&
    typeof g.slug === 'string' &&
    /^[a-z0-9-]{1,64}$/.test(g.slug) &&
    typeof g.name === 'string' &&
    typeof g.image_path === 'string' &&
    g.image_path.startsWith('/') &&
    isPoint(g.anchors?.right) &&
    isPoint(g.anchors?.left) &&
    ['width', 'height', 'p'].every((k) => isNum(g.lens?.[k])) &&
    isNum(g.bridge) &&
    typeof g.rim?.color === 'string' &&
    ['angularity', 'topWeight', 'bottomWeight'].every((k) => isNum(g.traits?.[k])) &&
    Array.isArray(g.modes)
  );
}

/** API /api/catalog yanıtı → GLASSES biçimi. Geçerli kayıt yoksa hata fırlatır. */
export function catalogFromApi(items) {
  if (!Array.isArray(items)) throw new Error('Katalog yanıtı geçersiz');
  const catalog = items.filter(isValidItem).map((g) => {
    const style = { id: g.slug, name: g.name, description: g.description ?? '', lens: g.lens, bridge: g.bridge, rim: g.rim, traits: g.traits };
    if (g.double_bridge) style.doubleBridge = true;
    if (g.hand_drawn_svg) style.handDrawnSvg = true;
    return { id: g.slug, name: g.name, description: g.description ?? '', src: g.image_path, anchors: g.anchors, style, modes: g.modes };
  });
  if (!catalog.length) throw new Error('Katalogda geçerli gözlük yok');
  return catalog;
}

/** API kataloğundan { slug: { average, count } } puan haritası. */
export function ratingsFromApi(items) {
  const out = {};
  for (const g of Array.isArray(items) ? items : []) {
    if (g?.slug && g.rating && isNum(g.rating.count)) out[g.slug] = { average: g.rating.average ?? null, count: g.rating.count };
  }
  return out;
}

/** "★ 4.5 · 12 değerlendirme" gibi kısa puan metni. */
export function ratingLabel(rating) {
  if (!rating) return null;
  if (!rating.count) return 'Henüz değerlendirme yok';
  return `★ ${rating.average.toFixed(1)} · ${rating.count} değerlendirme`;
}

// ---------------------------------------------------------------- katalog filtreleri
// Kategori, çerçevenin geometrisinden türetilir (ek veri gerekmez; admin panelinden eklenen modeller de
// otomatik sınıflanır). Sıra önemlidir: önce kedi gözü/kelebek, sonra pilot/sportif, sonra çerçevesiz/yarım.

export const FRAME_CATEGORIES = [
  { id: 'round', label: 'Yuvarlak / oval' },
  { id: 'angular', label: 'Köşeli / geometrik' },
  { id: 'cat', label: 'Kedi gözü / kelebek' },
  { id: 'pilot', label: 'Pilot / sportif' },
  { id: 'light', label: 'Çerçevesiz / yarım' },
];

export function frameCategory(style) {
  const lens = style?.lens ?? {};
  const rim = style?.rim ?? {};
  if ((lens.catLift ?? 0) >= 0.25) return 'cat';
  if ((lens.teardrop ?? 0) >= 0.1) return 'pilot';
  if (rim.style === 'half' || rim.style === 'rimless') return 'light';
  if (lens.sides || (style?.traits?.angularity ?? 0) >= 0.45) return 'angular';
  return 'round';
}

/** Kategori ('all' ya da FRAME_CATEGORIES id) ve malzeme ('all' | 'metal' | 'acetate') filtresi. */
export function filterCatalog(items, { category = 'all', material = 'all' } = {}) {
  return items.filter(
    (g) =>
      (category === 'all' || frameCategory(g.style) === category) &&
      (material === 'all' || g.style?.rim?.material === material),
  );
}

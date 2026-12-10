// Admin katalog formu ↔ API gövdesi dönüşümleri (Aşama 11).
//
// Alanlar ve aralıklar backend'deki doğrulamayla (backend/app/schemas.py: LensParams, RimParams,
// TraitParams) aynıdır; burada yalnızca kullanıcıya erken ve anlaşılır uyarı vermek için denetlenir.
// Asıl doğrulama her zaman sunucudadır.

export const NUMBER_FIELDS = [
  // [grup, alan, etiket, min, max, adım, isteğe bağlı mı]
  ['lens', 'width', 'Cam genişliği (cm)', 3.5, 7, 0.1],
  ['lens', 'height', 'Cam yüksekliği (cm)', 2.5, 6, 0.1],
  ['lens', 'p', 'Köşelilik p (2 = elips)', 1.5, 8, 0.1],
  ['lens', 'topFlare', 'Üst genişleme', -0.3, 0.3, 0.01],
  ['lens', 'bottomDrop', 'Alt uzama', 0, 0.5, 0.01],
  ['lens', 'teardrop', 'Damla (aviator)', 0, 0.5, 0.01, true],
  ['lens', 'catLift', 'Cat-eye kalkıklığı', 0, 1, 0.01],
  [null, 'bridge', 'Köprü genişliği (cm)', 1, 2.5, 0.1],
  ['rim', 'width', 'Çerçeve kalınlığı (cm)', 0.05, 0.6, 0.01],
  ['rim', 'depth', 'Çerçeve derinliği (cm)', 0.05, 0.8, 0.01],
  ['traits', 'angularity', 'Öneri: köşelilik (0–1)', 0, 1, 0.05],
  ['traits', 'topWeight', 'Öneri: üst ağırlık (0–1)', 0, 1, 0.05],
  ['traits', 'bottomWeight', 'Öneri: alt ağırlık (0–1)', 0, 1, 0.05],
];

export const fieldKey = (group, name) => (group ? `${group}.${name}` : name);

const SLUG_RE = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const COLOR_RE = /^#[0-9a-fA-F]{6}$/;

/** Boş form. Varsayılan sayılar Wayfarer'a yakın, makul bir başlangıçtır. */
export function emptyForm(imagePath = '') {
  return {
    slug: '',
    name: '',
    description: '',
    image_path: imagePath,
    modes: { '2d': true, '3d': true },
    'lens.width': '5.2',
    'lens.height': '4',
    'lens.p': '2.8',
    'lens.topFlare': '0',
    'lens.bottomDrop': '0',
    'lens.teardrop': '',
    'lens.catLift': '0',
    bridge: '1.8',
    'rim.width': '0.3',
    'rim.depth': '0.4',
    'rim.material': 'acetate',
    'rim.color': '#111113',
    'traits.angularity': '0.5',
    'traits.topWeight': '0',
    'traits.bottomWeight': '0',
    double_bridge: false,
    sort_order: '',
    is_active: true,
  };
}

/**
 * Formda alanı olmayan geometri parametreleri (çokgen cam, çerçeve tipi, şeffaflık, clubmaster kaşı, üst köprü).
 * Formda düzenlenmezler ama düzenlemede kaybolmasınlar diye olduğu gibi geri gönderilirler.
 */
function extraParams(g) {
  const known = { lens: new Set(NUMBER_FIELDS.filter(([gr]) => gr === 'lens').map(([, n]) => n)), rim: new Set(['width', 'depth', 'material', 'color']) };
  const pick = (group) => Object.fromEntries(Object.entries(g[group] ?? {}).filter(([k, v]) => !known[group].has(k) && v !== null && v !== undefined));
  return { lens: pick('lens'), rim: pick('rim') };
}

/** API'deki gözlük (AdminGlasses ya da katalog öğesi) → form durumu. */
export function glassesToForm(g) {
  const form = emptyForm(g.image_path);
  form.slug = g.slug;
  form.name = g.name;
  form.description = g.description;
  form.modes = { '2d': g.modes.includes('2d'), '3d': g.modes.includes('3d') };
  for (const [group, name] of NUMBER_FIELDS) {
    const value = group ? g[group]?.[name] : g[name];
    form[fieldKey(group, name)] = value === undefined || value === null ? '' : String(value);
  }
  form['rim.material'] = g.rim.material;
  form['rim.color'] = g.rim.color;
  form.double_bridge = Boolean(g.double_bridge);
  form.sort_order = g.sort_order === undefined ? '' : String(g.sort_order);
  form.is_active = g.is_active ?? true;
  form.extra = extraParams(g);
  return form;
}

/**
 * Form → API gövdesi. { body } ya da { error } döndürür.
 * create=true: slug dahil tam kayıt; false: slug gönderilmez (değiştirilemez).
 */
export function formToPayload(form, { create }) {
  const name = form.name.trim();
  const description = form.description.trim();
  if (create && !SLUG_RE.test(form.slug)) return { error: 'Kısa ad yalnızca küçük harf, rakam ve tire içerebilir (ör. yesil-yuvarlak).' };
  if (!name) return { error: 'Ad boş olamaz.' };
  if (!description) return { error: 'Açıklama boş olamaz.' };
  if (!form.image_path) return { error: '2D görsel seçin.' };
  const modes = ['2d', '3d'].filter((m) => form.modes[m]);
  if (!modes.length) return { error: 'En az bir mod (2D veya 3D) seçin.' };
  if (!COLOR_RE.test(form['rim.color'])) return { error: 'Renk #rrggbb biçiminde olmalı.' };

  const body = {
    name,
    description,
    image_path: form.image_path,
    modes,
    lens: {},
    rim: { material: form['rim.material'], color: form['rim.color'] },
    traits: {},
    double_bridge: Boolean(form.double_bridge),
    is_active: Boolean(form.is_active),
  };
  for (const [group, field, label, min, max, , optional] of NUMBER_FIELDS) {
    const raw = String(form[fieldKey(group, field)] ?? '').trim().replace(',', '.');
    if (raw === '' && optional) continue;
    const value = Number(raw);
    if (raw === '' || !Number.isFinite(value) || value < min || value > max) {
      return { error: `${label}: ${min} ile ${max} arasında bir sayı girin.` };
    }
    if (group) body[group][field] = value;
    else body[field] = value;
  }
  Object.assign(body.lens, form.extra?.lens);
  Object.assign(body.rim, form.extra?.rim);
  const order = String(form.sort_order ?? '').trim();
  if (order !== '') {
    const n = Number(order);
    if (!Number.isInteger(n) || n < 0 || n > 10000) return { error: 'Sıra 0–10000 arasında bir tam sayı olmalı.' };
    body.sort_order = n;
  }
  if (create) body.slug = form.slug;
  return { body };
}

/** Slug önerisi: "Yeşil Yuvarlak" → "yesil-yuvarlak". */
export function slugify(text) {
  const map = { ç: 'c', ğ: 'g', ı: 'i', İ: 'i', ö: 'o', ş: 's', ü: 'u' };
  return text
    .toLocaleLowerCase('tr-TR')
    .replace(/[çğıİöşü]/g, (c) => map[c] ?? c)
    .normalize('NFKD')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 64);
}

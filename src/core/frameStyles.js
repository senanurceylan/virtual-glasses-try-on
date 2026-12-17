// Çerçeve modelleri: tek bir parametrik tanımdan hem 2D PNG (scripts/build-glasses.mjs)
// hem 3D model (render/three/glassesModel3D.js) üretilir. Böylece önerilen her model
// iki modda da denenebilir ve iki görünüm aynı ölçülere sahiptir.
//
// Birim: santimetre. Eksenler 3D modelle aynı: x → kişinin soluna, y → yukarı.
// Cam hattı "dış taraf = +x" olacak şekilde tanımlanır; kişinin sağ camı (−x tarafı)
// için aynalanır (cat-eye gibi simetrik olmayan şekiller için gerekli).
//
// Cam hattı = süperelips |x/a|^p + |y/b|^p = 1 ve üç değiştirici:
//   p          : 2 → elips (yuvarlak), büyüdükçe köşeli (kare/dikdörtgen)
//   topFlare   : üst kenar daha geniş (+) ya da alt kenar daha geniş (−, aviator damla)
//   bottomDrop : alt yarıyı aşağı uzatır (aviator)
//   teardrop   : alt yarıyı dışa kaydırır → buruna doğru daralan damla (aviator)
//   catLift    : dış üst köşeyi yukarı kaldırır (cat-eye)
//   sides      : (isteğe bağlı) süperelips yerine n kenarlı çokgen cam (6 altıgen, 8 sekizgen); üst kenar düz
//   polyRotation : (isteğe bağlı, derece) çokgeni döndürür → camın iç ve dış yarısı farklı (asimetrik geometrik)
//   polyRound  : (isteğe bağlı, 0–1) çokgen köşelerini yuvarlatır (varsayılan 0.12)
//   topBridge  : (isteğe bağlı) çift köprüde üst köprünün yüksekliği, cam yüksekliği oranı (varsayılan 0.32)
//
// Çerçeve (rim) seçenekleri — hepsi isteğe bağlı, yoksa eski davranış (tam çerçeve, opak):
//   style      : 'full' | 'half' (yalnızca üst yarı + alt misina) | 'rimless' (çerçevesiz, yalnızca cam kenarı)
//                | 'browline' (clubmaster: ince metal çerçeve + üstte kalın asetat kaş)
//   opacity    : asetatın opaklığı (şeffaf asetat için < 1)
//   browWidth, browColor : browline kaşının kalınlığı (cm) ve rengi
//
// Öneri için kullanılan nitelikler (0–1):
//   angularity : köşelilik (p'den), depth : cam yüksekliği / genişliği,
//   topWeight  : görsel ağırlığın üstte olması, bottomWeight : altta olması

export const FRAME_STYLES = [
  {
    id: 'classic-black',
    name: 'Wayfarer',
    description: 'Siyah asetat, üst kenarı belirgin klasik çerçeve',
    lens: { width: 5.2, height: 4.0, p: 2.8, topFlare: 0.07, bottomDrop: 0, catLift: 0 },
    bridge: 1.8,
    rim: { width: 0.32, depth: 0.45, material: 'acetate', color: '#111113' },
    traits: { angularity: 0.7, topWeight: 0.5, bottomWeight: 0 },
    handDrawnSvg: true, // assets/glasses/classic-black.svg elle çizildi
  },
  {
    id: 'round-gold',
    name: 'Yuvarlak',
    description: 'İnce altın metal, tam yuvarlak camlar',
    lens: { width: 5.0, height: 4.8, p: 2.0, topFlare: 0, bottomDrop: 0, catLift: 0 },
    bridge: 1.9,
    rim: { width: 0.12, depth: 0.16, material: 'metal', color: '#c9a45c' },
    traits: { angularity: 0, topWeight: 0, bottomWeight: 0 },
  },
  {
    id: 'square-tortoise',
    name: 'Kare',
    description: 'Kalın kahverengi asetat, köşeli kare camlar',
    lens: { width: 5.0, height: 4.5, p: 4.5, topFlare: 0.02, bottomDrop: 0, catLift: 0 },
    bridge: 1.9,
    rim: { width: 0.34, depth: 0.45, material: 'acetate', color: '#4a2b17' },
    traits: { angularity: 1, topWeight: 0.15, bottomWeight: 0 },
  },
  {
    id: 'rectangle-navy',
    name: 'Dikdörtgen',
    description: 'İnce lacivert asetat, yatay dar camlar',
    lens: { width: 5.4, height: 3.3, p: 5.0, topFlare: 0, bottomDrop: 0, catLift: 0 },
    bridge: 1.7,
    rim: { width: 0.24, depth: 0.38, material: 'acetate', color: '#1d2a44' },
    traits: { angularity: 0.95, topWeight: 0, bottomWeight: 0 },
  },
  {
    id: 'aviator-silver',
    name: 'Aviator',
    description: 'Gümüş metal, aşağı doğru genişleyen damla camlar',
    lens: { width: 5.2, height: 4.6, p: 2.6, topFlare: -0.02, bottomDrop: 0.1, teardrop: 0.18, catLift: 0, topBridge: 0.17 },
    bridge: 1.5,
    rim: { width: 0.11, depth: 0.15, material: 'metal', color: '#b9bdc4' },
    traits: { angularity: 0.2, topWeight: 0, bottomWeight: 1 },
    doubleBridge: true,
  },
  {
    id: 'cat-eye-burgundy',
    name: 'Cat-eye',
    description: 'Bordo asetat, dış üst köşesi kalkık çerçeve',
    lens: { width: 5.4, height: 3.7, p: 2.8, topFlare: 0.12, bottomDrop: 0, catLift: 0.55 },
    bridge: 1.6,
    rim: { width: 0.3, depth: 0.42, material: 'acetate', color: '#5c1a2b' },
    traits: { angularity: 0.45, topWeight: 1, bottomWeight: 0 },
  },
  {
    id: 'oval-silver',
    name: 'Oval',
    description: 'İnce gümüş metal, yumuşak hatlı yatay oval camlar',
    lens: { width: 5.3, height: 3.9, p: 2.0, topFlare: 0, bottomDrop: 0, catLift: 0 },
    bridge: 1.8,
    rim: { width: 0.11, depth: 0.15, material: 'metal', color: '#aeb4bc' },
    traits: { angularity: 0.05, topWeight: 0, bottomWeight: 0 },
  },
  {
    id: 'oversized-black',
    name: 'Büyük Kare',
    description: 'Kalın siyah asetat, iri ve hafif yuvarlatılmış kare camlar',
    lens: { width: 5.3, height: 4.8, p: 3.6, topFlare: 0.03, bottomDrop: 0, catLift: 0 },
    bridge: 1.7,
    rim: { width: 0.36, depth: 0.48, material: 'acetate', color: '#16161a' },
    traits: { angularity: 0.85, topWeight: 0.3, bottomWeight: 0 },
  },
  {
    id: 'panto-honey',
    name: 'Panto',
    description: 'Bal rengi asetat, üstü düzleşen yuvarlak (panto) camlar',
    lens: { width: 5.0, height: 4.6, p: 2.4, topFlare: 0.08, bottomDrop: 0, catLift: 0 },
    bridge: 1.9,
    rim: { width: 0.28, depth: 0.4, material: 'acetate', color: '#a86f32' },
    traits: { angularity: 0.25, topWeight: 0.35, bottomWeight: 0 },
  },
  {
    id: 'slim-rectangle-black',
    name: 'İnce Dikdörtgen',
    description: 'Mat siyah ince metal, dar dikdörtgen camlar',
    lens: { width: 5.4, height: 3.0, p: 4.0, topFlare: 0, bottomDrop: 0, catLift: 0 },
    bridge: 1.8,
    rim: { width: 0.1, depth: 0.14, material: 'metal', color: '#2b2d31' },
    traits: { angularity: 0.85, topWeight: 0, bottomWeight: 0 },
  },
  {
    id: 'cat-eye-black',
    name: 'Kedi Gözü',
    description: 'Siyah asetat, dış köşesi hafifçe kalkık sade kedi gözü',
    lens: { width: 5.3, height: 3.8, p: 2.8, topFlare: 0.08, bottomDrop: 0, catLift: 0.3 },
    bridge: 1.7,
    rim: { width: 0.28, depth: 0.4, material: 'acetate', color: '#121214' },
    traits: { angularity: 0.4, topWeight: 0.75, bottomWeight: 0 },
  },
  {
    id: 'round-tortoise',
    name: 'Yuvarlak Kemik',
    description: 'Kahverengi kemik desenli asetat, yuvarlak camlar',
    lens: { width: 4.9, height: 4.6, p: 2.1, topFlare: 0, bottomDrop: 0, catLift: 0 },
    bridge: 1.9,
    rim: { width: 0.3, depth: 0.42, material: 'acetate', color: '#4a2b17' },
    traits: { angularity: 0.05, topWeight: 0.1, bottomWeight: 0 },
  },
  // ---- Genişletilmiş katalog (30 model): farklı cam geometrileri ve çerçeve tipleri
  {
    id: 'aviator-gold',
    name: 'Pilot Altın',
    description: 'Altın metal, iri damla camlı çift köprülü klasik pilot gözlüğü',
    lens: { width: 5.5, height: 4.6, p: 2.4, topFlare: -0.04, bottomDrop: 0.14, teardrop: 0.26, catLift: 0, topBridge: 0.17 },
    bridge: 1.5,
    rim: { width: 0.1, depth: 0.14, material: 'metal', color: '#c8a24f' },
    traits: { angularity: 0.15, topWeight: 0, bottomWeight: 1 },
    doubleBridge: true,
  },
  {
    id: 'wayfarer-tortoise',
    name: 'Wayfarer Havana',
    description: 'Havana desenli asetat, belirgin trapez hatlı küçük wayfarer',
    lens: { width: 4.9, height: 3.7, p: 3.4, topFlare: 0.14, bottomDrop: 0, catLift: 0.08 },
    bridge: 1.9,
    rim: { width: 0.3, depth: 0.42, material: 'acetate', color: '#5a3420' },
    traits: { angularity: 0.75, topWeight: 0.6, bottomWeight: 0 },
  },
  {
    id: 'clubmaster-black',
    name: 'Clubmaster',
    description: 'Siyah asetat kaş, altın ince metal alt çerçeve (browline)',
    lens: { width: 5.1, height: 3.9, p: 2.7, topFlare: 0.06, bottomDrop: 0, catLift: 0 },
    bridge: 1.8,
    rim: { width: 0.09, depth: 0.14, material: 'metal', color: '#c9a45c', style: 'browline', browWidth: 0.42, browColor: '#141416' },
    traits: { angularity: 0.5, topWeight: 0.9, bottomWeight: 0 },
  },
  {
    id: 'hexagon-gold',
    name: 'Altıgen',
    description: 'İnce altın metal, düz üst kenarlı altıgen camlar',
    lens: { width: 5.1, height: 4.3, p: 4, topFlare: 0, bottomDrop: 0, catLift: 0, sides: 6, polyRound: 0.1 },
    bridge: 1.8,
    rim: { width: 0.1, depth: 0.14, material: 'metal', color: '#d0ab5e' },
    traits: { angularity: 0.7, topWeight: 0.1, bottomWeight: 0 },
  },
  {
    id: 'octagon-silver',
    name: 'Sekizgen',
    description: 'Gümüş metal, köşeleri kırık sekizgen camlar',
    lens: { width: 5.0, height: 4.3, p: 4, topFlare: 0, bottomDrop: 0, catLift: 0, sides: 8, polyRound: 0.08 },
    bridge: 1.8,
    rim: { width: 0.11, depth: 0.15, material: 'metal', color: '#b4b9c1' },
    traits: { angularity: 0.6, topWeight: 0, bottomWeight: 0 },
  },
  {
    id: 'rimless-titanium',
    name: 'Çerçevesiz',
    description: 'Çerçevesiz, titanyum köprü ve saplı yumuşak dikdörtgen camlar',
    lens: { width: 5.2, height: 3.6, p: 3.2, topFlare: 0.02, bottomDrop: 0, catLift: 0 },
    bridge: 1.9,
    rim: { width: 0.06, depth: 0.1, material: 'metal', color: '#a9aeb6', style: 'rimless' },
    traits: { angularity: 0.5, topWeight: 0, bottomWeight: 0 },
  },
  {
    id: 'half-rim-navy',
    name: 'Yarım Çerçeve',
    description: 'Lacivert üst çerçeve, alttan misinalı yarım çerçeve',
    lens: { width: 5.4, height: 3.5, p: 3.8, topFlare: 0.03, bottomDrop: 0, catLift: 0 },
    bridge: 1.8,
    rim: { width: 0.24, depth: 0.32, material: 'acetate', color: '#24324f', style: 'half' },
    traits: { angularity: 0.75, topWeight: 0.7, bottomWeight: 0 },
  },
  {
    id: 'oversize-round-blush',
    name: 'Oversize Yuvarlak',
    description: 'Pudra pembe asetat, iri yuvarlak camlı oversize çerçeve',
    lens: { width: 5.6, height: 4.4, p: 2.3, topFlare: 0.04, bottomDrop: 0, catLift: 0 },
    bridge: 1.5,
    rim: { width: 0.24, depth: 0.4, material: 'acetate', color: '#d9a6a8' },
    traits: { angularity: 0.1, topWeight: 0.2, bottomWeight: 0 },
  },
  {
    id: 'retro-round-black',
    name: 'Retro Yuvarlak',
    description: 'Kalın siyah asetat, küçük tam yuvarlak camlar, geniş köprü',
    lens: { width: 4.6, height: 4.1, p: 2.0, topFlare: 0, bottomDrop: 0, catLift: 0 },
    bridge: 2.2,
    rim: { width: 0.38, depth: 0.5, material: 'acetate', color: '#141416' },
    traits: { angularity: 0, topWeight: 0.15, bottomWeight: 0 },
  },
  {
    id: 'geometric-rose',
    name: 'Geometrik Asimetrik',
    description: 'Rose gold metal, döndürülmüş altıgenden asimetrik geometrik camlar',
    lens: { width: 5.0, height: 4.3, p: 4, topFlare: 0, bottomDrop: 0, catLift: 0, sides: 6, polyRotation: 16, polyRound: 0.06 },
    bridge: 1.8,
    rim: { width: 0.1, depth: 0.14, material: 'metal', color: '#c99383' },
    traits: { angularity: 0.75, topWeight: 0.3, bottomWeight: 0 },
  },
  {
    id: 'clear-crystal',
    name: 'Şeffaf Kristal',
    description: 'Şeffaf asetat, yumuşak köşeli kare camlar',
    lens: { width: 5.2, height: 4.3, p: 3.0, topFlare: 0.04, bottomDrop: 0, catLift: 0 },
    bridge: 1.8,
    rim: { width: 0.32, depth: 0.44, material: 'acetate', color: '#b9c8d4', opacity: 0.6 },
    traits: { angularity: 0.6, topWeight: 0.25, bottomWeight: 0 },
  },
  {
    id: 'thin-gold-square',
    name: 'İnce Altın Kare',
    description: 'Çok ince altın metal, yuvarlatılmış kare camlar',
    lens: { width: 5.0, height: 4.3, p: 3.4, topFlare: 0, bottomDrop: 0, catLift: 0 },
    bridge: 1.8,
    rim: { width: 0.08, depth: 0.12, material: 'metal', color: '#d4b26a' },
    traits: { angularity: 0.7, topWeight: 0, bottomWeight: 0 },
  },
  {
    id: 'thick-retro-burgundy',
    name: 'Kalın Retro',
    description: 'Kalın bordo asetat, üst kenarı güçlü retro dikdörtgen',
    lens: { width: 5.0, height: 3.9, p: 3.6, topFlare: 0.1, bottomDrop: 0, catLift: 0 },
    bridge: 1.8,
    rim: { width: 0.48, depth: 0.55, material: 'acetate', color: '#6b1f2e' },
    traits: { angularity: 0.85, topWeight: 0.65, bottomWeight: 0 },
  },
  {
    id: 'butterfly-lilac',
    name: 'Kelebek',
    description: 'Lila asetat, dışa doğru açılan iri kelebek camlar',
    lens: { width: 5.6, height: 4.3, p: 2.5, topFlare: 0.14, bottomDrop: 0.04, teardrop: 0.16, catLift: 0.42 },
    bridge: 1.5,
    rim: { width: 0.26, depth: 0.38, material: 'acetate', color: '#a993c4' },
    traits: { angularity: 0.3, topWeight: 0.8, bottomWeight: 0.35 },
  },
  {
    id: 'modern-cat-eye-mint',
    name: 'Modern Kedi Gözü',
    description: 'Mint asetat, keskin kalkık köşeli ince kedi gözü',
    lens: { width: 5.3, height: 3.4, p: 3.2, topFlare: 0.18, bottomDrop: 0, catLift: 0.8 },
    bridge: 1.6,
    rim: { width: 0.26, depth: 0.38, material: 'acetate', color: '#8fbfab' },
    traits: { angularity: 0.55, topWeight: 1, bottomWeight: 0 },
  },
  {
    id: 'double-bridge-silver',
    name: 'Çift Köprü Kare',
    description: 'Gümüş metal, çift köprülü yumuşak kare camlar',
    lens: { width: 5.3, height: 4.3, p: 3.3, topFlare: 0.02, bottomDrop: 0, catLift: 0, topBridge: 0.17 },
    bridge: 1.6,
    rim: { width: 0.12, depth: 0.16, material: 'metal', color: '#bfc3c9' },
    traits: { angularity: 0.65, topWeight: 0.3, bottomWeight: 0 },
    doubleBridge: true,
  },
  {
    id: 'sport-graphite',
    name: 'Sportif',
    description: 'Grafit yarım çerçeve, geniş ve yana doğru incelen sportif camlar',
    lens: { width: 5.8, height: 3.7, p: 3.0, topFlare: 0.12, bottomDrop: 0.06, teardrop: 0.12, catLift: 0 },
    bridge: 1.3,
    rim: { width: 0.3, depth: 0.42, material: 'acetate', color: '#2e3640', style: 'half' },
    traits: { angularity: 0.55, topWeight: 0.6, bottomWeight: 0.3 },
  },
  {
    id: 'titanium-minimal',
    name: 'Minimalist Titanyum',
    description: 'Füme titanyum tarzı ultra ince çerçeve, küçük yumuşak camlar',
    lens: { width: 5.0, height: 3.9, p: 2.6, topFlare: 0, bottomDrop: 0, catLift: 0 },
    bridge: 2.0,
    rim: { width: 0.07, depth: 0.1, material: 'metal', color: '#6f757d' },
    traits: { angularity: 0.25, topWeight: 0, bottomWeight: 0 },
  },
];

export const DEFAULT_FRAME_ID = 'classic-black';

export function frameStyle(id) {
  return FRAME_STYLES.find((s) => s.id === id) ?? FRAME_STYLES[0];
}

/** Cam derinliği (yükseklik / genişlik): derin camlar yüzü kısaltır, sığ camlar uzatır. */
export const lensDepth = (style) => style.lens.height / style.lens.width;

/**
 * Cam hattı (dış taraf +x), saat yönü tersine, merkez (0, 0).
 * @returns {{x:number, y:number}[]}
 */
export function lensPoints(style, segments = 72) {
  const { width, height, p, topFlare = 0, bottomDrop = 0, teardrop = 0, catLift = 0 } = style.lens;
  const a = width / 2;
  const b = height / 2;
  const poly = style.lens.sides ? polygonBase(style.lens, segments) : null;
  const pts = [];
  for (let i = 0; i < segments; i++) {
    const t = (i / segments) * Math.PI * 2;
    const c = Math.cos(t);
    const s = Math.sin(t);
    let y = poly ? b * poly[i].y : b * Math.sign(s) * Math.abs(s) ** (2 / p);
    let x = (poly ? a * poly[i].x : a * Math.sign(c) * Math.abs(c) ** (2 / p)) * (1 + topFlare * (y / b));
    if (y < 0) {
      y *= 1 + bottomDrop;
      x += teardrop * a * (y / b) ** 2;
    }
    if (catLift && y > 0) y += catLift * b * Math.max(0, (x / a + 1) / 2) ** 2.5 * (y / b);
    pts.push({ x, y });
  }
  // Yükseklik tanımdaki değere eşit kalsın diye y'yi yeniden ölçekle (değiştiriciler uzatmış olabilir).
  const ys = pts.map((q) => q.y);
  const k = height / (Math.max(...ys) - Math.min(...ys));
  const mid = (Math.max(...ys) + Math.min(...ys)) / 2;
  return pts.map((q) => ({ x: q.x, y: (q.y - mid) * k }));
}

/**
 * Birim çokgen cam hattı: x ve y en büyük mutlak değeri 1 olacak şekilde ölçeklenir. Üst kenar düzdür
 * (kenar ortası 90°'de); polyRotation derece kadar döndürülür, polyRound köşeleri daireye doğru yumuşatır.
 */
function polygonBase({ sides, polyRotation = 0, polyRound = 0.12 }, segments) {
  const n = Math.max(3, Math.round(sides));
  const step = (2 * Math.PI) / n;
  const inR = Math.cos(Math.PI / n);
  const rot = (polyRotation * Math.PI) / 180;
  const raw = [];
  for (let i = 0; i < segments; i++) {
    const t = (i / segments) * Math.PI * 2;
    let d = (t - Math.PI / 2 - rot + Math.PI / n) % step;
    if (d < 0) d += step;
    d -= Math.PI / n;
    const r = (1 - polyRound) * (inR / Math.cos(d)) + polyRound * (1 + inR) / 2;
    raw.push({ x: r * Math.cos(t), y: r * Math.sin(t) });
  }
  const mx = Math.max(...raw.map((q) => Math.abs(q.x)));
  const my = Math.max(...raw.map((q) => Math.abs(q.y)));
  return raw.map((q) => ({ x: q.x / mx, y: q.y / my }));
}

/** Çerçeve tipi: 'full' (varsayılan), 'half', 'rimless', 'browline'. */
export const rimStyle = (style) => style.rim.style ?? 'full';

/**
 * Kapalı cam hattının üst yayı (y > eşik), açık ve sıralı bir çoklu çizgi olarak.
 * Yarım çerçeve ve clubmaster kaşı için 2D ve 3D'de aynı yay kullanılır.
 */
export function upperArc(points, threshold) {
  const n = points.length;
  const inArc = points.map((q) => q.y > threshold);
  const start = inArc.findIndex((v, i) => v && !inArc[(i - 1 + n) % n]);
  if (start < 0) return points.slice();
  const out = [];
  for (let k = 0; k < n && inArc[(start + k) % n]; k++) out.push(points[(start + k) % n]);
  return out;
}

/** Bir camın üst yayı: cam merkezinin biraz altından başlar (yarım çerçeve ve kaş için). */
export function lensUpperArc(style, side, segments = 144) {
  const { centerY } = frameLayout(style);
  return upperArc(placedLens(style, side, segments), centerY - style.lens.height * 0.08);
}

/**
 * Kişinin sağ (side = −1) ya da sol (side = +1) camının hattı, gözlük koordinatlarında.
 * Sağ cam aynalanır, sıralama ters çevrilerek saat yönü tersi korunur.
 */
export function placedLens(style, side, segments) {
  const centerX = (style.lens.width + style.bridge) / 2;
  const centerY = -0.2;
  const pts = lensPoints(style, segments).map((q) => ({ x: side * q.x + side * centerX, y: q.y + centerY }));
  return side < 0 ? pts.reverse() : pts;
}

/** Sol camın (side = +1) y yüksekliğindeki iç (burun tarafı) ve dış kenar x değerleri. */
export function lensEdgesAt(style, y) {
  const pts = placedLens(style, 1, 144);
  const xs = [];
  pts.forEach((p, i) => {
    const q = pts[(i + 1) % pts.length];
    if ((p.y - y) * (q.y - y) <= 0 && p.y !== q.y) xs.push(p.x + ((y - p.y) / (q.y - p.y)) * (q.x - p.x));
  });
  return { inner: Math.min(...xs), outer: Math.max(...xs) };
}

/** Cam merkezleri, menteşe ve köprü konumları (cm). Köprü ve menteşe çerçevenin kenarına oturur. */
export function frameLayout(style) {
  const centerX = (style.lens.width + style.bridge) / 2;
  const centerY = -0.2; // göz bebeği camın biraz üstünde
  const hingeY = centerY + style.lens.height * 0.3;
  const bridgeY = centerY + style.lens.height * 0.25;
  return { centerX, centerY, hingeY, bridgeY };
}

/** Köprü uçlarının x'i, menteşenin x'i ve toplam genişlik (çerçeve kenarları dahil). */
export function frameAttachments(style) {
  const { hingeY, bridgeY } = frameLayout(style);
  const pts = placedLens(style, 1, 144);
  const outerX = Math.max(...pts.map((p) => p.x)) + style.rim.width;
  return {
    bridgeX: lensEdgesAt(style, bridgeY).inner - style.rim.width * 0.3,
    hingeX: lensEdgesAt(style, hingeY).outer + style.rim.width * 0.3,
    outerX,
    totalWidth: 2 * outerX,
  };
}

/**
 * Çift köprüde üst köprünün yüksekliği ve uç noktası. topBridge tanımlı değilse eski davranış
 * (yükseklik 0.32 × cam yüksekliği, uçlar ana köprüyle aynı x'te) korunur; tanımlıysa uçlar o
 * yükseklikteki cam iç kenarına uzanır.
 */
export function topBridgeLayout(style) {
  const { bridgeY } = frameLayout(style);
  const y = bridgeY + style.lens.height * (style.lens.topBridge ?? 0.32);
  const half =
    style.lens.topBridge === undefined ? frameAttachments(style).bridgeX : lensEdgesAt(style, y).inner - style.rim.width * 0.3;
  return { y, half };
}

/** Kapalı çokgeni dışa doğru `d` kadar kaydırır (saat yönü tersi çokgen; komşu kenar normali boyunca). */
export function offsetPoints(points, d) {
  const n = points.length;
  return points.map((p, i) => {
    const prev = points[(i - 1 + n) % n];
    const next = points[(i + 1) % n];
    const tx = next.x - prev.x;
    const ty = next.y - prev.y;
    const len = Math.hypot(tx, ty) || 1;
    return { x: p.x + (ty / len) * d, y: p.y - (tx / len) * d };
  });
}

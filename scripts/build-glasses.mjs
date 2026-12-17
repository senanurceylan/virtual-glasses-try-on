// Gözlük görselleri:
//   1) core/frameStyles.js'teki parametrik modellerden SVG üretir (elle çizilmiş olanlar hariç)
//      → assets/glasses/<id>.svg
//   2) Tüm SVG'leri şeffaf arka planlı PNG'ye çevirir → public/glasses/<id>.png
// Kullanım: npm run glasses
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Resvg } from '@resvg/resvg-js';
import {
  FRAME_STYLES,
  frameAttachments,
  frameLayout,
  lensUpperArc,
  offsetPoints,
  placedLens,
  rimStyle,
  topBridgeLayout,
} from '../src/core/frameStyles.js';
import { ANCHORS, IMAGE_SIZE } from '../src/render/glassesCatalog.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const srcDir = join(root, 'assets', 'glasses');
const outDir = join(root, 'public', 'glasses');
mkdirSync(outDir, { recursive: true });

// SVG çizim koordinatlarında göz bebekleri (330, 200) ve (870, 200); viewBox yukarıdan TOP px genişletilir,
// PNG'de göz noktaları glassesCatalog.js'teki ANCHORS'a (y = 200 + TOP) denk gelir.
// aradaki 540 px = 6.3 cm → 1 cm = 85.71 px. Gözlük koordinatından (cm, y yukarı) görsele:
const PX = 540 / 6.3;
const TOP = ANCHORS.right.y - 200;
const X = (x) => 600 + x * PX;
const Y = (y) => 200 - y * PX;
const f = (v) => v.toFixed(1);
const pathOf = (pts) => `M ${pts.map((p) => `${f(X(p.x))} ${f(Y(p.y))}`).join(' L ')} Z`;
const openPathOf = (pts) => `M ${pts.map((p) => `${f(X(p.x))} ${f(Y(p.y))}`).join(' L ')}`;

/** Rengi açar (k > 0) ya da koyulaştırır (k < 0). */
function shade(hex, k) {
  const n = parseInt(hex.slice(1), 16);
  const ch = [16, 8, 0].map((s) => (n >> s) & 255).map((c) => Math.round(k > 0 ? c + (255 - c) * k : c * (1 + k)));
  return `#${ch.map((c) => c.toString(16).padStart(2, '0')).join('')}`;
}

function styleSvg(style) {
  const { bridgeY, hingeY } = frameLayout(style);
  const { bridgeX, hingeX } = frameAttachments(style);
  const metal = style.rim.material === 'metal';
  const color = style.rim.color;
  const rimPx = style.rim.width * PX;
  const lenses = [-1, 1].map((side) => placedLens(style, side, 144));
  const rims = lenses.map((pts) => offsetPoints(pts, style.rim.width / 2));
  const tortoise = style.id.includes('tortoise');
  const kind = rimStyle(style);
  // Şeffaf asetat: çerçeve çizgilerinin opaklığı (yalnızca tanımlıysa yazılır; eski modeller değişmez)
  const op = style.rim.opacity !== undefined ? ` stroke-opacity="${style.rim.opacity}"` : '';
  const brow = kind === 'browline';
  const browPx = (style.rim.browWidth ?? 0.4) * PX;
  const browColor = style.rim.browColor ?? '#141416';

  const half = bridgeX;
  const bridge = (y, rise, h = half) =>
    `M ${f(X(-h))} ${f(Y(y))} Q ${f(X(0))} ${f(Y(y + rise * 2))} ${f(X(h))} ${f(Y(y))}`;
  const bridgeWidth = (metal ? 0.14 : 0.36) * PX;

  const hinge = (side) => {
    const x0 = X(side * (hingeX - 0.15));
    const w = (metal ? 0.3 : 0.55) * PX * side;
    const h = (metal ? 0.22 : 0.5) * PX;
    return `<path d="M ${f(x0)} ${f(Y(hingeY) - h / 2)} L ${f(x0 + w)} ${f(Y(hingeY) - h / 3)} L ${f(x0 + w)} ${f(Y(hingeY) + h / 3)} L ${f(x0)} ${f(Y(hingeY) + h / 2)} Z" fill="url(#${brow ? 'brow' : 'frame'})"${op.replace('stroke-', 'fill-')}/>`;
  };
  const pads = metal || kind === 'rimless'
    ? [-1, 1]
        .map(
          (s) => `<path d="M ${f(X(s * half * 0.9))} ${f(Y(bridgeY - 0.1))} Q ${f(X(s * 0.75))} ${f(Y(-0.3))} ${f(X(s * 0.9))} ${f(Y(-0.55))}" fill="none" stroke="url(#frame)" stroke-width="5"/>
    <ellipse cx="${f(X(s * 0.9))}" cy="${f(Y(-0.6))}" rx="10" ry="24" transform="rotate(${-s * 18} ${f(X(s * 0.9))} ${f(Y(-0.6))})" fill="#ffffff" fill-opacity="0.2" stroke="#dcdcdc" stroke-opacity="0.5" stroke-width="2"/>`,
        )
        .join('\n    ')
    : '';

  // Tam çerçeve (eski modellerin çizimi birebir korunur) — browline'da ince metal çerçeve + kaş
  function fullRim() {
    const highlight = rims
      .map((pts) => `<path d="${pathOf(pts.filter((p) => p.y > frameLayout(style).centerY + style.lens.height * 0.3))}" fill="none" stroke="#ffffff" stroke-opacity="${metal ? 0.45 : 0.18}" stroke-width="${metal ? 2 : 4}" stroke-linecap="round"/>`.replace(' Z"', '"'))
      .join('\n  ');
    const browArcs = brow
      ? `
  ${[-1, 1].map((side) => `<path d="${openPathOf(offsetPoints(lensUpperArc(style, side), style.rim.width).filter((_, i, a) => i > 1 && i < a.length - 2))}" fill="none" stroke="url(#brow)" stroke-width="${f(browPx)}" stroke-linecap="round" stroke-linejoin="round"/>`).join('\n  ')}
  ${[-1, 1].map((side) => `<path d="${openPathOf(offsetPoints(lensUpperArc(style, side), style.rim.width + (style.rim.browWidth ?? 0.4) * 0.3).filter((_, i, a) => i > 3 && i < a.length - 4))}" fill="none" stroke="#ffffff" stroke-opacity="0.16" stroke-width="3" stroke-linecap="round"/>`).join('\n  ')}`
      : '';
    return `${rims.map((pts) => `<path d="${pathOf(pts)}" fill="none" stroke="url(#frame)" stroke-width="${f(rimPx)}" stroke-linejoin="round"${op}/>`).join('\n  ')}${
      tortoise
        ? `
  ${rims.map((pts) => `<path d="${pathOf(pts)}" fill="none" stroke="url(#spots)" stroke-width="${f(rimPx)}" stroke-linejoin="round"/>`).join('\n  ')}`
        : ''
    }${browArcs}
  ${highlight}`;
  }

  // Yarım çerçeve: kalın üst yay + camı alttan saran ince misina
  function halfRim() {
    const arcs = [-1, 1].map((side) => offsetPoints(lensUpperArc(style, side), style.rim.width / 2));
    return `${lenses.map((pts) => `<path d="${pathOf(pts)}" fill="none" stroke="#9aa5b1" stroke-opacity="0.85" stroke-width="2"/>`).join('\n  ')}
  ${arcs.map((pts) => `<path d="${openPathOf(pts)}" fill="none" stroke="url(#frame)" stroke-width="${f(rimPx)}" stroke-linecap="round" stroke-linejoin="round"${op}/>`).join('\n  ')}
  ${arcs.map((pts) => `<path d="${openPathOf(pts.filter((_, i, a) => i > 2 && i < a.length - 3))}" fill="none" stroke="#ffffff" stroke-opacity="${metal ? 0.45 : 0.18}" stroke-width="${metal ? 2 : 3}" stroke-linecap="round"/>`).join('\n  ')}`;
  }

  // Çerçevesiz: yalnızca cilalı cam kenarı ve üstte hafif parlama
  function rimlessEdge() {
    return `${lenses.map((pts) => `<path d="${pathOf(pts)}" fill="none" stroke="#a9b6c3" stroke-opacity="0.95" stroke-width="3.2"/>`).join('\n  ')}
  ${lenses.map((pts) => `<path d="${pathOf(offsetPoints(pts, -0.06))}" fill="none" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1.6"/>`).join('\n  ')}`;
  }

  return `<?xml version="1.0" encoding="UTF-8"?>
<!--
  ${style.name}: ${style.description}
  Bu dosya scripts/build-glasses.mjs tarafından core/frameStyles.js'ten üretilir; elle düzenlemeyin.
  Çizim koordinatlarında göz bebekleri (330, 200) ve (870, 200): 540 px = 6.3 cm. 3D modelle aynı ölçüler.
-->
<svg xmlns="http://www.w3.org/2000/svg" width="${IMAGE_SIZE.width}" height="${IMAGE_SIZE.height}" viewBox="0 ${-TOP} ${IMAGE_SIZE.width} ${IMAGE_SIZE.height}">
  <defs>
    <linearGradient id="frame" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${shade(color, metal ? 0.55 : 0.25)}"/>
      <stop offset="${metal ? 0.5 : 0.35}" stop-color="${color}"/>
      <stop offset="1" stop-color="${shade(color, -0.45)}"/>
    </linearGradient>${
      brow
        ? `
    <linearGradient id="brow" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${shade(browColor, 0.25)}"/>
      <stop offset="0.35" stop-color="${browColor}"/>
      <stop offset="1" stop-color="${shade(browColor, -0.45)}"/>
    </linearGradient>`
        : ''
    }
    <radialGradient id="glass" cx="0.45" cy="0.4" r="0.75">
      <stop offset="0" stop-color="#c8d8ea" stop-opacity="0.06"/>
      <stop offset="1" stop-color="#7d93ad" stop-opacity="0.2"/>
    </radialGradient>${
      tortoise
        ? `
    <pattern id="spots" width="90" height="70" patternUnits="userSpaceOnUse">
      <ellipse cx="20" cy="18" rx="16" ry="9" fill="#c27a35" fill-opacity="0.55"/>
      <ellipse cx="62" cy="44" rx="20" ry="11" fill="#e0a050" fill-opacity="0.4"/>
      <ellipse cx="78" cy="10" rx="9" ry="6" fill="#1c0d05" fill-opacity="0.6"/>
      <ellipse cx="35" cy="58" rx="12" ry="7" fill="#1c0d05" fill-opacity="0.5"/>
    </pattern>`
        : ''
    }
  </defs>
  ${lenses.map((pts) => `<path d="${pathOf(pts)}" fill="url(#glass)"/>`).join('\n  ')}
  ${hinge(-1)}
  ${hinge(1)}
  <path d="${bridge(bridgeY, 0.22)}" fill="none" stroke="url(#frame)" stroke-width="${f(bridgeWidth)}" stroke-linecap="round"/>${
    style.doubleBridge
      ? `
  <path d="${bridge(topBridgeLayout(style).y, 0.02, topBridgeLayout(style).half)}" fill="none" stroke="url(#frame)" stroke-width="${f(bridgeWidth * 0.8)}" stroke-linecap="round"/>`
      : ''
  }
  ${kind === 'full' || brow ? fullRim() : kind === 'half' ? halfRim() : rimlessEdge()}
  ${pads}
</svg>
`;
}

/** Görselin dört kenarından birinde saydam olmayan piksel varsa çerçeve kesiliyor demektir. */
function touchesEdge({ width, height, pixels }) {
  const alpha = (x, y) => pixels[(y * width + x) * 4 + 3];
  for (let x = 0; x < width; x++) if (alpha(x, 0) || alpha(x, height - 1)) return true;
  for (let y = 0; y < height; y++) if (alpha(0, y) || alpha(width - 1, y)) return true;
  return false;
}

for (const style of FRAME_STYLES.filter((s) => !s.handDrawnSvg)) {
  writeFileSync(join(srcDir, `${style.id}.svg`), styleSvg(style));
}

for (const file of readdirSync(srcDir).filter((name) => name.endsWith('.svg'))) {
  const svg = readFileSync(join(srcDir, file));
  const image = new Resvg(svg, { background: 'rgba(0,0,0,0)' }).render();
  if (touchesEdge(image)) throw new Error(`${file}: çerçeve görselin sınırında kesiliyor`);
  const png = image.asPng();
  const out = join(outDir, `${basename(file, '.svg')}.png`);
  writeFileSync(out, png);
  console.log(`${file} → public/glasses/${basename(out)} (${(png.length / 1024).toFixed(0)} KB)`);
}

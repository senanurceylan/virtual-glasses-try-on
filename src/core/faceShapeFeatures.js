// Makine öğrenmesi (SVM) için 21 geometrik özellik (Aşama 14).
//
// Eğitimde Python'da (ml/face_features.py, ml/extract_features.py) kullanılan formüllerin birebir karşılığıdır;
// tutarlılık ml/parity_check.py (gerçek veri, 300 görüntü) ve tests/mlFeatures.test.js ile doğrulanır.
//
//   1–5   L, F, J, C, A  : mevcut geometrik algoritmanın oranları (faceShape.js measureFace, değişmeden)
//   6–11  ek oranlar     : şakak, dış göz köşeleri, çene ortası (elmacık genişliğine bölünür, 3D);
//                          çene yüksekliği, alın yüksekliği, alt yüz (yüz uzunluğuna bölünür, 3D)
//   12–21 w05…w95        : yüz kenar çizgisinin (FACE_OVAL) alın üstü → çene ucu arasında 10 seviyedeki
//                          genişliği; 2D, göz hattı yatay olacak şekilde döndürülmüş, elmacık genişliğine bölünmüş
//
// Bu özellikler yalnızca ML modu açıkken ve kalite kontrollerinden geçen karelerde hesaplanır. Sunucuya
// gönderilen tek veri bunların çok kareli medyanıdır (bkz. mlFeatureWindow.js).

import { measureFace } from './faceShape.js';

export const ML_FEATURES = [
  'L', 'F', 'J', 'C', 'A',
  'temple', 'eye_outer', 'mid_jaw', 'chin_height', 'forehead_height', 'lower_face',
  'w05', 'w15', 'w25', 'w35', 'w45', 'w55', 'w65', 'w75', 'w85', 'w95',
];

/** MediaPipe FACE_OVAL halkası (36 nokta): 10 (alın üstü) → bir yan → 152 (çene ucu) → diğer yan. */
export const FACE_OVAL = [
  10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377,
  152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109,
];
export const PROFILE_LEVELS = Array.from({ length: 10 }, (_, i) => Math.round((0.05 + 0.1 * i) * 100) / 100);

const p3 = (face, i, w, h) => [face[i].x * w, face[i].y * h, face[i].z * w];
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];

/** Ek 6 oran (Python extra_features ile aynı). */
export function extraFeatures(face, width, height) {
  const P = (i) => p3(face, i, width, height);
  const d = (a, b) => dist(P(a), P(b));
  const cheek = d(234, 454);
  const length = d(10, 152);
  return {
    temple: d(21, 251) / cheek,
    eye_outer: d(33, 263) / cheek,
    mid_jaw: d(136, 365) / cheek,
    chin_height: dist(P(152), mid(P(172), P(397))) / length,
    forehead_height: dist(P(10), mid(P(105), P(334))) / length,
    lower_face: d(2, 152) / length,
  };
}

/** Kenar çizgisinin bir yanının y yüksekliğini kestiği x (birden fazla kesişimde merkezden en uzağı). */
function sideX(poly, y, cx) {
  let best = null;
  for (let k = 0; k < poly.length - 1; k++) {
    const [x0, y0] = poly[k];
    const [x1, y1] = poly[k + 1];
    if ((y0 - y) * (y1 - y) <= 0 && y0 !== y1) {
      const x = x0 + ((y - y0) / (y1 - y0)) * (x1 - x0);
      if (best === null || Math.abs(x - cx) > Math.abs(best - cx)) best = x;
    }
  }
  return best === null ? NaN : best;
}

/** Genişlik profili w05…w95 (Python width_profile ile aynı). */
export function widthProfile(face, width, height) {
  const xy = face.map((p) => [p.x * width, p.y * height]);
  const avg = (ids) => {
    let sx = 0;
    let sy = 0;
    for (const i of ids) {
      sx += xy[i][0];
      sy += xy[i][1];
    }
    return [sx / ids.length, sy / ids.length];
  };
  const eyeL = avg([33, 133]);
  const eyeR = avg([263, 362]);
  const a = Math.atan2(eyeR[1] - eyeL[1], eyeR[0] - eyeL[0]);
  const c = Math.cos(-a);
  const s = Math.sin(-a);
  const [mx, my] = avg(FACE_OVAL);
  // Satır vektörü × [[c, s], [−s, c]]
  const R = (i) => {
    const x = xy[i][0] - mx;
    const y = xy[i][1] - my;
    return [x * c - y * s, x * s + y * c];
  };
  const cheekA = R(234);
  const cheekB = R(454);
  const cheek = Math.hypot(cheekA[0] - cheekB[0], cheekA[1] - cheekB[1]);
  const side1 = FACE_OVAL.slice(0, 19).map(R);
  const side2 = [...FACE_OVAL.slice(18), 10].map(R);
  const top = R(10);
  const bottom = R(152);
  const cx = (top[0] + bottom[0]) / 2;
  const out = {};
  for (const t of PROFILE_LEVELS) {
    const y = top[1] + t * (bottom[1] - top[1]);
    out[`w${String(Math.round(t * 100)).padStart(2, '0')}`] = Math.abs(sideX(side1, y, cx) - sideX(side2, y, cx)) / cheek;
  }
  return out;
}

/**
 * Bir karenin 21 özelliği. measurement verilirse (estimator'ın aynı karedeki measureFace sonucu) yeniden
 * hesaplanmaz.
 * @returns {Record<string, number>} ML_FEATURES anahtarlarıyla
 */
export function computeMlFeatures(face, width, height, measurement = null) {
  const m = measurement ?? measureFace(face, width, height);
  return { ...m.ratios, ...extraFeatures(face, width, height), ...widthProfile(face, width, height) };
}

/** Tüm özellikler sonlu mu? (kenar çizgisi kesişimi bulunamazsa NaN olabilir) */
export function featuresValid(f) {
  return ML_FEATURES.every((k) => Number.isFinite(f?.[k]));
}

// ML için çok kareli özellik penceresi ve istek politikası (Aşama 14).
//
// Pencere, geometrik tahmincinin (FaceShapeEstimator) KABUL ETTİĞİ karelerle birlikte dolar: bir kare tüm kalite
// kapılarından (poz, yüz boyutu, kadraj, ağız, makul oranlar, alın) geçtiyse o karenin 21 özelliği eklenir.
// Tahminci sıfırlanınca (uzun süre yüz yok → başka biri gelmiş olabilir) pencere de sıfırlanır ve "dönem"
// (epoch) artar; eski döneme ait geç gelen API yanıtları gösterilmez.
//
// Sunucuya giden tek veri, penceredeki her özelliğin MEDYANIDIR (aykırı karelere dayanıklı; geometrik
// algoritmanın kullandığı yöntemle aynı).

import { featuresValid, ML_FEATURES } from './faceShapeFeatures.js';

const median = (a) => {
  const s = [...a].sort((x, y) => x - y);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

export class MlFeatureWindow {
  constructor({ windowSize = 60, minSamples = 30 } = {}) {
    this.windowSize = windowSize;
    this.minSamples = minSamples;
    this.samples = [];
    this.epoch = 0;
  }

  get size() {
    return this.samples.length;
  }

  reset() {
    if (this.samples.length) this.samples = [];
    this.epoch += 1;
  }

  /** Geçersiz (NaN) özellikli kareler eklenmez. @returns {boolean} eklendi mi */
  push(features) {
    if (!featuresValid(features)) return false;
    this.samples.push(features);
    if (this.samples.length > this.windowSize) this.samples.shift();
    return true;
  }

  /** Özellik medyanları; yeterli kare yoksa null. */
  median() {
    if (this.samples.length < this.minSamples) return null;
    const out = {};
    for (const k of ML_FEATURES) out[k] = median(this.samples.map((s) => s[k]));
    return out;
  }
}

/**
 * İstek politikası. Her kamera karesinde değil, yalnızca:
 *   - geometrik tahminci "hazır" ise (≥ 30 geçerli kare ve ölçüm kararlı: aynı kalite kontrolü),
 *   - devam eden istek yoksa,
 *   - son istekten bu yana en az minIntervalMs geçtiyse,
 *   - özellikler son gönderilenden anlamlı ölçüde değiştiyse (ya da hiç gönderilmediyse),
 *   - son hatadan sonra bekleme süresi dolduysa
 * istek gönderilir. Sabit yüzde bu, birkaç saniyede bir değil, yalnızca bir kez istek demektir.
 */
export const ML_POLICY = {
  minIntervalMs: 2000,
  minRelativeChange: 0.01, // herhangi bir özellikte %1'den büyük değişim
  retryAfterErrorMs: 10000,
};

export function maxRelativeChange(a, b) {
  let worst = 0;
  for (const k of ML_FEATURES) {
    const d = Math.abs(a[k] - b[k]) / Math.max(Math.abs(b[k]), 1e-6);
    if (d > worst) worst = d;
  }
  return worst;
}

/**
 * @param s { now, geoStatus, features, inFlight, last: {at, features, error} | null }
 * @returns {{ send: boolean, reason: string }}
 */
export function shouldRequest({ now, geoStatus, features, inFlight, last }, policy = ML_POLICY) {
  if (!features) return { send: false, reason: 'collecting' };
  if (geoStatus !== 'ready') return { send: false, reason: 'quality' };
  if (inFlight) return { send: false, reason: 'in-flight' };
  if (last?.error && now - last.at < policy.retryAfterErrorMs) return { send: false, reason: 'backoff' };
  if (last?.features && !last.error) {
    if (now - last.at < policy.minIntervalMs) return { send: false, reason: 'interval' };
    if (maxRelativeChange(features, last.features) < policy.minRelativeChange) return { send: false, reason: 'unchanged' };
  }
  return { send: true, reason: last ? 'changed' : 'first' };
}

/** Gelen yanıt hâlâ geçerli mi? (sırası değişmiş ya da önceki döneme ait yanıtlar atılır) */
export function isCurrentResponse({ seq, epoch }, current) {
  return seq === current.seq && epoch === current.epoch;
}

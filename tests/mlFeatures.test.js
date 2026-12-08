// Aşama 14: 21 özelliğin JS hesabı (Python ile tutarlılık), özellik sırası, kare penceresi ve istek politikası.
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { computeMlFeatures, FACE_OVAL, featuresValid, ML_FEATURES } from '../src/core/faceShapeFeatures.js';
import { isCurrentResponse, maxRelativeChange, ML_POLICY, MlFeatureWindow, shouldRequest } from '../src/core/mlFeatureWindow.js';
import RESULTS from '../src/data/mlResults.json';

const read = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url)));
const CANON = read('./fixtures/canonicalFace.json');
const FIXTURE = read('./fixtures/mlFeaturesCanonical.json');
const MANIFEST = read('../backend/app/ml/model_manifest.json');

/** ml/make_feature_fixture.py build() ile aynı kurulum (kanonik ağ → normalize MediaPipe noktaları). */
function buildFace({ width, height, scale, roll }) {
  const r = (roll * Math.PI) / 180;
  const px = scale * width;
  return CANON.map(([x, y, z]) => {
    const X = x * Math.cos(r) - y * Math.sin(r);
    const Y = x * Math.sin(r) + y * Math.cos(r);
    return { x: 0.5 + (X * px) / width, y: 0.5 - (Y * px) / height, z: (-z * px) / width };
  });
}

describe('21 ML özelliği', () => {
  it('özellik sırası backend modelinin manifest’i ve akademik panel verisiyle birebir aynı', () => {
    expect(ML_FEATURES).toEqual(MANIFEST.features);
    expect(ML_FEATURES).toEqual(FIXTURE.features);
    expect(RESULTS.features.map((f) => f.key)).toEqual(MANIFEST.features);
    expect(RESULTS.model_version).toBe(MANIFEST.version);
  });

  it.each(FIXTURE.cases.map((c) => [c.width, c.height, c.roll, c]))(
    'Python ile aynı değerleri verir (%i×%i, roll %d°)',
    (_w, _h, _r, c) => {
      const f = computeMlFeatures(buildFace(c), c.width, c.height);
      expect(Object.keys(f).sort()).toEqual([...ML_FEATURES].sort());
      for (const k of ML_FEATURES) expect(f[k]).toBeCloseTo(c.expected[k], 9);
    },
  );

  it('kanonik yüzde ilk 5 özellik mevcut algoritmanın kanonik değerleriyle uyumlu', () => {
    const c = FIXTURE.cases[0];
    const f = computeMlFeatures(buildFace(c), c.width, c.height);
    expect(f.L).toBeCloseTo(1.153, 2);
    expect(f.A).toBeCloseTo(132.2, 0);
  });

  it('profil, yüz düzlemde döndürüldüğünde (roll) hemen hemen değişmez', () => {
    const base = { width: 1000, height: 1000, scale: 0.02 };
    const a = computeMlFeatures(buildFace({ ...base, roll: 0 }), 1000, 1000);
    const b = computeMlFeatures(buildFace({ ...base, roll: 12 }), 1000, 1000);
    for (const k of ML_FEATURES.filter((x) => x.startsWith('w'))) expect(Math.abs(a[k] - b[k])).toBeLessThan(0.02);
  });

  it('FACE_OVAL 36 farklı noktadır ve 10 ile 152’yi içerir', () => {
    expect(new Set(FACE_OVAL).size).toBe(36);
    expect(FACE_OVAL[0]).toBe(10);
    expect(FACE_OVAL[18]).toBe(152);
  });

  it('featuresValid eksik ya da NaN değeri reddeder', () => {
    const c = FIXTURE.cases[0];
    const f = computeMlFeatures(buildFace(c), c.width, c.height);
    expect(featuresValid(f)).toBe(true);
    expect(featuresValid({ ...f, w95: NaN })).toBe(false);
    const { L: _omit, ...rest } = f;
    expect(featuresValid(rest)).toBe(false);
  });
});

const feats = (v = 1) => Object.fromEntries(ML_FEATURES.map((k) => [k, k === 'A' ? 130 * v : 0.8 * v]));

describe('MlFeatureWindow', () => {
  it('en az minSamples kare olmadan medyan vermez; medyan aykırı kareye dayanıklı', () => {
    const w = new MlFeatureWindow({ windowSize: 5, minSamples: 3 });
    w.push(feats(1));
    w.push(feats(1));
    expect(w.median()).toBeNull();
    w.push(feats(10)); // aykırı
    expect(w.median().L).toBeCloseTo(0.8);
  });

  it('pencere boyutunu aşmaz, NaN kareyi eklemez, reset dönemi artırır', () => {
    const w = new MlFeatureWindow({ windowSize: 3, minSamples: 1 });
    for (let i = 0; i < 5; i++) w.push(feats(1 + i));
    expect(w.size).toBe(3);
    expect(w.push({ ...feats(), L: NaN })).toBe(false);
    const e = w.epoch;
    w.reset();
    expect(w.size).toBe(0);
    expect(w.epoch).toBe(e + 1);
  });
});

describe('İstek politikası', () => {
  const base = { now: 10000, geoStatus: 'ready', features: feats(), inFlight: false, last: null };

  it('her karede değil: yalnızca ölçüm hazır ve yeterli kare varken', () => {
    expect(shouldRequest({ ...base, features: null })).toEqual({ send: false, reason: 'collecting' });
    for (const s of ['collecting', 'pose', 'mouth', 'unstable', 'no-face']) {
      expect(shouldRequest({ ...base, geoStatus: s }).reason).toBe('quality');
    }
    expect(shouldRequest(base)).toEqual({ send: true, reason: 'first' });
  });

  it('devam eden istek, en kısa aralık, değişmeyen özellik ve hata sonrası bekleme', () => {
    expect(shouldRequest({ ...base, inFlight: true }).reason).toBe('in-flight');
    const last = { at: 9000, features: feats(), error: false };
    expect(shouldRequest({ ...base, last }).reason).toBe('interval');
    expect(shouldRequest({ ...base, now: 9000 + ML_POLICY.minIntervalMs, last }).reason).toBe('unchanged');
    expect(shouldRequest({ ...base, now: 9000 + ML_POLICY.minIntervalMs, last, features: feats(1.05) })).toEqual({ send: true, reason: 'changed' });
    const failed = { at: 9000, features: feats(), error: true };
    expect(shouldRequest({ ...base, last: failed }).reason).toBe('backoff');
    expect(shouldRequest({ ...base, now: 9000 + ML_POLICY.retryAfterErrorMs, last: failed }).send).toBe(true);
  });

  it('göreli değişim en büyük farkı verir', () => {
    expect(maxRelativeChange(feats(1.02), feats(1))).toBeCloseTo(0.02, 10);
  });

  it('sırası değişmiş ya da önceki döneme ait yanıt güncel sayılmaz', () => {
    expect(isCurrentResponse({ seq: 3, epoch: 1 }, { seq: 3, epoch: 1 })).toBe(true);
    expect(isCurrentResponse({ seq: 2, epoch: 1 }, { seq: 3, epoch: 1 })).toBe(false);
    expect(isCurrentResponse({ seq: 3, epoch: 1 }, { seq: 3, epoch: 2 })).toBe(false);
  });
});

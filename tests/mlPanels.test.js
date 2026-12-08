// Aşama 14: Yüz analizi panelinin SVM / karşılaştırma modları ve akademik sonuç paneli (SSR).
import { createElement } from 'react';
import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { FaceShapePanel } from '../src/components/FaceShapePanel.jsx';
import { LIMITATIONS, MlResultsPanel } from '../src/components/MlResultsPanel.jsx';
import { SHAPES } from '../src/core/faceShape.js';
import { FaceShapeEstimator } from '../src/core/faceShapeEstimator.js';
import { useFaceShapeView } from '../src/hooks/useFaceShapeState.js';
import RESULTS from '../src/data/mlResults.json';
import { shapeFace, W, H } from './shapeFace.js';

const votes = { heart: 0, oblong: 1, oval: 4, round: 2, square: 3 };
const mlReady = (extra = {}) => ({
  status: 'ready',
  info: { version: 'svm-rbf-21f-v1' },
  result: { label: 'oval', votes, pairwise: [], modelVersion: 'svm-rbf-21f-v1', samples: 42, at: 0, epoch: 0 },
  stale: false,
  error: null,
  latency: { last: 12.4, median: 12, p95: 20, n: 3 },
  retry: () => {},
  ...extra,
});

function Harness({ estimator, method, ml, basis = 'geometric', mlLabel = null, recFallback = false }) {
  const view = useFaceShapeView({ ...estimator.state }, { basis, mlLabel });
  return createElement(FaceShapePanel, {
    view,
    selectedId: 'classic-black',
    onSelect: () => {},
    method,
    onMethodChange: () => {},
    ml,
    recSource: basis,
    onRecSourceChange: () => {},
    recFallback,
  });
}
const render = (props) => renderToString(createElement(Harness, props)).replace(/<!-- -->/g, '');
const ready = (shape = 'heart') => {
  const est = new FaceShapeEstimator();
  for (let i = 0; i < 40; i++) est.update(shapeFace(SHAPES[shape].proto), { yaw: 0, pitch: 0, roll: 0 }, W, H);
  return est;
};

describe('FaceShapePanel — yöntem seçimi', () => {
  it('üç yöntem seçeneği vardır; varsayılan geometrik modda SVM metni görünmez', () => {
    const html = render({ estimator: ready(), method: 'geometric', ml: null });
    for (const l of ['Geometrik', 'SVM (ML)', 'Karşılaştır']) expect(html).toContain(l);
    expect(html).not.toContain('privacy-note');
    expect(html).not.toContain('SVM hakkında');
  });
});

describe('FaceShapePanel — SVM modu', () => {
  it('SVM etiketini, oyları "x/4" olarak (yüzde değil) ve gizlilik notunu gösterir', () => {
    const html = render({ estimator: ready(), method: 'ml', ml: mlReady(), basis: 'ml', mlLabel: 'oval' });
    expect(html).toContain('SVM tahmini (5 sınıf)');
    expect(html).toContain('Oval');
    expect(html).toContain('4/4');
    expect(html).toContain('3/4');
    expect(html).toContain('42 karenin medyanı');
    expect(html).toContain('yanıt 12 ms');
    expect(html).toContain('kamera görüntüsü ya da yüz noktaları gönderilmez');
    expect(html).toContain('kaydedilmez ve günlüğe yazılmaz');
    // SVM bölümünde güven yüzdesi yok: oy çubuklarında "%" geçmez
    const mlPart = html.slice(html.indexOf('SVM tahmini'), html.indexOf('Size önerilen'));
    expect(mlPart).not.toMatch(/%\d/);
  });

  it('elmasın desteklenmediğini ve test F1’inin gerçek doğruluk olmadığını belirtir', () => {
    const html = render({ estimator: ready(), method: 'ml', ml: mlReady(), basis: 'ml', mlLabel: 'oval' });
    expect(html).toContain('elmas yüz şeklini tanımaz');
    expect(html).toContain('gerçek dünyadaki');
    expect(html).toContain('güven yüzdesi gösterilmez');
  });

  it('öneriler SVM sonucuna göre hesaplanır ve bu açıkça yazılır', () => {
    const html = render({ estimator: ready(), method: 'ml', ml: mlReady(), basis: 'ml', mlLabel: 'oval' });
    expect(html).toContain('Öneriler SVM sonucuna (Oval) göre');
    expect(html.match(/class="rec-card/g)).toHaveLength(3);
  });

  it('backend kapalıyken uyarı ve "Tekrar dene" gösterir; öneriler geometrik ölçüme döner', () => {
    const ml = mlReady({ status: 'offline', result: null, error: 'Sunucuya ulaşılamadı.' });
    const html = render({ estimator: ready(), method: 'compare', ml, recFallback: true });
    expect(html).toContain('Sunucuya ulaşılamıyor');
    expect(html).toContain('Geometrik analiz çalışmaya devam ediyor');
    expect(html).toContain('Tekrar dene');
    expect(html).toContain('SVM şu anda kullanılamadığı için öneriler geometrik');
    expect(html).toContain('Kullanılamıyor');
  });

  it('model kurulu değilse "kullanılamıyor" durumu gösterilir', () => {
    const ml = mlReady({ status: 'unavailable', result: null, error: 'Model dosyası bulunamadı' });
    expect(render({ estimator: ready(), method: 'ml', ml })).toContain('SVM modeli sunucuda kullanılamıyor');
  });

  it('eski (stale) SVM sonucu işaretlenir', () => {
    const html = render({ estimator: ready(), method: 'ml', ml: mlReady({ stale: true }), basis: 'ml', mlLabel: 'oval' });
    expect(html).toContain('son geçerli tahmindir');
  });
});

describe('FaceShapePanel — karşılaştırma modu', () => {
  it('iki sonucu yan yana gösterir ve farklıysa bunu belirtir', () => {
    const html = render({ estimator: ready('heart'), method: 'compare', ml: mlReady() });
    expect(html).toContain('Geometrik (6 sınıf)');
    expect(html).toContain('SVM (5 sınıf)');
    expect(html).toContain('Yöntemler farklı sonuç verdi (Kalp ↔ Oval)');
    expect(html).toContain('Öneriler: geometrik');
    expect(html).toContain('Öneriler: SVM');
  });

  it('aynı sonuçta "aynı sonucu verdi" yazar', () => {
    const ml = mlReady({ result: { ...mlReady().result, label: 'heart', votes: { ...votes, heart: 4, oval: 0 } } });
    expect(render({ estimator: ready('heart'), method: 'compare', ml })).toContain('İki yöntem aynı sonucu verdi: Kalp.');
  });

  it('geometrik "elmas" dediğinde SVM’in bu sınıfı tanımadığını açıklar', () => {
    const html = render({ estimator: ready('diamond'), method: 'compare', ml: mlReady() });
    expect(html).toContain('SVM bu sınıfı tanımadığı için');
  });
});

describe('MlResultsPanel — gerçek Aşama 13 sonuçları', () => {
  const html = renderToString(createElement(MlResultsPanel)).replace(/<!-- -->/g, '');
  const f3 = (v) => v.toFixed(3).replace('.', ',');
  const svm = RESULTS.methods.find((m) => m.key === RESULTS.selected);
  const geo = RESULTS.methods.find((m) => m.key === 'Geometrik');

  it('seçilen SVM ve geometrik yöntemin test metriklerini JSON’daki değerlerle gösterir', () => {
    expect(RESULTS.selected).toBe('SVM_RBF|C_B+profil');
    expect(html).toContain(f3(svm.test_accuracy));
    expect(html).toContain(f3(svm.test_macro_f1));
    expect(html).toContain(f3(geo.test_macro_f1));
    expect(html).toContain(RESULTS.model_version);
    expect(svm.test_accuracy).toBeCloseTo(0.709, 3);
    expect(svm.test_macro_f1).toBeCloseTo(0.705, 3);
  });

  it('veri seti, özellik tablosu ve sınırlılıkları içerir; sonuçların gerçek doğruluk olmadığını belirtir', () => {
    expect(html).toContain(String(RESULTS.data.n_clean));
    expect(html).toContain('gerçek dünyadaki kesin yüz şekli doğruluğu');
    expect(html).toContain('21 geometrik özellik');
    expect(LIMITATIONS.some((l) => l.includes('kadın'))).toBe(true);
    expect(LIMITATIONS.some((l) => l.includes('sızıntı'))).toBe(true);
    expect(LIMITATIONS.some((l) => l.includes('Canlı kamera performansı ölçülmedi'))).toBe(true);
  });

  it('karışıklık matrislerinin satır toplamları test kümesi boyutuna eşittir', () => {
    for (const key of ['Geometrik', 'RandomForest|C_B+profil', RESULTS.selected]) {
      const m = RESULTS.methods.find((x) => x.key === key);
      const total = m.confusion.flat().reduce((a, b) => a + b, 0);
      expect(total).toBe(RESULTS.split.test);
    }
  });
});

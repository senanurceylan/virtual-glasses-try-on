import { useState } from 'react';
import RESULTS from '../data/mlResults.json';
import { Collapsible } from './Collapsible.jsx';

// Akademik panel (Aşama 14): Aşama 13 deneyinin GERÇEK sonuçları (src/data/mlResults.json, ml/export_model.py
// tarafından ml/results/metrics.json'dan üretilir). Burada hiçbir değer elle yazılmaz ya da temsili değildir.

const TR = { heart: 'Kalp', oblong: 'Uzun', oval: 'Oval', round: 'Yuvarlak', square: 'Kare', diamond: 'Elmas' };
const SET_TR = { A_mevcut5: 'A · mevcut 5', 'B_5+6oran': 'B · 5 + 6 oran', 'C_B+profil': 'C · 21 özellik' };

export function methodName(key) {
  if (key === 'Geometrik') return 'Geometrik (mevcut)';
  const [m, fs] = key.split('|');
  return `${m === 'RandomForest' ? 'Random Forest' : 'SVM (RBF)'} · ${SET_TR[fs] ?? fs}`;
}

const f3 = (v) => (Number.isFinite(v) ? v.toFixed(3).replace('.', ',') : '–');
const ci = ([a, b]) => `[${f3(a)}–${f3(b)}]`;
const byKey = (k) => RESULTS.methods.find((m) => m.key === k);

export const LIMITATIONS = [
  'Sonuçlar veri setinin etiketleriyle UYUMDUR; gerçek dünyadaki kesin yüz şekli doğruluğu değildir.',
  'Etiketleme yöntemi belgelenmemiş; aynı fotoğrafın farklı sınıflarla etiketlendiği hatalar doğrulandı (etiket gürültüsü).',
  'Kişi bazlı sızıntı tamamen önlenemedi: kimlik bilgisi yok, yüz tanıma kullanılmadı; aynı ünlünün farklı fotoğrafları eğitim ve testte olabilir.',
  'Veri seti yalnızca kadın ünlülerden oluşuyor (makyaj, stüdyo ışığı); erkekler, farklı yaşlar ve web kamerası için genellenebilirlik ölçülmedi.',
  'Elmas sınıfı veri setinde yok; SVM 5 sınıflıdır.',
  'Değerlendirme tek fotoğrafla yapıldı; canlı sistem çok kareli medyan kullanır. Canlı kamera performansı ölçülmedi.',
  'SVM olasılık için kalibre edilmedi; güven yüzdesi gösterilmez.',
  'SVM’in C parametresi arama ızgarasının üst sınırında seçildi; test sonucu görüldükten sonra ızgara genişletilmedi.',
];

export function MlResultsPanel() {
  const geo = byKey('Geometrik');
  const svm = byKey(RESULTS.selected);
  return (
    <div className="ml-results">
      <p className="small">
        Seçilen model <b>{methodName(RESULTS.selected)}</b> (sürüm <span className="mono">{RESULTS.model_version}</span>):
        nihai testte doğruluk <b>{f3(svm.test_accuracy)}</b>, makro F1 <b>{f3(svm.test_macro_f1)}</b>{' '}
        {ci(svm.test_macro_f1_ci95)}. Aynı test örneklerinde geometrik algoritma: doğruluk {f3(geo.test_accuracy)}, makro F1{' '}
        {f3(geo.test_macro_f1)}.
      </p>
      <p className="experimental" role="note">
        Bu değerler veri setinin etiketleriyle uyumdur; gerçek dünyadaki kesin yüz şekli doğruluğu olarak yorumlanmamalıdır.
      </p>

      <Collapsible title="Veri seti ve temizleme" hint={`${RESULTS.data.n_clean} görüntü`}>
        <DatasetInfo />
      </Collapsible>
      <Collapsible title="21 geometrik özellik" hint="A · B · C setleri">
        <FeatureTable />
      </Collapsible>
      <Collapsible title="Yöntem karşılaştırması" hint="accuracy · makro F1" defaultOpen>
        <ComparisonTable />
      </Collapsible>
      <Collapsible title="Sınıf bazlı F1" hint="nihai test">
        <ClassF1 />
      </Collapsible>
      <Collapsible title="Karışıklık matrisleri" hint="nihai test">
        <ConfusionViewer />
      </Collapsible>
      <Collapsible title="Özellik önemi" hint="permütasyon">
        <Importance />
      </Collapsible>
      <Collapsible title="Eğitim ve tahmin süreleri" hint="M2 CPU">
        <Timing />
      </Collapsible>
      <Collapsible title="Sınırlamalar">
        <ul className="guide-list">
          {LIMITATIONS.map((t) => (
            <li key={t}>{t}</li>
          ))}
        </ul>
      </Collapsible>
      <p className="muted small">Kaynak: {RESULTS.source}. Ayrıntılı rapor: ml/results/RAPOR.md.</p>
    </div>
  );
}

function DatasetInfo() {
  const d = RESULTS.data;
  return (
    <div className="panel-body">
      <p className="small">
        niten19 “Face Shape Dataset” (Kaggle, CC0 beyanlı): kadın ünlü fotoğrafları, 5 sınıf × 1.000 görüntü. Yüz noktaları
        uygulamayla aynı MediaPipe modeliyle çıkarıldı.
      </p>
      <dl className="kv">
        <Row k="Ham görüntü" v={d.n_raw} />
        <Row k="Bozuk dosya (atıldı)" v={d.dropped_unreadable} />
        <Row k="Çelişkili etiketli kopyalar (atıldı)" v={d.dropped_conflicting_label} />
        <Row k="Kopyalar (birer temsilci kaldı)" v={d.dropped_duplicates} />
        <Row k="Temiz veri" v={d.n_clean} />
        <Row k="Geliştirme (iç içe 5 katlı CV)" v={RESULTS.split.dev} />
        <Row k="Nihai test (bir kez)" v={RESULTS.split.test} />
        <Row k="Testte kalite kapılarından geçen" v={`${RESULTS.split.test_gate_ok} (%${Math.round((100 * RESULTS.split.test_gate_ok) / RESULTS.split.test)})`} />
      </dl>
      <p className="muted small">
        Gruplama: {RESULTS.groups.rule}; {RESULTS.groups.n_groups} grup. Bir grup eğitim ve teste bölünmez. Bu kişi kimliği
        değildir; kişi bazlı sızıntı tamamen önlenmemiştir.
      </p>
    </div>
  );
}

function FeatureTable() {
  return (
    <table className="ratio-table ml-table">
      <thead>
        <tr>
          <th>#</th>
          <th>Özellik</th>
          <th>Açıklama</th>
        </tr>
      </thead>
      <tbody>
        {RESULTS.features.map((f, i) => (
          <tr key={f.key}>
            <td className="muted">{i + 1}</td>
            <td className="mono">{f.key}</td>
            <td className="ml-desc">
              {f.text}
              <span className="muted"> · set {i < 5 ? 'A' : i < 11 ? 'B' : 'C'}</span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function ComparisonTable() {
  return (
    <>
      <div className="table-scroll">
        <table className="ratio-table ml-table">
          <thead>
            <tr>
              <th>Yöntem</th>
              <th>CV makro F1</th>
              <th>Test doğruluk</th>
              <th>Test makro P / R</th>
              <th>Test makro F1 (%95 GA)</th>
              <th>Kalite alt kümesi F1</th>
            </tr>
          </thead>
          <tbody>
            {RESULTS.methods.map((m) => (
              <tr key={m.key} className={m.key === RESULTS.selected ? 'is-selected' : ''}>
                <td>{methodName(m.key)}</td>
                <td>
                  {f3(m.cv_macro_f1)} <span className="muted">{ci(m.cv_macro_f1_ci95)}</span>
                </td>
                <td>{f3(m.test_accuracy)}</td>
                <td>
                  {f3(m.test_macro_precision)} / {f3(m.test_macro_recall)}
                </td>
                <td>
                  <b>{f3(m.test_macro_f1)}</b> <span className="muted">{ci(m.test_macro_f1_ci95)}</span>
                </td>
                <td>{f3(m.gate_ok_macro_f1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        Model seçimi yalnızca geliştirme kümesindeki CV makro F1’e göre yapıldı; test kümesi seçimde kullanılmadı. Geometrik
        algoritmanın elmas tahminleri yanlış sayılır (testte elmas tahmini olmadı). Kalite alt kümesinde sınıf dağılımı
        dengesizdir; tüm veriyle doğrudan karşılaştırılmamalı.
      </p>
      <p className="muted small">
        McNemar (nihai test): SVM ↔ geometrik p ={' '}
        {RESULTS.significance['SVM_RBF|C_B+profil vs Geometrik'].p_value.toExponential(1)}; Random Forest ↔ SVM p ={' '}
        {RESULTS.significance['RandomForest|C_B+profil vs SVM_RBF|C_B+profil'].p_value.toFixed(3)}.
      </p>
    </>
  );
}

function Bar({ value, max = 1 }) {
  return (
    <div className="prob-track ml-bar">
      <div style={{ width: `${Math.max(0, Math.min(1, value / max)) * 100}%` }} />
    </div>
  );
}

const SHOWN = ['Geometrik', 'RandomForest|C_B+profil', 'SVM_RBF|C_B+profil'];

function ClassF1() {
  return (
    <div className="table-scroll">
      <table className="ratio-table ml-table">
        <thead>
          <tr>
            <th>Sınıf</th>
            {SHOWN.map((k) => (
              <th key={k}>{methodName(k).split(' · ')[0]}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {RESULTS.labels.map((c) => (
            <tr key={c}>
              <td>{TR[c]}</td>
              {SHOWN.map((k) => {
                const v = byKey(k).f1_by_class[c];
                return (
                  <td key={k}>
                    <span className="mono">{f3(v)}</span>
                    <Bar value={v} />
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ConfusionMatrix({ method }) {
  const m = byKey(method);
  const cols = m.confusion_columns;
  return (
    <div className="table-scroll">
      <table className="confusion" aria-label={`${methodName(method)} karışıklık matrisi`}>
        <thead>
          <tr>
            <th className="muted">etiket ↓ / tahmin →</th>
            {cols.map((c) => (
              <th key={c}>{TR[c]}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {m.confusion.map((row, i) => {
            const total = row.reduce((a, b) => a + b, 0) || 1;
            return (
              <tr key={RESULTS.labels[i]}>
                <th>{TR[RESULTS.labels[i]]}</th>
                {row.map((n, j) => {
                  const p = n / total;
                  return (
                    <td key={cols[j]} style={{ background: `rgba(91, 140, 255, ${0.08 + 0.8 * p})` }} title={`${n} örnek`}>
                      %{Math.round(p * 100)}
                      <span className="muted"> ({n})</span>
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ConfusionViewer() {
  const [method, setMethod] = useState(RESULTS.selected);
  return (
    <div className="panel-body">
      <div className="segmented segmented--3 segmented--compact" role="radiogroup" aria-label="Matris">
        {SHOWN.map((k) => (
          <label key={k} className={method === k ? 'is-active' : ''}>
            <input type="radio" name="confusion" value={k} checked={method === k} onChange={() => setMethod(k)} />
            {methodName(k).split(' · ')[0]}
          </label>
        ))}
      </div>
      <ConfusionMatrix method={method} />
      <p className="muted small">Satır yüzdesi (her etiketin tahminlere dağılımı), parantezde örnek sayısı; n = {RESULTS.split.test}.</p>
    </div>
  );
}

function Importance() {
  const max = RESULTS.importance[0]?.drop ?? 1;
  return (
    <div className="panel-body">
      <div className="prob-bars">
        {RESULTS.importance.map((r) => (
          <div key={r.key} className="prob-row ml-imp-row">
            <span className="mono">{r.key}</span>
            <Bar value={r.drop} max={max} />
            <span className="mono">{f3(r.drop)}</span>
          </div>
        ))}
      </div>
      <p className="muted small">
        Bir özellik karıştırıldığında SVM’in makro F1’indeki düşüş (iç içe CV dış katlarında, 10 tekrar). Profil
        genişlikleri birbiriyle ilişkili olduğundan tek tek değerleri düşük görünebilir.
      </p>
    </div>
  );
}

function Timing() {
  return (
    <>
      <div className="table-scroll">
        <table className="ratio-table ml-table">
          <thead>
            <tr>
              <th>Yöntem</th>
              <th>Tek eğitim (s)</th>
              <th>1000 tahmin (ms)</th>
              <th>Tek tahmin (ms)</th>
            </tr>
          </thead>
          <tbody>
            {RESULTS.methods.map((m) => (
              <tr key={m.key}>
                <td>{methodName(m.key)}</td>
                <td>{m.timing.single_fit_seconds ? m.timing.single_fit_seconds.toFixed(2) : '—'}</td>
                <td>{m.timing.batch_1000_ms?.toFixed(1)}</td>
                <td>{m.timing.single_ms?.toFixed(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        {RESULTS.machine}. Tüm deney (temizlik, iç içe CV, önem analizi, nihai test) {Math.round(RESULTS.total_seconds)} s.
        Uygulamadaki SVM tahmini sunucuda saf Python ile yapılır (≈5 ms); canlı gecikme “7 · Makine öğrenmesi” adımında
        ölçülür.
      </p>
    </>
  );
}

function Row({ k, v }) {
  return (
    <div className="kv-row">
      <dt>{k}</dt>
      <dd>{v}</dd>
    </div>
  );
}

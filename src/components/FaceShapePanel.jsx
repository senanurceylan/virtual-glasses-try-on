import { explainRatios, SHAPES } from '../core/faceShape.js';
import { ESTIMATOR_DEFAULTS } from '../core/faceShapeEstimator.js';
import { GLASSES } from '../render/glassesCatalog.js';
import { Collapsible } from './Collapsible.jsx';

const pct = (v) => `%${Math.round(v * 100)}`;

const GUIDE = [
  'Kameradan yaklaşık 50–70 cm uzakta durun; yüzünüz görüntünün ortasında olsun.',
  'Başınızı düz tutun, doğrudan kameraya bakın (sağa, sola, yukarı, aşağı çevirmeyin).',
  'Ağzınızı kapalı tutun, yüzünüzü rahat bırakın.',
  'Saçınızı alnınızdan çekin; alın ve çene hattı görünür olsun.',
  'Işık önden ve eşit gelsin; arkanızda güçlü ışık (pencere) olmasın.',
  'Ölçüm birkaç saniye sürer; ilerleme çubuğu dolana kadar sabit durun.',
];

export const ANALYSIS_METHODS = [
  { value: 'geometric', label: 'Geometrik', title: 'Elle tanımlanmış prototiplerle geometrik sınıflandırma (tarayıcıda)' },
  { value: 'ml', label: 'SVM (ML)', title: 'Veri setiyle eğitilmiş SVM modeli (21 özellik sunucuda işlenir)' },
  { value: 'compare', label: 'Karşılaştır', title: 'İki yöntemin aynı yüz için sonucunu yan yana göster' },
];

const shapeName = (key) => SHAPES[key]?.name ?? key;

/**
 * Yüz analizi paneli: ölçüm durumu ve ilerleme, yaklaşık yüz şekli, olasılıklar,
 * oranlar, en uygun üç çerçeve ("Dene") ve ölçüm yönergeleri.
 * Sonuç kesin bir teşhis değil, yaklaşık bir tahmindir.
 *
 * Aşama 14: method = 'geometric' | 'ml' | 'compare'. ml = useMlFaceShape() çıktısı.
 * Her iki yöntem de aynı çok kareli kalite kontrolünü (StatusLine) kullanır.
 *
 * @param view  useFaceShapeState() çıktısı: { state, shown, stale, recommendations, basis }
 */
export function FaceShapePanel({
  view,
  selectedId,
  onSelect,
  catalog = GLASSES,
  method = 'geometric',
  onMethodChange,
  ml = null,
  recSource = 'geometric',
  onRecSourceChange,
  recFallback = false,
}) {
  const { state, shown, stale, recommendations, basis = 'geometric' } = view;
  const usesMl = method !== 'geometric';
  const mlResult = usesMl ? ml?.result ?? null : null;
  const hasResult = method === 'geometric' ? Boolean(shown) : method === 'ml' ? Boolean(mlResult) : Boolean(shown || mlResult);

  return (
    <section className="card card--analysis" aria-labelledby="analysis-title">
      <h2 id="analysis-title">Yüz analizi</h2>
      {onMethodChange && (
        <div className="segmented segmented--3" role="radiogroup" aria-label="Analiz yöntemi">
          {ANALYSIS_METHODS.map((m) => (
            <label key={m.value} className={method === m.value ? 'is-active' : ''} title={m.title}>
              <input type="radio" name="analysis-method" value={m.value} checked={method === m.value} onChange={() => onMethodChange(m.value)} />
              {m.label}
            </label>
          ))}
        </div>
      )}
      <StatusLine state={state} />
      {usesMl && <MlStatus ml={ml} />}

      {stale && method === 'geometric' && (
        <p className="stale-note">
          Aşağıdaki sonuç <strong>son geçerli tahmindir, güncel ölçüm değildir.</strong> Koşullar sağlanınca ölçüm
          kendiliğinden devam eder.
        </p>
      )}

      {hasResult ? (
        <div className={stale && method === 'geometric' ? 'is-stale' : ''}>
          {method === 'geometric' && <ShapeResult result={shown} />}
          {method === 'ml' && <MlResult ml={ml} />}
          {method === 'compare' && (
            <CompareView geo={shown} geoStale={stale} ml={ml} recSource={recSource} onRecSourceChange={onRecSourceChange} />
          )}

          <h3 className="subhead">Size önerilen çerçeveler</h3>
          <p className="muted small rec-basis">
            {basis === 'ml'
              ? mlResult
                ? `Öneriler SVM sonucuna (${shapeName(mlResult.label)}) göre: bu şeklin tipik oranları kullanıldı.`
                : 'Öneriler SVM sonucuna göre hesaplanacak; sonuç bekleniyor.'
              : recFallback
                ? 'SVM şu anda kullanılamadığı için öneriler geometrik ölçümünüze göre hesaplandı.'
                : 'Öneriler ölçülen yüz oranlarınıza (geometrik analiz) göre hesaplandı.'}
          </p>
          <div className="rec-list">
            {recommendations.map((r, i) => (
              <RecommendationCard
                key={r.id}
                rank={i + 1}
                rec={r}
                catalog={catalog}
                active={r.id === selectedId}
                onTry={() => onSelect(r.id)}
              />
            ))}
          </div>
          <p className="muted small">
            Öneriler yaygın estetik ilkelere (denge ve karşıtlık) dayanır; kesin kurallar değildir. Beğendiğiniz her
            çerçeveyi katalogdan deneyebilirsiniz.
          </p>

          {shown && (
            <Collapsible title="Kullanılan yüz oranları" hint="medyan">
              <RatioTable result={shown} />
            </Collapsible>
          )}
        </div>
      ) : (
        <p className="muted small">
          Yüz şekli, yüzünüzdeki 478 noktadan hesaplanan oranlarla tahmin edilir. Aşağıdaki yönergelere uyarak kameraya
          bakın; tahmin birkaç saniye içinde burada görünür.
        </p>
      )}

      <Collapsible title="Doğru ölçüm için" defaultOpen={!hasResult}>
        <ul className="guide-list">
          {GUIDE.map((g) => (
            <li key={g}>{g}</li>
          ))}
        </ul>
      </Collapsible>

      {usesMl && (
        <p className="disclaimer">
          <strong>SVM hakkında:</strong> Model, kadın ünlü fotoğraflarından oluşan herkese açık bir veri setiyle eğitildi
          ve <strong>elmas yüz şeklini tanımaz</strong> (veri setinde yok). Model olasılık için kalibre edilmediğinden
          güven yüzdesi gösterilmez. Veri setinin test kümesindeki etiket uyumu (makro F1 ≈ 0,71) gerçek dünyadaki
          kesin doğruluk değildir; etiketler gürültülüdür ve canlı kamera performansı ölçülmemiştir.
        </p>
      )}
      <p className="disclaimer">
        Yüzdeler, yüz oranlarınızın her şeklin tanımına <strong>ne kadar benzediğini</strong> gösterir; doğrulanmış bir
        doğruluk oranı değildir. Sonuç tıbbi ya da kesin bir değerlendirme değil, yaklaşık bir tahmindir.
      </p>
    </section>
  );
}

const ML_STATUS_TEXT = {
  loading: 'SVM modeli hazırlanıyor…',
  offline: 'Sunucuya ulaşılamıyor; SVM tahmini yapılamıyor. Geometrik analiz çalışmaya devam ediyor.',
  unavailable: 'SVM modeli sunucuda kullanılamıyor. Geometrik analiz çalışmaya devam ediyor.',
};

function MlStatus({ ml }) {
  if (!ml) return null;
  const text = ML_STATUS_TEXT[ml.status];
  return (
    <>
      {text && (
        <div className={`shape-status shape-status--${ml.status === 'loading' ? 'info' : 'warn'}`} role="status">
          <span>{text}</span>
          {ml.error && ml.status !== 'loading' && <span className="muted small">{ml.error}</span>}
          {(ml.status === 'offline' || ml.status === 'unavailable') && (
            <button type="button" className="btn btn--small btn--ghost" onClick={ml.retry}>
              Tekrar dene
            </button>
          )}
        </div>
      )}
      <p className="muted small privacy-note">
        🔒 SVM için kamera görüntüsü ya da yüz noktaları gönderilmez. Yalnızca 21 geometrik oranın çok kareli medyanı
        sunucuda işlenir; kaydedilmez ve günlüğe yazılmaz. İstek her karede değil, ölçüm hazır ve değiştiğinde yapılır.
      </p>
    </>
  );
}

/** Oylar: 5 sınıfın 10 ikili karşılaştırmasında her sınıfın kazandığı karşılaştırma sayısı (en fazla 4). */
function VoteList({ votes }) {
  const rows = Object.entries(votes ?? {}).sort((a, b) => b[1] - a[1]);
  const max = rows.length - 1;
  return (
    <div className="prob-bars" aria-label="İkili karşılaştırma oyları">
      {rows.map(([k, v]) => (
        <div key={k} className="prob-row">
          <span>{shapeName(k)}</span>
          <div className="prob-track">
            <div style={{ width: `${(v / max) * 100}%` }} />
          </div>
          <span className="mono">
            {v}/{max}
          </span>
        </div>
      ))}
    </div>
  );
}

function MlResult({ ml }) {
  const r = ml?.result;
  if (!r) return null;
  return (
    <div className={ml.stale ? 'is-stale' : ''}>
      {ml.stale && <p className="stale-note">SVM sonucu <strong>son geçerli tahmindir</strong>; şu an geçerli ölçüm yok.</p>}
      <div className="shape-result">
        <span className="shape-label">SVM tahmini (5 sınıf)</span>
        <strong className="shape-name">{shapeName(r.label)}</strong>
        <span className="muted small">
          {r.samples} karenin medyanı · model {r.modelVersion}
          {ml.latency ? ` · yanıt ${Math.round(ml.latency.last)} ms` : ''}
        </span>
      </div>
      <VoteList votes={r.votes} />
      <p className="muted small">
        Çubuklar olasılık değildir: her şeklin diğer şekillerle yapılan ikili SVM karşılaştırmalarından kaçını kazandığını
        gösterir.
      </p>
    </div>
  );
}

function CompareView({ geo, geoStale, ml, recSource, onRecSourceChange }) {
  const c = geo?.classification;
  const geoLabel = c?.shape ?? null;
  const mlLabel = ml?.result?.label ?? null;
  const both = geoLabel && mlLabel;
  return (
    <>
      <div className="compare-grid">
        <div className={`compare-col${geoStale ? ' is-stale' : ''}`}>
          <span className="shape-label">Geometrik (6 sınıf)</span>
          <strong className="shape-name">{c ? shapeName(geoLabel) : '—'}</strong>
          <span className="muted small">{c ? `Prototipe benzerlik %${Math.round(c.probability * 100)}` : 'Ölçüm bekleniyor'}</span>
        </div>
        <div className={`compare-col${ml?.stale ? ' is-stale' : ''}`}>
          <span className="shape-label">SVM (5 sınıf)</span>
          <strong className="shape-name">{mlLabel ? shapeName(mlLabel) : '—'}</strong>
          <span className="muted small">
            {mlLabel ? `${ml.result.votes[mlLabel]}/${Object.keys(ml.result.votes).length - 1} ikili karşılaştırma` : ml?.status === 'ready' ? 'Sonuç bekleniyor' : 'Kullanılamıyor'}
          </span>
        </div>
      </div>
      {both && (
        <p className={`compare-verdict ${geoLabel === mlLabel ? 'is-same' : 'is-diff'}`} role="status">
          {geoLabel === mlLabel
            ? `İki yöntem aynı sonucu verdi: ${shapeName(geoLabel)}.`
            : geoLabel === 'diamond'
              ? 'Geometrik yöntem "elmas" dedi; SVM bu sınıfı tanımadığı için sonuçlar doğrudan karşılaştırılamaz.'
              : `Yöntemler farklı sonuç verdi (${shapeName(geoLabel)} ↔ ${shapeName(mlLabel)}). Yüz iki şekil arasında olabilir.`}
        </p>
      )}
      {onRecSourceChange && (
        <div className="segmented segmented--compact rec-source" role="radiogroup" aria-label="Öneri kaynağı">
          {[
            { value: 'geometric', label: 'Öneriler: geometrik' },
            { value: 'ml', label: 'Öneriler: SVM' },
          ].map((o) => (
            <label key={o.value} className={recSource === o.value ? 'is-active' : ''}>
              <input type="radio" name="rec-source" value={o.value} checked={recSource === o.value} onChange={() => onRecSourceChange(o.value)} />
              {o.label}
            </label>
          ))}
        </div>
      )}
    </>
  );
}

function StatusLine({ state }) {
  if (!state) return null;
  const tone = state.status === 'ready' ? 'ok' : state.status === 'collecting' ? 'info' : 'warn';
  return (
    <div className={`shape-status shape-status--${tone}`} role="status">
      <span>{state.message}</span>
      {state.status === 'collecting' && (
        <div className="progress" role="progressbar" aria-label="Ölçüm ilerlemesi" aria-valuenow={Math.round(state.progress * 100)} aria-valuemin={0} aria-valuemax={100}>
          <div style={{ width: `${state.progress * 100}%` }} />
        </div>
      )}
      {state.mouth !== null && state.mouth !== undefined && state.status === 'mouth' && (
        <span className="muted small">
          Ağız açıklığı: {state.mouth.toFixed(3)} (uyarı &gt; {ESTIMATOR_DEFAULTS.mouthEnter}, devam &lt;{' '}
          {ESTIMATOR_DEFAULTS.mouthExit})
        </span>
      )}
      {state.forehead !== null && state.forehead !== undefined && state.status === 'forehead' && (
        <span className="muted small">Alın görünürlüğü (ten benzerliği): {pct(state.forehead)}</span>
      )}
    </div>
  );
}

function ShapeResult({ result }) {
  const { classification: c } = result;
  const [first, second] = c.ranking;
  const confident = c.probability >= 0.6 && c.margin >= 0.3;

  return (
    <>
      <div className="shape-result">
        <span className="shape-label">Yaklaşık yüz şekli</span>
        <strong className="shape-name">{confident ? first.name : `${first.name} / ${second.name}`}</strong>
        <span className="muted small">
          {confident
            ? `Prototipe benzerlik ${pct(first.probability)} · ${result.samples} kare`
            : `İki şekil arasında: ${first.name} ${pct(first.probability)}, ${second.name} ${pct(second.probability)}`}
        </span>
      </div>

      <div className="prob-bars" aria-label="Şekillere benzerlik">
        {c.ranking.map((r) => (
          <div key={r.shape} className="prob-row">
            <span>{r.name}</span>
            <div className="prob-track">
              <div style={{ width: `${r.probability * 100}%` }} />
            </div>
            <span className="mono">{pct(r.probability)}</span>
          </div>
        ))}
      </div>
    </>
  );
}

function RatioTable({ result }) {
  const rows = explainRatios(result.ratios);
  return (
    <dl className="kv kv--3">
      <div className="kv-row kv-head">
        <dt />
        <dd>siz</dd>
        <dd>ortalama</dd>
        <dd>yorum</dd>
      </div>
      {rows.map((r) => (
        <div key={r.key} className="kv-row">
          <dt>{r.label}</dt>
          <dd>
            {r.value.toFixed(r.digits)}
            {r.unit}
          </dd>
          <dd>
            {r.average.toFixed(r.digits)}
            {r.unit}
          </dd>
          <dd className={r.level ? 'is-good' : ''}>{r.text}</dd>
        </div>
      ))}
    </dl>
  );
}

function RecommendationCard({ rank, rec, catalog, active, onTry }) {
  const glasses = catalog.find((g) => g.id === rec.id) ?? GLASSES.find((g) => g.id === rec.id);
  return (
    <article className={`rec-card ${active ? 'is-active' : ''}`}>
      {glasses && <img src={glasses.src} alt="" className="rec-thumb" />}
      <div className="rec-body">
        <div className="rec-head">
          <strong>
            {rank}. {rec.name}
          </strong>
          <span className="rec-score" title="Öneri puanı (0–100)">
            {rec.score}/100
          </span>
        </div>
        <ul>
          {rec.reasons.map((t) => (
            <li key={t}>{t}</li>
          ))}
          {rec.cautions.map((t) => (
            <li key={t} className="muted">
              Dikkat: {t}
            </li>
          ))}
        </ul>
        <button className="btn btn--small" onClick={onTry} disabled={active}>
          {active ? 'Deneniyor' : 'Dene'}
        </button>
      </div>
    </article>
  );
}

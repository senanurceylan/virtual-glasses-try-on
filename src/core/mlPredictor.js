// SVM tahmin isteklerini yöneten, React'ten bağımsız denetleyici (Aşama 14).
//
// - Ne zaman istek gönderileceğine shouldRequest() karar verir (her karede değil).
// - Her isteğe artan sıra numarası (seq) ve pencerenin dönemi (epoch) eklenir. Yanıt geldiğinde ikisi de hâlâ
//   güncel değilse yanıt ATILIR: sırası değişmiş, gecikmiş ya da önceki kişiye ait yanıt gösterilmez.
// - Yeni istek gönderilmeden önce devam eden istek iptal edilir (AbortController).
// - Gerçek API gecikmesi (istek → yanıt, ms) ölçülür.

import { isCurrentResponse, ML_POLICY, shouldRequest } from './mlFeatureWindow.js';

const LATENCY_KEEP = 50;

const quantile = (a, q) => {
  if (!a.length) return null;
  const s = [...a].sort((x, y) => x - y);
  return s[Math.min(s.length - 1, Math.floor(q * s.length))];
};

export class MlPredictor {
  /**
   * @param client   { mlPredict(features, version, {signal}) → Promise }
   * @param onChange (patch) => void   görünüm güncellemesi (React setState vb.)
   * @param onVersionMismatch () => void  sunucu 409 döndürdüğünde (model değişti)
   */
  constructor({ client, onChange, onVersionMismatch = () => {}, policy = ML_POLICY, now = () => performance.now(), clock = () => Date.now() }) {
    this.client = client;
    this.onChange = onChange;
    this.onVersionMismatch = onVersionMismatch;
    this.policy = policy;
    this.now = now;
    this.clock = clock;
    this.version = null;
    this.seq = 0;
    this.epoch = 0;
    this.inFlight = null;
    this.last = null;
    this.result = null;
    this.latencies = [];
    this.counts = { sent: 0, ok: 0, ignored: 0, failed: 0 };
  }

  setVersion(version) {
    this.version = version;
    this.last = null;
  }

  latency() {
    if (!this.latencies.length) return null;
    return {
      last: this.latencies[this.latencies.length - 1],
      median: quantile(this.latencies, 0.5),
      p95: quantile(this.latencies, 0.95),
      n: this.latencies.length,
    };
  }

  /**
   * Periyodik çağrılır.
   * @param s { geoStatus, features (medyan ya da null), epoch, samples }
   * @returns {{ send, reason }}
   */
  tick({ geoStatus, features, epoch, samples }) {
    if (epoch !== this.epoch) {
      // Tahminci sıfırlandı: önceki dönemin sonucu ve devam eden isteği geçersiz.
      this.epoch = epoch;
      this.result = null;
      this.last = null;
      this.abort();
      this.onChange({ result: null, stale: false });
    }
    const stale = Boolean(this.result && geoStatus !== 'ready');
    if (this.result && stale !== this.staleShown) {
      this.staleShown = stale;
      this.onChange({ stale });
    }
    const decision = shouldRequest({ now: this.now(), geoStatus, features, inFlight: Boolean(this.inFlight), last: this.last }, this.policy);
    if (decision.send) this.send(features, epoch, samples);
    return decision;
  }

  send(features, epoch, samples) {
    const seq = ++this.seq;
    const controller = new AbortController();
    this.inFlight = controller;
    this.counts.sent += 1;
    const t0 = this.now();
    return this.client
      .mlPredict(features, this.version, { signal: controller.signal })
      .then((res) => {
        this.latencies.push(this.now() - t0);
        if (this.latencies.length > LATENCY_KEEP) this.latencies.shift();
        if (!isCurrentResponse({ seq, epoch }, { seq: this.seq, epoch: this.epoch })) {
          this.counts.ignored += 1;
          this.onChange({ counts: { ...this.counts }, latency: this.latency() });
          return;
        }
        this.counts.ok += 1;
        this.last = { at: this.now(), features, error: false };
        this.result = { label: res.label, votes: res.votes, pairwise: res.pairwise, modelVersion: res.model_version, samples, at: this.clock(), epoch };
        this.staleShown = false;
        this.onChange({ result: this.result, stale: false, error: null, counts: { ...this.counts }, latency: this.latency() });
      })
      .catch((err) => {
        if (err?.status === -1) return; // iptal edildi (yerine yenisi geldi ya da dönem değişti)
        this.counts.failed += 1;
        if (err?.status === 409) {
          this.onChange({ counts: { ...this.counts } });
          this.onVersionMismatch();
          return;
        }
        this.last = { at: this.now(), features, error: true };
        const status = err?.status === 0 ? 'offline' : err?.status === 503 ? 'unavailable' : undefined;
        this.onChange({ error: err?.message ?? 'Bilinmeyen hata', counts: { ...this.counts }, ...(status ? { status } : {}) });
      })
      .finally(() => {
        if (this.inFlight === controller) this.inFlight = null;
      });
  }

  abort() {
    this.inFlight?.abort();
    this.inFlight = null;
  }

  /** Mod kapatılınca: devam eden istek iptal, sonuç ve son istek bilgisi silinir (sayaçlar korunur). */
  reset() {
    this.abort();
    this.result = null;
    this.last = null;
    this.staleShown = false;
  }
}

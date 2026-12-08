// Aşama 14: SVM istek denetleyicisi — gecikmeli/sırası değişmiş yanıtlar, dönem değişimi, iptal, hatalar,
// gecikme ölçümü. Gerçek ağ yerine yanıtları elle çözülen sahte bir istemci kullanılır.
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '../src/api/client.js';
import { ML_FEATURES } from '../src/core/faceShapeFeatures.js';
import { MlPredictor } from '../src/core/mlPredictor.js';

const feats = (v = 1) => Object.fromEntries(ML_FEATURES.map((k) => [k, k === 'A' ? 130 * v : 0.8 * v]));
const reply = (label) => ({ label, votes: { heart: 0, oblong: 0, oval: 4, round: 0, square: 0 }, pairwise: [], model_version: 'v1' });

/** Her çağrıda çözülmeyi bekleyen bir söz döndürür; testte resolve/reject elle çağrılır. */
function fakeClient() {
  const calls = [];
  return {
    calls,
    mlPredict: vi.fn((features, version, { signal }) => {
      let resolve;
      let reject;
      const p = new Promise((res, rej) => {
        resolve = res;
        reject = rej;
      });
      signal.addEventListener('abort', () => reject(new ApiError('İstek iptal edildi.', -1)));
      calls.push({ features, version, signal, resolve, reject });
      return p;
    }),
  };
}

function setup(policy = { minIntervalMs: 0, minRelativeChange: 0, retryAfterErrorMs: 1000 }) {
  const client = fakeClient();
  let t = 0;
  const state = {};
  const onVersionMismatch = vi.fn();
  const p = new MlPredictor({ client, policy, onChange: (patch) => Object.assign(state, patch), onVersionMismatch, now: () => t, clock: () => 0 });
  p.setVersion('v1');
  return { p, client, state, onVersionMismatch, advance: (ms) => (t += ms) };
}
const flush = () => new Promise((r) => setTimeout(r, 0));

describe('MlPredictor', () => {
  it('ölçüm hazırken bir istek gönderir, yanıtı ve gerçek gecikmeyi kaydeder', async () => {
    const { p, client, state, advance } = setup();
    expect(p.tick({ geoStatus: 'collecting', features: feats(), epoch: 0, samples: 40 }).send).toBe(false);
    expect(p.tick({ geoStatus: 'ready', features: feats(), epoch: 0, samples: 40 }).send).toBe(true);
    expect(client.calls).toHaveLength(1);
    expect(client.calls[0].version).toBe('v1');
    // devam eden istek varken yenisi gönderilmez
    expect(p.tick({ geoStatus: 'ready', features: feats(2), epoch: 0, samples: 40 }).reason).toBe('in-flight');
    advance(37);
    client.calls[0].resolve(reply('oval'));
    await flush();
    expect(state.result.label).toBe('oval');
    expect(state.result.samples).toBe(40);
    expect(state.latency).toMatchObject({ last: 37, median: 37, n: 1 });
    expect(state.counts).toMatchObject({ sent: 1, ok: 1, ignored: 0 });
  });

  it('dönem değişince (tahminci sıfırlandı) eski istek iptal edilir, geç gelen yanıt gösterilmez', async () => {
    const { p, client, state } = setup();
    p.tick({ geoStatus: 'ready', features: feats(), epoch: 0, samples: 40 });
    const old = client.calls[0];
    p.tick({ geoStatus: 'collecting', features: null, epoch: 1, samples: 0 });
    expect(old.signal.aborted).toBe(true);
    old.resolve(reply('heart')); // iptal edilmesine rağmen geç gelirse
    await flush();
    expect(state.result).toBeNull();
  });

  it('sırası değişmiş yanıt atılır: yalnızca en son isteğin sonucu gösterilir', async () => {
    const { p, client, state } = setup();
    // İlk isteği iptal etmeyen bir istemci gibi davranmak için sinyali yok sayan bir yanıt kurgusu:
    p.tick({ geoStatus: 'ready', features: feats(), epoch: 0, samples: 40 });
    const first = client.calls[0];
    p.inFlight = null; // (ör. ağ katmanı iptali uygulamadı) ikinci istek gönderilsin
    p.tick({ geoStatus: 'ready', features: feats(1.5), epoch: 0, samples: 50 });
    const second = client.calls[1];
    second.resolve(reply('square'));
    await flush();
    first.resolve(reply('round')); // eski istek sonradan geliyor
    await flush();
    expect(state.result.label).toBe('square');
    expect(state.counts.ignored).toBe(1);
  });

  it('ölçüm geçici olarak bozulursa sonuç "eski" (stale) işaretlenir', async () => {
    const { p, client, state } = setup();
    p.tick({ geoStatus: 'ready', features: feats(), epoch: 0, samples: 40 });
    client.calls[0].resolve(reply('oval'));
    await flush();
    p.tick({ geoStatus: 'pose', features: feats(), epoch: 0, samples: 40 });
    expect(state.stale).toBe(true);
    expect(state.result.label).toBe('oval');
  });

  it('bağlantı hatasında offline, 503’te unavailable; hata sonrası bekleme uygulanır', async () => {
    const { p, client, state, advance } = setup();
    p.tick({ geoStatus: 'ready', features: feats(), epoch: 0, samples: 40 });
    client.calls[0].reject(new ApiError('Sunucuya ulaşılamadı.', 0));
    await flush();
    expect(state.status).toBe('offline');
    expect(p.tick({ geoStatus: 'ready', features: feats(), epoch: 0, samples: 40 }).reason).toBe('backoff');
    advance(1000);
    p.tick({ geoStatus: 'ready', features: feats(), epoch: 0, samples: 40 });
    client.calls[1].reject(new ApiError('Model dosyası bulunamadı.', 503));
    await flush();
    expect(state.status).toBe('unavailable');
    expect(state.counts.failed).toBe(2);
  });

  it('409 (sunucudaki model sürümü değişti) model bilgisinin yeniden yüklenmesini ister', async () => {
    const { p, client, onVersionMismatch } = setup();
    p.tick({ geoStatus: 'ready', features: feats(), epoch: 0, samples: 40 });
    client.calls[0].reject(new ApiError('Model sürümü uyuşmuyor', 409));
    await flush();
    expect(onVersionMismatch).toHaveBeenCalledOnce();
  });

  it('reset devam eden isteği iptal eder ve sonucu siler', () => {
    const { p, client } = setup();
    p.tick({ geoStatus: 'ready', features: feats(), epoch: 0, samples: 40 });
    p.reset();
    expect(client.calls[0].signal.aborted).toBe(true);
    expect(p.result).toBeNull();
    expect(p.inFlight).toBeNull();
  });
});

describe('Gizlilik: SVM isteğinin gövdesi', () => {
  it('yalnızca 21 özellik ve model sürümü gönderilir; görüntü ya da yüz noktası yoktur', async () => {
    const { api } = await import('../src/api/client.js');
    const calls = [];
    const fetchImpl = async (url, init) => {
      calls.push({ url, init });
      return { ok: true, status: 200, json: async () => reply('oval') };
    };
    await api.mlPredict(feats(), 'v1', { fetchImpl });
    expect(calls).toHaveLength(1);
    expect(calls[0].url).toBe('/api/ml/face-shape/predict');
    const body = JSON.parse(calls[0].init.body);
    expect(Object.keys(body).sort()).toEqual(['features', 'model_version']);
    expect(Object.keys(body.features).sort()).toEqual([...ML_FEATURES].sort());
    expect(Object.values(body.features).every((v) => typeof v === 'number')).toBe(true);
    expect(calls[0].init.body.length).toBeLessThan(1000); // görüntü/nokta dizisi taşımaz
  });
});

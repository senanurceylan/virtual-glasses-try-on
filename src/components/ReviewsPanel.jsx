import { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client.js';
import { ratingLabel } from '../core/catalogData.js';

const COMMENT_MAX = 1000;
const STAR_LABELS = ['Çok kötü', 'Kötü', 'Orta', 'İyi', 'Çok iyi'];

const dateFmt = new Intl.DateTimeFormat('tr-TR', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });

/** Puan seçici: 1–5 yıldız, klavye ile de seçilebilir (radio grubu). */
export function StarInput({ value, onChange, disabled }) {
  return (
    <div className="star-input" role="radiogroup" aria-label="Puan (1–5 yıldız)">
      {[1, 2, 3, 4, 5].map((n) => (
        <label key={n} className={`star ${n <= value ? 'is-on' : ''}`} title={`${n} — ${STAR_LABELS[n - 1]}`}>
          <input type="radio" name="rating" value={n} checked={value === n} disabled={disabled} onChange={() => onChange(n)} />
          <span aria-hidden>★</span>
          <span className="visually-hidden">
            {n} yıldız — {STAR_LABELS[n - 1]}
          </span>
        </label>
      ))}
    </div>
  );
}

export function Stars({ value }) {
  return (
    <span className="stars" aria-label={`${value} / 5`}>
      {'★'.repeat(value)}
      <span className="stars-off">{'★'.repeat(5 - value)}</span>
    </span>
  );
}

/**
 * Seçili gözlüğün değerlendirmeleri: ortalama puan, son yorumlar ve puan/yorum formu.
 * Yorumlar yalnızca gözlük değişince yüklenir (kamera karelerinden bağımsız).
 * Kimlik bilgisi istenmez; kamera görüntüsü ya da yüz verisi gönderilmez.
 */
export function ReviewsPanel({ glasses, backendStatus, rating, onRated }) {
  const online = backendStatus === 'online';
  const slug = glasses.id;
  const [list, setList] = useState({ status: 'idle', items: [], error: null });
  const [form, setForm] = useState({ rating: 0, comment: '' });
  const [send, setSend] = useState({ status: 'idle', message: null });

  const loadReviews = useCallback(async () => {
    setList((l) => ({ ...l, status: 'loading', error: null }));
    try {
      const data = await api.reviews(slug, { limit: 5 });
      setList({ status: 'ready', items: data.items, error: null });
      onRated?.(slug, data.rating);
    } catch (err) {
      setList({ status: 'error', items: [], error: err.message });
    }
  }, [slug, onRated]);

  useEffect(() => {
    setForm({ rating: 0, comment: '' });
    setSend({ status: 'idle', message: null });
    if (online) loadReviews();
    else setList({ status: 'idle', items: [], error: null });
  }, [online, loadReviews]);

  const submit = async (e) => {
    e.preventDefault();
    if (!form.rating) {
      setSend({ status: 'error', message: 'Lütfen 1 ile 5 arasında bir puan seçin.' });
      return;
    }
    setSend({ status: 'sending', message: null });
    try {
      const res = await api.postReview(slug, form);
      onRated?.(slug, res.rating);
      setList((l) => ({ status: 'ready', items: [res.review, ...l.items].slice(0, 5), error: null }));
      setForm({ rating: 0, comment: '' });
      setSend({ status: 'sent', message: 'Teşekkürler! Değerlendirmeniz kaydedildi.' });
    } catch (err) {
      setSend({ status: 'error', message: err.message });
    }
  };

  const remaining = COMMENT_MAX - form.comment.length;
  const busy = send.status === 'sending';

  return (
    <section className="card reviews" aria-labelledby="reviews-title">
      <div className="reviews-head">
        <h2 id="reviews-title">Değerlendirmeler — {glasses.name}</h2>
        {online && rating && <span className="reviews-summary">{ratingLabel(rating)}</span>}
      </div>

      {!online ? (
        <p className="muted small">
          {backendStatus === 'loading'
            ? 'Değerlendirmeler yükleniyor…'
            : 'Sunucuya bağlanılamadığı için puanlar ve yorumlar şu an gösterilemiyor.'}
        </p>
      ) : (
        <div className="reviews-body">
          <form className="review-form" onSubmit={submit} noValidate>
            <span className="review-label">Bu çerçeveye puanınız</span>
            <StarInput value={form.rating} disabled={busy} onChange={(n) => setForm((f) => ({ ...f, rating: n }))} />
            <label className="review-label" htmlFor="review-comment">
              Yorumunuz <span className="muted">(isteğe bağlı)</span>
            </label>
            <textarea
              id="review-comment"
              rows={3}
              maxLength={COMMENT_MAX}
              value={form.comment}
              disabled={busy}
              placeholder="Örn. Yüzüme iyi oturdu, 3D modda da doğal görünüyor."
              onChange={(e) => setForm((f) => ({ ...f, comment: e.target.value }))}
            />
            <div className="review-actions">
              <span className="muted small">{remaining} karakter kaldı · ad veya e-posta istenmez</span>
              <button type="submit" className="btn btn--sm" disabled={busy}>
                {busy ? 'Gönderiliyor…' : 'Gönder'}
              </button>
            </div>
            {send.message && (
              <p className={send.status === 'error' ? 'error-text' : 'ok-text'} role={send.status === 'error' ? 'alert' : 'status'}>
                {send.message}
              </p>
            )}
          </form>

          <div className="review-list">
            {list.status === 'loading' && <p className="muted small">Yorumlar yükleniyor…</p>}
            {list.status === 'error' && <p className="error-text">{list.error}</p>}
            {list.status === 'ready' && !list.items.length && (
              <p className="muted small">Bu çerçeve için henüz yorum yok. İlk değerlendiren siz olun.</p>
            )}
            <ul>
              {list.items.map((r) => (
                <li key={r.id} className="review-item">
                  <div className="review-meta">
                    <Stars value={r.rating} />
                    <time className="muted small" dateTime={r.created_at}>
                      {dateFmt.format(new Date(r.created_at))}
                    </time>
                  </div>
                  {r.comment ? <p>{r.comment}</p> : <p className="muted small">Yorum yazılmadı.</p>}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </section>
  );
}

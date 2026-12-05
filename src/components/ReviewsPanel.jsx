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

export function formatDate(iso) {
  return dateFmt.format(new Date(iso));
}

/** Puan + yorum formu (yeni değerlendirme ya da düzenleme). */
export function ReviewForm({ initial, submitLabel, busy, message, onSubmit, onCancel }) {
  const [form, setForm] = useState(() => ({ rating: initial?.rating ?? 0, comment: initial?.comment ?? '' }));
  const [error, setError] = useState(null);
  const remaining = COMMENT_MAX - form.comment.length;

  const submit = async (e) => {
    e.preventDefault();
    if (!form.rating) {
      setError('Lütfen 1 ile 5 arasında bir puan seçin.');
      return;
    }
    setError(null);
    if ((await onSubmit(form)) && !initial) setForm({ rating: 0, comment: '' });
  };

  const shown = error ? { status: 'error', message: error } : message;
  return (
    <form className="review-form" onSubmit={submit} noValidate>
      <span className="review-label">{initial ? 'Puanınızı düzenleyin' : 'Bu çerçeveye puanınız'}</span>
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
        <span className="muted small">{remaining} karakter kaldı</span>
        <span className="review-buttons">
          {onCancel && (
            <button type="button" className="btn btn--ghost btn--sm" onClick={onCancel} disabled={busy}>
              Vazgeç
            </button>
          )}
          <button type="submit" className="btn btn--sm" disabled={busy}>
            {busy ? 'Gönderiliyor…' : submitLabel}
          </button>
        </span>
      </div>
      {shown?.message && (
        <p className={shown.status === 'error' ? 'error-text' : 'ok-text'} role={shown.status === 'error' ? 'alert' : 'status'}>
          {shown.message}
        </p>
      )}
    </form>
  );
}

/** Favori düğmesi: misafir tıklarsa giriş penceresi açılır. */
export function FavoriteButton({ active, onToggle, disabled }) {
  return (
    <button
      type="button"
      className={`fav-btn ${active ? 'is-on' : ''}`}
      aria-pressed={active}
      onClick={onToggle}
      disabled={disabled}
      title={active ? 'Favorilerden çıkar' : 'Favorilere ekle'}
    >
      <span aria-hidden>{active ? '♥' : '♡'}</span> {active ? 'Favorilerde' : 'Favorilere ekle'}
    </button>
  );
}

/**
 * Seçili gözlüğün değerlendirmeleri: ortalama puan, son yorumlar, favori düğmesi ve
 * (giriş yapmış kullanıcı için) puan/yorum formu ya da kendi değerlendirmesi (düzenle / sil).
 * Misafirler yorumları okuyabilir; yazmak için giriş istenir. Yorumlar yalnızca gözlük ya da oturum
 * değişince yüklenir (kamera karelerinden bağımsız). Kamera görüntüsü ya da yüz verisi gönderilmez.
 *
 * user          : oturumdaki kullanıcı ya da null (misafir)
 * isFavorite    : bu gözlük favorilerde mi
 * onToggleFavorite, onRequireLogin, onAuthError : App'ten gelen hesap işlemleri
 */
export function ReviewsPanel({
  glasses,
  backendStatus,
  rating,
  onRated,
  user = null,
  isFavorite = false,
  onToggleFavorite,
  onRequireLogin,
  onAuthError,
}) {
  const online = backendStatus === 'online';
  const slug = glasses.id;
  const userId = user?.id ?? null;
  const [list, setList] = useState({ status: 'idle', items: [], error: null });
  const [mine, setMine] = useState(null);
  const [editing, setEditing] = useState(false);
  const [send, setSend] = useState({ status: 'idle', message: null });
  const [favError, setFavError] = useState(null);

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

  const loadMine = useCallback(async () => {
    if (!userId) {
      setMine(null);
      return;
    }
    try {
      setMine(await api.myReview(slug));
    } catch (err) {
      onAuthError?.(err);
      setMine(null);
    }
  }, [slug, userId, onAuthError]);

  useEffect(() => {
    setSend({ status: 'idle', message: null });
    setEditing(false);
    setFavError(null);
    if (online) {
      loadReviews();
      loadMine();
    } else {
      setList({ status: 'idle', items: [], error: null });
      setMine(null);
    }
  }, [online, loadReviews, loadMine]);

  const run = async (action, okMessage) => {
    setSend({ status: 'sending', message: null });
    try {
      const res = await action();
      if (res?.rating) onRated?.(slug, res.rating);
      setSend({ status: 'sent', message: okMessage });
      setEditing(false);
      await Promise.all([loadReviews(), loadMine()]);
      return true;
    } catch (err) {
      onAuthError?.(err);
      setSend({ status: 'error', message: err.message });
      return false;
    }
  };

  const create = (form) => run(() => api.postReview(slug, form), 'Teşekkürler! Değerlendirmeniz kaydedildi.');
  const update = (form) => run(() => api.updateReview(mine.id, form), 'Değerlendirmeniz güncellendi.');
  const remove = () => {
    if (!window.confirm('Değerlendirmeniz silinsin mi? Bu işlem geri alınamaz.')) return;
    run(() => api.deleteReview(mine.id), 'Değerlendirmeniz silindi.');
  };

  const toggleFavorite = async () => {
    if (!user) {
      onRequireLogin?.('login');
      return;
    }
    setFavError(null);
    try {
      await onToggleFavorite?.(slug);
    } catch (err) {
      onAuthError?.(err);
      setFavError(err.message);
    }
  };

  const busy = send.status === 'sending';

  let writer;
  if (!user) {
    writer = (
      <div className="review-login">
        <p className="muted small">Puan vermek ve yorum yazmak için giriş yapın. Yorumları misafir olarak okuyabilirsiniz.</p>
        <div className="review-buttons">
          <button type="button" className="btn btn--sm" onClick={() => onRequireLogin?.('login')}>
            Giriş yap
          </button>
          <button type="button" className="btn btn--ghost btn--sm" onClick={() => onRequireLogin?.('register')}>
            Kayıt ol
          </button>
        </div>
      </div>
    );
  } else if (mine && editing) {
    writer = (
      <ReviewForm
        key={`edit-${mine.id}`}
        initial={mine}
        submitLabel="Kaydet"
        busy={busy}
        message={send}
        onSubmit={update}
        onCancel={() => setEditing(false)}
      />
    );
  } else if (mine) {
    writer = (
      <div className="review-mine">
        <span className="review-label">Değerlendirmeniz</span>
        <Stars value={mine.rating} />
        {mine.comment ? <p>{mine.comment}</p> : <p className="muted small">Yorum yazmadınız.</p>}
        <div className="review-buttons">
          <button
            type="button"
            className="btn btn--ghost btn--sm"
            onClick={() => {
              setSend({ status: 'idle', message: null });
              setEditing(true);
            }}
            disabled={busy}
          >
            Düzenle
          </button>
          <button type="button" className="btn btn--danger btn--sm" onClick={remove} disabled={busy}>
            Sil
          </button>
        </div>
        {send.message && (
          <p className={send.status === 'error' ? 'error-text' : 'ok-text'} role={send.status === 'error' ? 'alert' : 'status'}>
            {send.message}
          </p>
        )}
      </div>
    );
  } else {
    writer = <ReviewForm key={`new-${slug}`} submitLabel="Gönder" busy={busy} message={send} onSubmit={create} />;
  }

  return (
    <section className="card reviews" aria-labelledby="reviews-title">
      <div className="reviews-head">
        <h2 id="reviews-title">Değerlendirmeler — {glasses.name}</h2>
        <span className="reviews-head-right">
          {online && rating && <span className="reviews-summary">{ratingLabel(rating)}</span>}
          {online && <FavoriteButton active={Boolean(user) && isFavorite} onToggle={toggleFavorite} />}
        </span>
      </div>
      {favError && (
        <p className="error-text" role="alert">
          {favError}
        </p>
      )}

      {!online ? (
        <p className="muted small">
          {backendStatus === 'loading'
            ? 'Değerlendirmeler yükleniyor…'
            : 'Sunucuya bağlanılamadığı için puanlar ve yorumlar şu an gösterilemiyor.'}
        </p>
      ) : (
        <div className="reviews-body">
          {writer}
          <div className="review-list">
            {list.status === 'loading' && <p className="muted small">Yorumlar yükleniyor…</p>}
            {list.status === 'error' && <p className="error-text">{list.error}</p>}
            {list.status === 'ready' && !list.items.length && (
              <p className="muted small">Bu çerçeve için henüz yorum yok. İlk değerlendiren siz olun.</p>
            )}
            <ul>
              {list.items.map((r) => (
                <li key={r.id} className={`review-item ${r.mine ? 'is-mine' : ''}`}>
                  <div className="review-meta">
                    <span>
                      <Stars value={r.rating} /> <span className="review-author">{r.author}</span>
                      {r.mine && <span className="muted small"> (siz)</span>}
                    </span>
                    <time className="muted small" dateTime={r.created_at}>
                      {formatDate(r.created_at)}
                      {r.updated_at && ' · düzenlendi'}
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

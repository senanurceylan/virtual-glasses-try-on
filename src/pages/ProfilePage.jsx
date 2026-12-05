import { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client.js';
import { ratingLabel } from '../core/catalogData.js';
import { formatDate, Stars } from '../components/ReviewsPanel.jsx';

const ROLE_LABEL = { admin: 'Yönetici', user: 'Kullanıcı' };

/** Profil içeriği (veri hazırken). Ayrı tutuldu: sunucusuz test edilebilsin. */
export function ProfileView({ profile, onTry, onRemoveFavorite, onDeleteReview, busyId }) {
  const { user, favorites, reviews } = profile;
  return (
    <div className="page-grid">
      <section className="card" aria-labelledby="profile-title">
        <h2 id="profile-title">Profilim</h2>
        <dl className="profile-kv">
          <dt>Ad</dt>
          <dd>{user.display_name}</dd>
          <dt>E-posta</dt>
          <dd>{user.email}</dd>
          <dt>Rol</dt>
          <dd>{ROLE_LABEL[user.role] ?? user.role}</dd>
          <dt>Üyelik</dt>
          <dd>{formatDate(user.created_at)}</dd>
        </dl>
        <p className="muted small">
          Hesabınızda yalnızca bu bilgiler, favorileriniz ve değerlendirmeleriniz tutulur. Kamera görüntüsü, yüz
          noktaları ve yüz şekli sonucu sunucuya gönderilmez.
        </p>
      </section>

      <section className="card" aria-labelledby="fav-title">
        <h2 id="fav-title">Favori gözlüklerim ({favorites.length})</h2>
        {!favorites.length ? (
          <p className="muted small">Henüz favoriniz yok. Deneme ekranında bir gözlüğün yanındaki ♡ düğmesine basın.</p>
        ) : (
          <ul className="profile-favs">
            {favorites.map((g) => (
              <li key={g.slug} className="profile-fav">
                <img src={g.image_path} alt="" />
                <div>
                  <strong>{g.name}</strong>
                  <span className="muted small">{ratingLabel(g.rating)}</span>
                </div>
                <div className="review-buttons">
                  <button type="button" className="btn btn--sm" onClick={() => onTry(g.slug)}>
                    Dene
                  </button>
                  <button
                    type="button"
                    className="btn btn--ghost btn--sm"
                    onClick={() => onRemoveFavorite(g.slug)}
                    disabled={busyId === g.slug}
                    aria-label={`${g.name} favorilerden çıkar`}
                  >
                    Çıkar
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card page-wide" aria-labelledby="my-reviews-title">
        <h2 id="my-reviews-title">Değerlendirmelerim ({reviews.length})</h2>
        {!reviews.length ? (
          <p className="muted small">Henüz değerlendirme yazmadınız.</p>
        ) : (
          <ul className="review-list-plain">
            {reviews.map((r) => (
              <li key={r.id} className="review-item">
                <div className="review-meta">
                  <span>
                    <Stars value={r.rating} /> <strong>{r.glasses_name}</strong>
                    {!r.glasses_active && <span className="tag tag--muted">katalogdan kaldırıldı</span>}
                  </span>
                  <time className="muted small" dateTime={r.created_at}>
                    {formatDate(r.created_at)}
                    {r.updated_at && ' · düzenlendi'}
                  </time>
                </div>
                {r.comment ? <p>{r.comment}</p> : <p className="muted small">Yorum yazılmadı.</p>}
                <div className="review-buttons">
                  {r.glasses_active && (
                    <button type="button" className="btn btn--ghost btn--sm" onClick={() => onTry(r.glasses_slug)}>
                      Düzenlemek için aç
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn btn--danger btn--sm"
                    onClick={() => onDeleteReview(r.id)}
                    disabled={busyId === r.id}
                  >
                    Sil
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

/**
 * Profil sayfası: hesap bilgisi, favoriler ve kendi değerlendirmeleri.
 * onTry(slug): gözlüğü seçip deneme ekranına döner.
 */
export function ProfilePage({ auth, onTry, onRatingsChanged }) {
  const [state, setState] = useState({ status: 'loading', profile: null, error: null });
  const [busyId, setBusyId] = useState(null);
  const { handleAuthError, reloadFavorites, user } = auth;

  const load = useCallback(async () => {
    try {
      setState({ status: 'ready', profile: await api.profile(), error: null });
    } catch (err) {
      handleAuthError(err);
      setState({ status: 'error', profile: null, error: err.message });
    }
  }, [handleAuthError]);

  useEffect(() => {
    if (user) load();
  }, [user, load]);

  if (!user) return <p className="card muted">Profilinizi görmek için giriş yapın.</p>;
  if (state.status === 'loading') return <p className="card muted">Profil yükleniyor…</p>;
  if (state.status === 'error') return <p className="card error-text">{state.error}</p>;

  const act = async (id, action) => {
    setBusyId(id);
    try {
      await action();
      await load();
    } catch (err) {
      handleAuthError(err);
      setState((s) => ({ ...s, error: err.message }));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      {state.error && <p className="error-text">{state.error}</p>}
      <ProfileView
        profile={state.profile}
        busyId={busyId}
        onTry={onTry}
        onRemoveFavorite={(slug) =>
          act(slug, async () => {
            await api.removeFavorite(slug);
            await reloadFavorites();
          })
        }
        onDeleteReview={(id) => {
          if (!window.confirm('Değerlendirme silinsin mi? Bu işlem geri alınamaz.')) return;
          act(id, async () => {
            await api.deleteReview(id);
            onRatingsChanged?.();
          });
        }}
      />
    </>
  );
}

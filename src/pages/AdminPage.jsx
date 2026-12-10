import { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client.js';
import { formatDate, Stars } from '../components/ReviewsPanel.jsx';
import { emptyForm, fieldKey, formToPayload, glassesToForm, NUMBER_FIELDS, slugify } from '../core/adminCatalog.js';
import { ratingLabel } from '../core/catalogData.js';

const TABS = [
  ['overview', 'Genel bakış'],
  ['catalog', 'Katalog'],
  ['users', 'Kullanıcılar'],
  ['reviews', 'Yorumlar'],
];

/** API çağrısını durum ile saran küçük yardımcı (yükleniyor / hata / veri). */
function useLoad(fn, deps, onAuthError) {
  const [state, setState] = useState({ status: 'loading', data: null, error: null });
  const load = useCallback(async () => {
    setState((s) => ({ ...s, status: 'loading', error: null }));
    try {
      setState({ status: 'ready', data: await fn(), error: null });
    } catch (err) {
      onAuthError?.(err);
      setState({ status: 'error', data: null, error: err.message });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => {
    load();
  }, [load]);
  return [state, load];
}

function Loading({ state, children }) {
  if (state.status === 'error') return <p className="error-text">{state.error}</p>;
  if (!state.data) return <p className="muted small">Yükleniyor…</p>;
  return children(state.data);
}

// ---------------------------------------------------------------- Genel bakış

export function StatsView({ stats }) {
  const tiles = [
    ['Kullanıcı', stats.users_total, `${stats.users_active} etkin · ${stats.admins} yönetici`],
    ['Gözlük', stats.glasses_total, `${stats.glasses_active} katalogda`],
    ['Değerlendirme', stats.reviews_total, `${stats.favorites_total} favori kaydı`],
    ['Ortalama puan', stats.average_rating === null ? '–' : stats.average_rating.toFixed(2), 'tüm değerlendirmeler (1–5)'],
  ];
  return (
    <div className="stat-grid">
      {tiles.map(([label, value, hint]) => (
        <div key={label} className="stat-tile">
          <span className="stat-label">{label}</span>
          <strong className="stat-value">{value}</strong>
          <span className="muted small">{hint}</span>
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- Katalog

export function GlassesForm({ initial, create, images, templates, busy, error, onSubmit, onCancel }) {
  const [form, setForm] = useState(() => (initial ? glassesToForm(initial) : emptyForm(images[0] ?? '')));
  const [localError, setLocalError] = useState(null);
  const set = (key, value) => setForm((f) => ({ ...f, [key]: value }));
  const bind = (key) => ({ value: form[key], onChange: (e) => set(key, e.target.value) });

  const applyTemplate = (slug) => {
    const t = templates.find((g) => g.slug === slug);
    if (!t) return;
    const params = glassesToForm(t);
    setForm((f) => ({ ...params, slug: f.slug, name: f.name, description: f.description, sort_order: f.sort_order, is_active: f.is_active }));
  };

  const submit = (e) => {
    e.preventDefault();
    const { body, error: err } = formToPayload(form, { create });
    setLocalError(err ?? null);
    if (body) onSubmit(body);
  };

  return (
    <form className="form admin-form" onSubmit={submit} noValidate>
      <div className="admin-form-grid">
        <fieldset>
          <legend>Kimlik</legend>
          <label className="field">
            <span>Ad</span>
            <input
              {...bind('name')}
              maxLength={100}
              onChange={(e) => {
                const name = e.target.value;
                setForm((f) => ({ ...f, name, slug: create && (!f.slug || f.slug === slugify(f.name)) ? slugify(name) : f.slug }));
              }}
            />
          </label>
          <label className="field">
            <span>Kısa ad (slug) {!create && <span className="muted">— değiştirilemez</span>}</span>
            <input {...bind('slug')} maxLength={64} disabled={!create} pattern="[a-z0-9-]+" />
          </label>
          <label className="field">
            <span>Açıklama</span>
            <textarea {...bind('description')} rows={2} maxLength={500} />
          </label>
          <label className="field field--inline">
            <input type="checkbox" checked={form.is_active} onChange={(e) => set('is_active', e.target.checked)} />
            <span>Katalogda göster (etkin)</span>
          </label>
          <label className="field">
            <span>Sıra (boş = sona ekle)</span>
            <input {...bind('sort_order')} inputMode="numeric" />
          </label>
        </fieldset>

        <fieldset>
          <legend>2D görsel ve modlar</legend>
          <label className="field">
            <span>2D görsel (public/glasses)</span>
            <select {...bind('image_path')}>
              {(images.includes(form.image_path) || !form.image_path ? images : [form.image_path, ...images]).map((src) => (
                <option key={src} value={src}>
                  {src.replace('/glasses/', '')}
                </option>
              ))}
            </select>
          </label>
          {form.image_path && (
            <div className="admin-preview">
              <img src={form.image_path} alt="Seçili 2D gözlük görseli" />
            </div>
          )}
          <p className="muted small">
            2D modda bu PNG kullanılır (1200×460, göz noktaları 330/870, 200). 3D model aşağıdaki parametrelerden
            tarayıcıda üretilir. Yeni bir PNG için <code>npm run glasses</code> gerekir.
          </p>
          <div className="field field--inline">
            {['2d', '3d'].map((m) => (
              <label key={m} className="field--inline">
                <input type="checkbox" checked={form.modes[m]} onChange={(e) => set('modes', { ...form.modes, [m]: e.target.checked })} />
                <span>{m.toUpperCase()}</span>
              </label>
            ))}
          </div>
          {templates.length > 0 && (
            <label className="field">
              <span>Parametreleri kopyala</span>
              <select value="" onChange={(e) => applyTemplate(e.target.value)}>
                <option value="">Mevcut bir modelden…</option>
                {templates.map((g) => (
                  <option key={g.slug} value={g.slug}>
                    {g.name}
                  </option>
                ))}
              </select>
            </label>
          )}
        </fieldset>

        <fieldset>
          <legend>Çerçeve parametreleri (3D ve öneri)</legend>
          <div className="num-grid">
            {NUMBER_FIELDS.map(([group, name, label, min, max, step, optional]) => {
              const key = fieldKey(group, name);
              return (
                <label key={key} className="field">
                  <span>
                    {label}
                    {optional && <span className="muted"> (isteğe bağlı)</span>}
                  </span>
                  <input type="number" min={min} max={max} step={step} {...bind(key)} />
                </label>
              );
            })}
            <label className="field">
              <span>Malzeme</span>
              <select {...bind('rim.material')}>
                <option value="acetate">Asetat</option>
                <option value="metal">Metal</option>
              </select>
            </label>
            <label className="field">
              <span>Renk</span>
              <input type="color" {...bind('rim.color')} />
            </label>
            <label className="field field--inline">
              <input type="checkbox" checked={form.double_bridge} onChange={(e) => set('double_bridge', e.target.checked)} />
              <span>Çift köprü</span>
            </label>
          </div>
        </fieldset>
      </div>
      {(localError || error) && (
        <p className="error-text" role="alert">
          {localError || error}
        </p>
      )}
      <div className="dialog-actions">
        <button type="button" className="btn btn--ghost" onClick={onCancel} disabled={busy}>
          Vazgeç
        </button>
        <button type="submit" className="btn" disabled={busy}>
          {busy ? 'Kaydediliyor…' : create ? 'Gözlüğü ekle' : 'Değişiklikleri kaydet'}
        </button>
      </div>
    </form>
  );
}

export function CatalogTable({ items, onEdit, onToggle, busySlug }) {
  return (
    <div className="table-wrap">
      <table className="admin-table">
        <thead>
          <tr>
            <th>Görsel</th>
            <th>Ad</th>
            <th>Puan</th>
            <th>Favori</th>
            <th>Durum</th>
            <th aria-label="İşlemler" />
          </tr>
        </thead>
        <tbody>
          {items.map((g) => (
            <tr key={g.slug} className={g.is_active ? '' : 'is-inactive'}>
              <td>
                <img className="admin-thumb" src={g.image_path} alt="" loading="lazy" decoding="async" />
              </td>
              <td>
                <strong>{g.name}</strong>
                <div className="muted small">
                  {g.slug} · {g.modes.map((m) => m.toUpperCase()).join(' + ')}
                </div>
              </td>
              <td>{ratingLabel(g.rating)}</td>
              <td>{g.favorites}</td>
              <td>
                <span className={`tag ${g.is_active ? 'tag--ok' : 'tag--muted'}`}>{g.is_active ? 'Etkin' : 'Pasif'}</span>
              </td>
              <td>
                <div className="row-actions">
                  <button type="button" className="btn btn--ghost btn--sm" onClick={() => onEdit(g)}>
                    Düzenle
                  </button>
                  <button type="button" className="btn btn--ghost btn--sm" onClick={() => onToggle(g)} disabled={busySlug === g.slug}>
                    {g.is_active ? 'Pasife al' : 'Etkinleştir'}
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CatalogTab({ onAuthError, onCatalogChanged }) {
  const [list, reload] = useLoad(() => Promise.all([api.admin.glasses(), api.admin.assets()]), [], onAuthError);
  const [editor, setEditor] = useState(null); // null | { create: true } | { create: false, glasses }
  const [save, setSave] = useState({ busy: false, error: null, message: null });
  const [busySlug, setBusySlug] = useState(null);

  const done = async (message) => {
    setEditor(null);
    setSave({ busy: false, error: null, message });
    await reload();
    onCatalogChanged?.();
  };

  const submit = async (body) => {
    setSave({ busy: true, error: null, message: null });
    try {
      if (editor.create) {
        const g = await api.admin.createGlasses(body);
        await done(`"${g.name}" eklendi.`);
      } else {
        const g = await api.admin.updateGlasses(editor.glasses.slug, body);
        await done(`"${g.name}" güncellendi.`);
      }
    } catch (err) {
      onAuthError?.(err);
      setSave({ busy: false, error: err.message, message: null });
    }
  };

  const toggle = async (g) => {
    setBusySlug(g.slug);
    try {
      await api.admin.updateGlasses(g.slug, { is_active: !g.is_active });
      await done(`"${g.name}" ${g.is_active ? 'pasife alındı (katalogdan gizlendi; yorumlar korunur)' : 'yeniden etkin'}.`);
    } catch (err) {
      onAuthError?.(err);
      setSave({ busy: false, error: err.message, message: null });
    } finally {
      setBusySlug(null);
    }
  };

  return (
    <Loading state={list}>
      {([items, assets]) => (
        <section className="card" aria-labelledby="admin-catalog-title">
          <div className="section-head">
            <h2 id="admin-catalog-title">Gözlük kataloğu ({items.length})</h2>
            {!editor && (
              <button
                type="button"
                className="btn btn--sm"
                onClick={() => {
                  setSave({ busy: false, error: null, message: null });
                  setEditor({ create: true });
                }}
              >
                + Gözlük ekle
              </button>
            )}
          </div>
          {save.message && (
            <p className="ok-text" role="status">
              {save.message}
            </p>
          )}
          {editor ? (
            <GlassesForm
              key={editor.create ? 'new' : editor.glasses.slug}
              create={editor.create}
              initial={editor.create ? null : editor.glasses}
              images={assets.images}
              templates={items}
              busy={save.busy}
              error={save.error}
              onSubmit={submit}
              onCancel={() => setEditor(null)}
            />
          ) : (
            <>
              {save.error && <p className="error-text">{save.error}</p>}
              <CatalogTable
                items={items}
                busySlug={busySlug}
                onToggle={toggle}
                onEdit={(g) => {
                  setSave({ busy: false, error: null, message: null });
                  setEditor({ create: false, glasses: g });
                }}
              />
              <p className="muted small">
                Gözlükler silinmez, pasife alınır: katalogdan ve önerilerden kalkar, yorum ve favori kayıtları korunur.
              </p>
            </>
          )}
        </section>
      )}
    </Loading>
  );
}

// ---------------------------------------------------------------- Kullanıcılar

export function UsersTable({ items, meId, onToggle, busyId }) {
  return (
    <div className="table-wrap">
      <table className="admin-table">
        <thead>
          <tr>
            <th>Ad</th>
            <th>E-posta</th>
            <th>Rol</th>
            <th>Yorum</th>
            <th>Favori</th>
            <th>Kayıt / son giriş</th>
            <th>Durum</th>
            <th aria-label="İşlemler" />
          </tr>
        </thead>
        <tbody>
          {items.map((u) => (
            <tr key={u.id} className={u.is_active ? '' : 'is-inactive'}>
              <td>{u.display_name}</td>
              <td className="break">{u.email}</td>
              <td>{u.role === 'admin' ? 'Yönetici' : 'Kullanıcı'}</td>
              <td>{u.reviews}</td>
              <td>{u.favorites}</td>
              <td className="small">
                {formatDate(u.created_at)}
                <div className="muted">{u.last_login_at ? formatDate(u.last_login_at) : 'hiç giriş yok'}</div>
              </td>
              <td>
                <span className={`tag ${u.is_active ? 'tag--ok' : 'tag--muted'}`}>{u.is_active ? 'Etkin' : 'Pasif'}</span>
              </td>
              <td>
                {u.id === meId ? (
                  <span className="muted small">siz</span>
                ) : (
                  <button type="button" className="btn btn--ghost btn--sm" onClick={() => onToggle(u)} disabled={busyId === u.id}>
                    {u.is_active ? 'Pasife al' : 'Etkinleştir'}
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const PAGE_SIZE = 25;

function UsersTab({ meId, onAuthError }) {
  const [q, setQ] = useState('');
  const [search, setSearch] = useState('');
  const [offset, setOffset] = useState(0);
  const [list, reload] = useLoad(() => api.admin.users({ q: search, limit: PAGE_SIZE, offset }), [search, offset], onAuthError);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState(null);

  const toggle = async (u) => {
    if (u.is_active && !window.confirm(`${u.display_name} pasife alınsın mı? Açık oturumları hemen kapatılır.`)) return;
    setBusyId(u.id);
    setError(null);
    try {
      await api.admin.setUserActive(u.id, !u.is_active);
      await reload();
    } catch (err) {
      onAuthError?.(err);
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <section className="card" aria-labelledby="admin-users-title">
      <div className="section-head">
        <h2 id="admin-users-title">Kullanıcılar{list.data && ` (${list.data.total})`}</h2>
        <form
          className="search"
          onSubmit={(e) => {
            e.preventDefault();
            setOffset(0);
            setSearch(q.trim());
          }}
        >
          <input type="search" placeholder="Ad veya e-posta ara" value={q} onChange={(e) => setQ(e.target.value)} maxLength={100} />
          <button type="submit" className="btn btn--ghost btn--sm">
            Ara
          </button>
        </form>
      </div>
      {error && <p className="error-text">{error}</p>}
      <Loading state={list}>
        {(data) => (
          <>
            <UsersTable items={data.items} meId={meId} onToggle={toggle} busyId={busyId} />
            {!data.items.length && <p className="muted small">Kullanıcı bulunamadı.</p>}
            <Pager total={data.total} offset={offset} onChange={setOffset} />
          </>
        )}
      </Loading>
    </section>
  );
}

function Pager({ total, offset, onChange }) {
  if (total <= PAGE_SIZE) return null;
  return (
    <div className="pager">
      <button type="button" className="btn btn--ghost btn--sm" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - PAGE_SIZE))}>
        ‹ Önceki
      </button>
      <span className="muted small">
        {offset + 1}–{Math.min(total, offset + PAGE_SIZE)} / {total}
      </span>
      <button type="button" className="btn btn--ghost btn--sm" disabled={offset + PAGE_SIZE >= total} onClick={() => onChange(offset + PAGE_SIZE)}>
        Sonraki ›
      </button>
    </div>
  );
}

// ---------------------------------------------------------------- Yorumlar

function ReviewsTab({ onAuthError, onRatingsChanged }) {
  const [offset, setOffset] = useState(0);
  const [list, reload] = useLoad(() => api.admin.reviews({ limit: PAGE_SIZE, offset }), [offset], onAuthError);
  const [error, setError] = useState(null);

  const remove = async (r) => {
    if (!window.confirm(`${r.author} adlı kullanıcının "${r.glasses_name}" yorumu silinsin mi? Bu işlem geri alınamaz.`)) return;
    setError(null);
    try {
      await api.deleteReview(r.id);
      await reload();
      onRatingsChanged?.();
    } catch (err) {
      onAuthError?.(err);
      setError(err.message);
    }
  };

  return (
    <section className="card" aria-labelledby="admin-reviews-title">
      <h2 id="admin-reviews-title">Son değerlendirmeler{list.data && ` (${list.data.total})`}</h2>
      {error && <p className="error-text">{error}</p>}
      <Loading state={list}>
        {(data) => (
          <>
            {!data.items.length && <p className="muted small">Henüz değerlendirme yok.</p>}
            <ul className="review-list-plain">
              {data.items.map((r) => (
                <li key={r.id} className="review-item">
                  <div className="review-meta">
                    <span>
                      <Stars value={r.rating} /> <strong>{r.glasses_name}</strong> · {r.author}
                    </span>
                    <time className="muted small" dateTime={r.created_at}>
                      {formatDate(r.created_at)}
                    </time>
                  </div>
                  {r.comment ? <p>{r.comment}</p> : <p className="muted small">Yorum yazılmadı.</p>}
                  <div className="review-buttons">
                    <button type="button" className="btn btn--danger btn--sm" onClick={() => remove(r)}>
                      Sil
                    </button>
                  </div>
                </li>
              ))}
            </ul>
            <Pager total={data.total} offset={offset} onChange={setOffset} />
          </>
        )}
      </Loading>
    </section>
  );
}

// ---------------------------------------------------------------- Sayfa

/**
 * Admin paneli. Sekme görünürlüğü yalnızca arayüz içindir; her istek sunucuda admin rolüyle denetlenir.
 * onCatalogChanged: katalog değişince deneme ekranındaki kataloğu yeniler.
 */
export function AdminPage({ auth, onCatalogChanged }) {
  const [tab, setTab] = useState('overview');
  const { handleAuthError, user, isAdmin } = auth;
  const [stats, reloadStats] = useLoad(() => api.admin.stats(), [], handleAuthError);

  if (!user || !isAdmin) {
    return <p className="card muted">Bu sayfa yalnızca yöneticiler içindir.</p>;
  }

  const changed = () => {
    reloadStats();
    onCatalogChanged?.();
  };

  return (
    <div className="admin">
      <div className="tabs" role="tablist" aria-label="Admin paneli">
        {TABS.map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            className={tab === id ? 'is-on' : ''}
            onClick={() => {
              setTab(id);
              if (id === 'overview') reloadStats();
            }}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === 'overview' && (
        <section className="card" aria-labelledby="admin-stats-title">
          <h2 id="admin-stats-title">Genel bakış</h2>
          <Loading state={stats}>{(data) => <StatsView stats={data} />}</Loading>
        </section>
      )}
      {tab === 'catalog' && <CatalogTab onAuthError={handleAuthError} onCatalogChanged={changed} />}
      {tab === 'users' && <UsersTab meId={user.id} onAuthError={handleAuthError} />}
      {tab === 'reviews' && <ReviewsTab onAuthError={handleAuthError} onRatingsChanged={changed} />}
    </div>
  );
}

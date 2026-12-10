import { useState } from 'react';
import { filterCatalog, FRAME_CATEGORIES, frameCategory, ratingLabel } from '../core/catalogData.js';
import { GLASSES } from '../render/glassesCatalog.js';

/** Katalog kartları: seçili model ve öneri sırası (1–3) işaretli. */
export function catalogItems(recommendations, selectedId, catalog = GLASSES) {
  const rank = new Map(recommendations.map((r, i) => [r.id, i + 1]));
  return catalog.map((g) => ({ ...g, selected: g.id === selectedId, recommendedRank: rank.get(g.id) ?? null }));
}

const MATERIALS = [
  { id: 'all', label: 'Tüm malzemeler' },
  { id: 'metal', label: 'Metal' },
  { id: 'acetate', label: 'Asetat' },
];

/**
 * Gözlük kataloğu: görsel kartlar, şekil grubu ve malzeme filtresi. Görseller tembel yüklenir
 * (loading="lazy"), böylece kalabalık katalog ilk açılışı yavaşlatmaz. Kart seçilince yalnızca gözlük katmanı
 * değişir; kamera ve yüz takibi kesintisiz devam eder.
 *
 * catalog : backend'den gelen katalog (yoksa yerel GLASSES)
 * ratings : { slug: { average, count } } — backend çevrim dışıyken boş; o zaman puan satırı gösterilmez.
 * favorites : giriş yapmış kullanıcının favori slug kümesi (Set); misafirde verilmez.
 */
export function GlassesCatalog({ recommendations, selectedId, onSelect, catalog = GLASSES, ratings = {}, favorites }) {
  const [category, setCategory] = useState('all');
  const [material, setMaterial] = useState('all');
  const all = catalogItems(recommendations, selectedId, catalog);
  const items = filterCatalog(all, { category, material });
  const countOf = (id) => filterCatalog(all, { category: id, material }).length;
  return (
    <section className="catalog" aria-labelledby="catalog-title">
      <div className="catalog-head">
        <h2 id="catalog-title">Gözlük kataloğu</h2>
        <span className="muted small">
          {recommendations.length ? '★ işaretli modeller yüz analizinize göre önerilir' : 'Bir model seçin; anında denenir'}
        </span>
      </div>
      <div className="catalog-filters" role="group" aria-label="Katalog filtresi">
        <div className="chips">
          {[{ id: 'all', label: 'Tümü' }, ...FRAME_CATEGORIES].map((c) => (
            <button
              key={c.id}
              type="button"
              className={`chip ${category === c.id ? 'is-on' : ''}`}
              aria-pressed={category === c.id}
              onClick={() => setCategory(c.id)}
            >
              {c.label} <span className="chip-count">{countOf(c.id)}</span>
            </button>
          ))}
        </div>
        <select aria-label="Malzeme" value={material} onChange={(e) => setMaterial(e.target.value)}>
          {MATERIALS.map((m) => (
            <option key={m.id} value={m.id}>
              {m.label}
            </option>
          ))}
        </select>
      </div>
      <p className="muted small catalog-count" aria-live="polite">
        {items.length === all.length ? `${all.length} model` : `${all.length} modelden ${items.length} tanesi gösteriliyor`}
      </p>
      {items.length === 0 && <p className="muted small">Bu filtreye uyan model yok.</p>}
      <div className="catalog-grid" role="radiogroup" aria-label="Gözlük modeli">
        {items.map((g) => {
          const rating = ratingLabel(ratings[g.id]);
          return (
            <button
              key={g.id}
              type="button"
              role="radio"
              aria-checked={g.selected}
              className={`glasses-card ${g.selected ? 'is-selected' : ''} ${g.recommendedRank ? 'is-recommended' : ''}`}
              onClick={() => onSelect(g.id)}
              title={g.description}
              data-category={frameCategory(g.style)}
            >
              {g.recommendedRank && <span className="badge-rec">★ Öneri {g.recommendedRank}</span>}
              {favorites?.has(g.id) && (
                <span className="badge-fav" title="Favorilerinizde">
                  ♥<span className="visually-hidden"> Favori</span>
                </span>
              )}
              <span className="glasses-card-img">
                <img src={g.src} alt="" loading="lazy" decoding="async" width="1200" height="460" />
              </span>
              <span className="glasses-card-name">{g.name}</span>
              <span className="glasses-card-desc">{g.description}</span>
              {rating && (
                <span className={`glasses-card-rating ${ratings[g.id].count ? '' : 'is-empty'}`} aria-label={rating}>
                  {rating}
                </span>
              )}
            </button>
          );
        })}
      </div>
    </section>
  );
}

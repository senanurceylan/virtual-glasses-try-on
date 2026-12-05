import { ratingLabel } from '../core/catalogData.js';
import { GLASSES } from '../render/glassesCatalog.js';

/** Katalog kartları: seçili model ve öneri sırası (1–3) işaretli. */
export function catalogItems(recommendations, selectedId, catalog = GLASSES) {
  const rank = new Map(recommendations.map((r, i) => [r.id, i + 1]));
  return catalog.map((g) => ({ ...g, selected: g.id === selectedId, recommendedRank: rank.get(g.id) ?? null }));
}

/**
 * Gözlük kataloğu: altı model görsel kartlarla. Kart seçilince yalnızca gözlük katmanı
 * değişir; kamera ve yüz takibi kesintisiz devam eder.
 *
 * catalog : backend'den gelen katalog (yoksa yerel GLASSES)
 * ratings : { slug: { average, count } } — backend çevrim dışıyken boş; o zaman puan satırı gösterilmez.
 * favorites : giriş yapmış kullanıcının favori slug kümesi (Set); misafirde verilmez.
 */
export function GlassesCatalog({ recommendations, selectedId, onSelect, catalog = GLASSES, ratings = {}, favorites }) {
  const items = catalogItems(recommendations, selectedId, catalog);
  return (
    <section className="catalog" aria-labelledby="catalog-title">
      <div className="catalog-head">
        <h2 id="catalog-title">Gözlük kataloğu</h2>
        <span className="muted small">
          {recommendations.length ? '★ işaretli modeller yüz analizinize göre önerilir' : 'Bir model seçin; anında denenir'}
        </span>
      </div>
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
            >
              {g.recommendedRank && <span className="badge-rec">★ Öneri {g.recommendedRank}</span>}
              {favorites?.has(g.id) && (
                <span className="badge-fav" title="Favorilerinizde">
                  ♥<span className="visually-hidden"> Favori</span>
                </span>
              )}
              <span className="glasses-card-img">
                <img src={g.src} alt="" />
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

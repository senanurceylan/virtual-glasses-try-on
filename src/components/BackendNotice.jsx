/**
 * Backend durumu uyarısı. Sunucu kapalıyken kullanıcıya ne çalışıp ne çalışmadığını açıkça söyler.
 * Çevrim içiyken hiçbir şey göstermez.
 */
export function BackendNotice({ status, onRetry }) {
  if (status !== 'offline') return null;
  return (
    <div className="backend-notice" role="alert">
      <div>
        <strong>Sunucuya bağlanılamadı.</strong>
        <span>
          Kamera ve gözlük deneme normal çalışıyor; gözlükler yerel katalogdan yüklendi. Puanlar, yorumlar ve
          veri tabanındaki öneri kuralları şu an kullanılamıyor.
        </span>
      </div>
      <button type="button" className="btn btn--ghost btn--sm" onClick={onRetry}>
        Tekrar dene
      </button>
    </div>
  );
}

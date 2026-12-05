/**
 * Başlıktaki hesap alanı: misafire "Giriş yap", girişli kullanıcıya profil / admin / çıkış.
 * Admin bağlantısı yalnızca görünüm kolaylığıdır; admin uçlarını sunucu ayrıca denetler.
 */
export function UserMenu({ auth, page, onNavigate, onOpenAuth }) {
  if (auth.status === 'loading') return null;
  if (auth.status === 'offline') {
    return (
      <span className="muted small" title="Sunucu kapalıyken hesap işlemleri kullanılamaz">
        Misafir
      </span>
    );
  }
  if (!auth.user) {
    return (
      <button type="button" className="btn btn--ghost" onClick={() => onOpenAuth('login')}>
        Giriş yap
      </button>
    );
  }
  const link = (target, label) => (
    <button
      type="button"
      className={`nav-link ${page === target ? 'is-on' : ''}`}
      aria-current={page === target ? 'page' : undefined}
      onClick={() => onNavigate(target)}
    >
      {label}
    </button>
  );
  return (
    <nav className="user-menu" aria-label="Hesap">
      {link('try', 'Deneme')}
      {link('profile', `👤 ${auth.user.display_name}`)}
      {auth.isAdmin && link('admin', 'Admin paneli')}
      <button type="button" className="btn btn--ghost btn--sm" onClick={auth.logout}>
        Çıkış
      </button>
    </nav>
  );
}

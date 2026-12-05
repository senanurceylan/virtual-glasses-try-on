import { useEffect, useRef, useState } from 'react';

const EMPTY = { email: '', password: '', displayName: '' };

/** İstemci tarafı ön denetim (asıl doğrulama sunucuda). Hata yoksa null. */
export function validateAuthForm(mode, form) {
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(form.email.trim())) return 'Geçerli bir e-posta adresi girin.';
  if (mode === 'register') {
    if (form.displayName.trim().length < 2) return 'Adınız en az 2 karakter olmalı.';
    if (form.password.length < 8) return 'Parola en az 8 karakter olmalı.';
  }
  if (!form.password) return 'Parolanızı girin.';
  return null;
}

/**
 * Giriş / kayıt penceresi. Parola yalnızca HTTPS/aynı köken isteğinde sunucuya gider ve tarayıcıda
 * saklanmaz; başarılı girişte sunucu HttpOnly oturum çerezi verir.
 */
export function AuthDialog({ open, initialMode = 'login', onClose, onLogin, onRegister }) {
  const [mode, setMode] = useState(initialMode);
  const [form, setForm] = useState(EMPTY);
  const [state, setState] = useState({ busy: false, error: null });
  const firstField = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    setMode(initialMode);
    setForm(EMPTY);
    setState({ busy: false, error: null });
    const onKey = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, initialMode, onClose]);

  useEffect(() => {
    if (open) firstField.current?.focus();
  }, [open, mode]);

  if (!open) return null;

  const isRegister = mode === 'register';
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    const error = validateAuthForm(mode, form);
    if (error) {
      setState({ busy: false, error });
      return;
    }
    setState({ busy: true, error: null });
    try {
      const data = { email: form.email.trim(), password: form.password, displayName: form.displayName.trim() };
      await (isRegister ? onRegister(data) : onLogin(data));
      onClose();
    } catch (err) {
      setState({ busy: false, error: err.message });
    }
  };

  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <div
        className="dialog dialog--narrow"
        role="dialog"
        aria-modal="true"
        aria-labelledby="auth-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="auth-tabs" role="tablist">
          <button type="button" role="tab" aria-selected={!isRegister} className={!isRegister ? 'is-on' : ''} onClick={() => setMode('login')}>
            Giriş yap
          </button>
          <button type="button" role="tab" aria-selected={isRegister} className={isRegister ? 'is-on' : ''} onClick={() => setMode('register')}>
            Kayıt ol
          </button>
        </div>
        <h2 id="auth-title">{isRegister ? 'Yeni hesap' : 'Hesabınıza giriş yapın'}</h2>
        <p className="muted small">
          Kamera, gözlük deneme, yüz şekli analizi ve öneriler giriş yapmadan da kullanılabilir. Hesap; puan/yorum
          yazmak ve favorileri kaydetmek içindir. Kamera görüntüsü ve yüz verisi hesabınıza kaydedilmez.
        </p>
        <form className="form" onSubmit={submit} noValidate>
          {isRegister && (
            <label className="field">
              <span>Adınız</span>
              <input ref={firstField} value={form.displayName} onChange={set('displayName')} maxLength={50} autoComplete="nickname" />
            </label>
          )}
          <label className="field">
            <span>E-posta</span>
            <input
              ref={isRegister ? undefined : firstField}
              type="email"
              value={form.email}
              onChange={set('email')}
              maxLength={254}
              autoComplete="email"
            />
          </label>
          <label className="field">
            <span>Parola {isRegister && <span className="muted">(en az 8 karakter)</span>}</span>
            <input
              type="password"
              value={form.password}
              onChange={set('password')}
              maxLength={128}
              autoComplete={isRegister ? 'new-password' : 'current-password'}
            />
          </label>
          {state.error && (
            <p className="error-text" role="alert">
              {state.error}
            </p>
          )}
          <div className="dialog-actions">
            <button type="button" className="btn btn--ghost" onClick={onClose}>
              Vazgeç
            </button>
            <button type="submit" className="btn" disabled={state.busy}>
              {state.busy ? 'Bekleyin…' : isRegister ? 'Kayıt ol' : 'Giriş yap'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

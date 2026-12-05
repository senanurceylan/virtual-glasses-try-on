# Sanal Gözlük — Backend

FastAPI + PostgreSQL ile gözlük kataloğu, öneri kuralları, değerlendirmeler, kullanıcı hesapları ve admin
paneli uçlarını sunan API. Frontend `/api` isteklerini Vite proxy ile buraya yönlendirir.

> Gizlilik: Kamera görüntüsü, yüz noktaları ya da kişisel yüz verisi bu API'ye gönderilmez ve veri tabanında saklanmaz.
> Hesap tablosu yalnızca e-posta, görünen ad, parola özeti (scrypt), rol ve durum tutar.

## Gereksinimler
- Python 3.13
- PostgreSQL 16 (Homebrew: `brew services start postgresql@16`)
- Node.js (yalnızca frontend ile birebirlik testi ve veri dışa aktarımı için)

## Kurulum (backend klasöründe)
```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # şifreyi doldurun
.venv/bin/alembic upgrade head   # tabloları oluşturur / günceller (0001 → 0002)
.venv/bin/python -m app.seed     # 6 gözlük + 4 öneri kuralı (tekrar çalıştırılabilir)
```

### İlk admin hesabı
Kayıt formu her zaman `user` rolü verir. Admin, sunucuya erişimi olan kişi tarafından komutla oluşturulur;
parola komut satırında yazılmaz, gizli olarak iki kez sorulur:
```bash
.venv/bin/python -m app.create_admin --email admin@ornek.com --name "Yönetici"
.venv/bin/python -m app.create_admin --email kayitli@ornek.com --promote   # mevcut hesabı admin yap
```

## Çalıştırma
```bash
.venv/bin/uvicorn app.main:app --reload
```
- Swagger: http://127.0.0.1:8000/docs

| Metot | Yol | Açıklama |
|---|---|---|
| GET | `/health` | Uygulama ayakta mı |
| GET | `/health/db` | Veri tabanı bağlantısı + uygulanmış migration (hata → 503) |
| GET | `/api/glasses` | Gözlük listesi (özet + puan ortalaması) |
| GET | `/api/catalog` | Tam katalog: 2D/3D çizim parametreleri + puan (frontend tek istekte kullanır) |
| GET | `/api/glasses/{slug}` | Gözlük detayı, yoksa 404 |
| GET | `/api/glasses/{slug}/rating` | Ortalama puan ve değerlendirme sayısı |
| GET | `/api/glasses/{slug}/reviews?limit=&offset=` | Yorumlar (en yeni önce) + puan özeti |
| POST | `/api/glasses/{slug}/reviews` | Puan (1–5) ve isteğe bağlı yorum (≤1000 karakter) ekler |
| GET | `/api/recommendation-rules` | Öneri kuralları (PostgreSQL'den) |

**Aşama 11 — hesaplar** (🔒 = giriş gerekli, 👑 = admin)

| Metot | Yol | Açıklama |
|---|---|---|
| GET | `/api/auth/me` | Oturumdaki kullanıcı; misafirse `{"user": null}` |
| POST | `/api/auth/register` | Kayıt (rol her zaman `user`) ve otomatik giriş |
| POST | `/api/auth/login` · `/api/auth/logout` | Giriş / çıkış (oturum sunucuda silinir) |
| POST | `/api/glasses/{slug}/reviews` 🔒 | Puan + yorum (gözlük başına bir kez; tekrarında 409) |
| GET | `/api/glasses/{slug}/reviews/mine` 🔒 | Kendi değerlendirmesi ya da `null` |
| PATCH · DELETE | `/api/reviews/{id}` 🔒 | Sahibi düzenler / siler; admin silebilir (düzenleyemez) |
| GET | `/api/me/profile` 🔒 | Hesap bilgisi, favoriler, değerlendirmeler |
| GET · PUT · DELETE | `/api/me/favorites[/{slug}]` 🔒 | Favori listesi / ekle / çıkar |
| GET | `/api/admin/stats` 👑 | Kullanıcı, gözlük, yorum, favori sayıları ve ortalama puan |
| GET · POST | `/api/admin/glasses` 👑 | Tüm gözlükler (pasifler dahil) / yeni gözlük |
| PATCH | `/api/admin/glasses/{slug}` 👑 | Kısmi düzenleme; `is_active=false` ile pasife alma (slug değişmez) |
| GET | `/api/admin/assets` 👑 | Seçilebilir 2D PNG'ler (`public/glasses`) |
| GET · PATCH | `/api/admin/users[/{id}]` 👑 | Liste + arama / pasife alma (oturumları hemen kapanır; admin kendini pasife alamaz) |
| GET | `/api/admin/reviews` 👑 | Son değerlendirmeler (denetim) |

Güvenlik: istek şemaları bilinmeyen alanları reddeder, yorum gönderimi IP başına dakikada 10 ile sınırlıdır
(yalnızca bellekte; IP saklanmaz), 8 KB üzeri gövdeler reddedilir, veri tabanı hataları ayrıntı sızdırmadan 503 döner.

Oturum ve parola (Aşama 11):
- Parola: `hashlib.scrypt` (N=2¹⁷, r=8, p=1; OWASP önerisi), kullanıcı başına 16 baytlık rastgele tuz, sabit
  zamanlı karşılaştırma. Bilinmeyen e-postada da aynı maliyette sahte doğrulama yapılır ve aynı hata döner.
- Oturum: 256 bit rastgele anahtar → `sg_session` çerezi (`HttpOnly`, `SameSite=Strict`, `Path=/api`, 7 gün).
  Veri tabanında yalnızca SHA-256 özeti tutulur; çıkış ve pasife alma oturumu anında geçersiz kılar.
- CSRF: `SameSite=Strict` + yazma isteklerinde Origin ≠ Host ise 403.
- Giriş/kayıt denemeleri IP başına dakikada 10 ile sınırlıdır.
- Üretimde HTTPS arkasında `.env` içine `SESSION_COOKIE_SECURE=true` eklenmelidir (yerel geliştirmede HTTP
  kullanıldığı için varsayılan `false`).

Frontend geliştirme sunucusu `/api` isteklerini Vite proxy ile `127.0.0.1:8000`'e yönlendirir (CORS gerekmez).

## Testler
```bash
.venv/bin/pytest
```
Testler yalnızca `TEST_DATABASE_URL` veri tabanında çalışır (adı `_test` ile bitmezse testler başlamaz).
Testlerde scrypt maliyeti hız için 2¹⁰'a düşürülür; üretim değeri (2¹⁷) ayrı bir testle denetlenir.

## Veri kaynağı
`app/seed/data/glasses.json`, frontend kataloğundan üretilir:
```bash
node scripts/export_frontend_data.mjs
```
`recommendation_rules.json`, `src/core/recommendations.js` içindeki kuralların birebir kopyasıdır;
`tests/test_frontend_parity.py` her iki dosyanın da kaynak kodla aynı kaldığını denetler.

# Sanal Gözlük — Backend

FastAPI + PostgreSQL ile gözlük kataloğu ve yüz oranı tabanlı öneri kurallarını sunan küçük API.
Frontend'den bağımsızdır; frontend şu an bu API'yi **kullanmıyor** (entegrasyon sonraki aşama).

> Gizlilik: Kamera görüntüsü, yüz noktaları ya da kişisel yüz verisi bu API'ye gönderilmez ve veri tabanında saklanmaz.
> Kullanıcı giriş/kayıt sistemi yoktur.

## Gereksinimler
- Python 3.13
- PostgreSQL 16 (Homebrew: `brew services start postgresql@16`)
- Node.js (yalnızca frontend ile birebirlik testi ve veri dışa aktarımı için)

## Kurulum (backend klasöründe)
```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # şifreyi doldurun
.venv/bin/alembic upgrade head   # tabloları oluşturur
.venv/bin/python -m app.seed     # 6 gözlük + 4 öneri kuralı (tekrar çalıştırılabilir)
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

Güvenlik: istek şemaları bilinmeyen alanları reddeder, yorum gönderimi IP başına dakikada 10 ile sınırlıdır
(yalnızca bellekte; IP saklanmaz), 8 KB üzeri gövdeler reddedilir, veri tabanı hataları ayrıntı sızdırmadan 503 döner.

Frontend geliştirme sunucusu `/api` isteklerini Vite proxy ile `127.0.0.1:8000`'e yönlendirir (CORS gerekmez).

## Testler
```bash
.venv/bin/pytest
```
Testler yalnızca `TEST_DATABASE_URL` veri tabanında çalışır (adı `_test` ile bitmezse testler başlamaz).

## Veri kaynağı
`app/seed/data/glasses.json`, frontend kataloğundan üretilir:
```bash
node scripts/export_frontend_data.mjs
```
`recommendation_rules.json`, `src/core/recommendations.js` içindeki kuralların birebir kopyasıdır;
`tests/test_frontend_parity.py` her iki dosyanın da kaynak kodla aynı kaldığını denetler.

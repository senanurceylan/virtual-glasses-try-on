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
| GET | `/api/glasses/{slug}` | Gözlük detayı (tüm model parametreleri), yoksa 404 |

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

# 👓 Gerçek Zamanlı Sanal Gözlük Deneme Sistemi

> **Real-time Virtual Glasses Try-On** — MediaPipe Face Landmarker · Three.js · React

Web kamerasından yüz ve yüz referans noktalarını gerçek zamanlı tespit ederek gözlük
modellerini yüze uygun konum, boyut ve açıda yerleştiren; yüz şekline göre tahmini
gözlük önerileri sunan web uygulaması.

**Teknolojiler:** React 19 + Vite 8 · MediaPipe Tasks Vision 1.1 (Face Landmarker) · Three.js r186 · Vitest 5 ·
Backend: FastAPI + PostgreSQL 16 (SQLAlchemy 2, Alembic, pytest) — ayrıntılar [backend/README.md](backend/README.md)

## Özellikler

- **Yüz takibi:** Her karede 478 yüz noktası ve kafa pozu matrisi; tamamen tarayıcıda, görüntü hiçbir yere gönderilmez.
- **2D gözlük:** Göz köşelerinden göz merkezleri, eğim açısı ve afin dönüşüm (öteleme, dönme, ölçek).
- **3D gözlük:** Kafa pozu, piksel ölçekli ortografik kamera, yüz ağı + kafa elipsoidi ile occlusion.
- **Stabilizasyon:** One Euro filtresi; ham/filtreli karşılaştırma ve canlı titreme ölçümü.
- **Yüz şekli (yaklaşık):** Normalize oranlar, çok kareli medyan, altı güvenilirlik koşulu, altı şekil prototipi.
- **Öneri ve katalog:** 30 parametrik çerçeve (2D + 3D); oranlara dayalı, gerekçeli ve sezgisel öneri puanı; şekil grubu ve malzemeye göre filtre.
- **Algoritma Modu:** İşlem adımları kamera üzerinde canlı (noktalar, geometri, eksenler, filtre, ölçü çizgileri).
- **Ölçüm:** Gerçek kamera performans protokolü; JSON/CSV dışa aktarma.
- **Ekran görüntüsü:** Önizleme ve yerel indirme.
- **Katalog ve değerlendirmeler (backend):** Gözlük kataloğu, öneri kuralları, puan ve yorumlar PostgreSQL'de.
- **Hesaplar (Aşama 11):** Kayıt / giriş / çıkış, `user` ve `admin` rolleri, profil, favoriler; kendi
  yorumunu düzenleme ve silme. Misafirler kamera, deneme, yüz analizi ve önerileri girişsiz kullanır.
- **Admin paneli:** İstatistikler, gözlük ekleme / düzenleme / pasife alma, kullanıcıları pasife alma, yorum denetimi.
- **SVM yüz şekli (Aşama 14):** Veri setiyle eğitilmiş RBF SVM (21 geometrik özellik). Yüz analizi panelinde
  **Geometrik / SVM (ML) / Karşılaştır** modları. Görüntü ve yüz noktaları gönderilmez; yalnızca 21 oranın çok
  kareli medyanı sunucuda işlenir, saklanmaz. Backend kapalıyken geometrik analiz çalışmaya devam eder.

**Belgeler:**
- [Teknik rapor](docs/teknik-rapor.md) — [PDF](docs/teknik-rapor.pdf) · [DOCX](docs/teknik-rapor.docx)
  (yeniden üretmek için: `./scripts/belge_olustur.sh`)
- [Sunum (16 slayt, PDF)](docs/sunum.pdf) — kaynak: [docs/sunum-kaynak.html](docs/sunum-kaynak.html)
- [Savunma hazırlık notları](docs/savunma-hazirlik.md)
- [Ölçüm protokolü](docs/olcum-protokolu.md)
- [Canlı demo planı](docs/demo-plani.md)
- [Ham ölçümler](docs/olcumler/)
- [Aşama 14 gerçek kamera kontrol listesi](docs/asama14-kamera-kontrol.md)
- [Makine öğrenmesi deney raporu](ml/results/RAPOR.md)

## Hızlı başlangıç (kurulu bir bilgisayarda)

```bash
./scripts/baslat.sh     # ortam kontrolü + PostgreSQL + backend (8000) + frontend (5173) + sağlık kontrolü
./scripts/durdur.sh     # baslat.sh'nin başlattığı backend ve frontend'i durdurur (--hepsi: 8000/5173'teki her şey)
```

Betik kurulum yapmaz; eksik bir şey varsa (node_modules, yüz modeli, backend ortamı, `.env`, şema) ne
yapılacağını yazar. SVM model dosyası yoksa uyarı verir ve geri kalan her şeyi yine başlatır. Günlükler:
`.run/backend.log`, `.run/frontend.log`. Adresler: uygulama http://localhost:5173, API http://127.0.0.1:8000/docs.

## Başka bir bilgisayarda kurulum (macOS, Homebrew)

1. **Gereksinimler:** Node.js ≥ 20, Python 3.13, PostgreSQL 16 (`brew install node python@3.13 postgresql@16`),
   Google Chrome.
2. **Frontend:** `npm install` ve `npm run model` (MediaPipe yüz modeli; ayrıntı aşağıda).
3. **Veri tabanı:** `brew services start postgresql@16`; ardından bir kullanıcı (parola sorulur) ve iki veri tabanı:
   ```bash
   export PATH="$(brew --prefix postgresql@16)/bin:$PATH"
   createuser --pwprompt sanal_gozluk
   createdb -O sanal_gozluk sanal_gozluk
   createdb -O sanal_gozluk sanal_gozluk_test
   ```
4. **Backend:** [backend/README.md › Kurulum](backend/README.md#kurulum-backend-klasöründe): sanal ortam,
   `pip install -r requirements.txt`, `cp .env.example .env` (bağlantı bilgilerini doldurun),
   `alembic upgrade head`, `python -m app.seed`.
5. **İlk yönetici hesabı** (parola gizli olarak sorulur, hiçbir dosyaya yazılmaz):
   `cd backend && .venv/bin/python -m app.create_admin --email <e-posta> --name "<ad>"`
6. **SVM model dosyası** (`backend/models/face_shape_svm.json`, Git'te yok). İki yol var:
   - **Kopyalamak:** Dosyayı mevcut bilgisayardan aynı yola kopyalayın ve
     `shasum -a 256 backend/models/face_shape_svm.json` çıktısının `backend/app/ml/model_manifest.json`
     içindeki `sha256` ile aynı olduğunu doğrulayın.
   - **Yeniden üretmek:**
     1. Veri setini indirin ([ml/README.md › Çalıştırma](ml/README.md#çalıştırma); Kaggle niten19 ya da Hugging
        Face kopyası, ~670 MB, depo dışında `../veri/niten19/`).
     2. `ml/.venv` ortamını kurun.
     3. Sırasıyla `extract_features.py`, `audit.py`, `train.py` ve `export_model.py` betiklerini çalıştırın
        ([ml/results/RAPOR.md](ml/results/RAPOR.md)).

     `export_model.py` modeli ve manifest'i birlikte yazar. Kütüphane sürümleri farklıysa SHA-256 özeti de
     değişebilir; bu durumda manifest yeni özeti içerir.
   - Model olmadan da uygulama çalışır: SVM modu "kullanılamıyor" der, geometrik analiz etkilenmez.
7. `./scripts/baslat.sh` ile başlatın.

## Kurulum (yalnızca frontend)

Gereksinim: Node.js 20 veya üzeri.

```bash
npm install
npm run model     # MediaPipe yüz modeli (~3.6 MB) → public/models/
npm run dev       # http://localhost:5173
```

**Model dosyaları:** Yüz modeli (`face_landmarker.task`) boyutu nedeniyle depoda yoktur. `npm run model`
komutu dosyayı Google'ın resmî MediaPipe deposundan
(`storage.googleapis.com/mediapipe-models/face_landmarker/...`) indirir ve `public/models/` klasörüne koyar.
MediaPipe'ın WASM dosyaları `npm install` ile gelen paketten `npm run dev` / `npm run build` öncesinde otomatik
kopyalanır. Kurulumdan sonra uygulama internet bağlantısı olmadan da çalışır.

**Kamera izni:** Tarayıcı izin istediğinde **İzin ver**'i seçin (Chrome önerilir). Kamera yalnızca
`localhost` ya da `https` üzerinde açılabilir.
- İzni yanlışlıkla reddettiyseniz adres çubuğundaki kamera / kilit simgesinden izin verip **Tekrar dene**'ye basın.
- macOS'ta tarayıcıya ayrıca sistem izni gerekebilir: Sistem Ayarları → Gizlilik ve Güvenlik → Kamera.
- Kamera başka bir uygulamada (Zoom, FaceTime) açıksa önce oradan kapatın.

### Tüm bileşenleri çalıştırma (frontend + backend + PostgreSQL + SVM)

```bash
brew services start postgresql@16                  # PostgreSQL 16
cd backend && .venv/bin/alembic upgrade head        # şema (ilk kurulum: backend/README.md)
.venv/bin/uvicorn app.main:app --reload             # http://127.0.0.1:8000 (Swagger: /docs)
npm run dev                                          # başka bir terminalde, proje kökünde
```

SVM modeli (`backend/models/face_shape_svm.json`) Git'te yoktur; kurulumu ve SHA-256 doğrulaması
[backend/README.md → Yüz şekli SVM servisi](backend/README.md#yüz-şekli-svm-servisi-aşama-14) bölümündedir. Model
yoksa SVM modu "kullanılamıyor" der, uygulamanın geri kalanı etkilenmez.

## Kullanım

1. Sayfa açılınca kamera kendiliğinden başlar. Sağ üstteki **Kamerayı durdur / başlat** düğmesiyle kapatıp
   yeniden açabilirsiniz.
2. Kameradan 50–70 cm uzakta, düz bakarak durun. **Yüz analizi** paneli birkaç saniye içinde yaklaşık yüz
   şeklini ve size en uygun üç çerçeveyi gösterir. Ölçüm sırasında ilerleme çubuğu ve gerekirse uyarılar
   (baş dönük, ağız açık, alın kapalı vb.) görünür.
3. Kameranın altındaki **Gözlük kataloğu**ndan bir model seçin. Önerilen modeller ★ ile işaretlidir.
   Seçim anında uygulanır, kamera kesilmez.
4. Kamera üzerindeki araç çubuğundan **2D / 3D** arasında geçin, gözlüğü gizleyip gösterin.
5. **📷 Ekran görüntüsü** ile seçili gözlükle bir kare alın. Önizlemede **İndir** dosyayı bilgisayarınıza kaydeder.
6. **Teknik ayrıntılar** bölümündeki açılır paneller algoritmayı göstermek içindir: yüz noktaları ve
   yerleştirme geometrisi katmanları, One Euro filtresi ayarları ve titreme ölçümü, yerleştirme hesapları,
   model bilgisi. Alttaki çubuk FPS ile tespit, yerleştirme ve çizim sürelerini sürekli gösterir.
7. **Algoritma Modu** (araç çubuğundaki **Algoritma** kutusu ya da sağdaki **Algoritma Modu** anahtarı) işlem
   adımlarını kamera üzerinde canlı gösterir. Ayrıntılar aşağıda.
8. **Yüz analizi** panelinin üstünden yöntem seçin: **Geometrik** (varsayılan, tamamen tarayıcıda), **SVM (ML)**
   ya da **Karşılaştır** (iki sonuç yan yana; önerilerin hangi yönteme göre yapılacağını siz seçersiniz).

### Ekran görüntüsü ve gizlilik

- Görüntü **tamamen tarayıcıda** oluşturulur: kamera karesi, 2D gözlük canvas'ı ya da 3D (WebGL) canvas'ı
  aynı ayna dönüşümüyle tek bir PNG'de birleştirilir (`src/render/snapshot.js`).
- Birleştirme, gözlük çizildikten hemen sonra aynı kare içinde yapılır. Böylece gözlük kameraya göre kaymaz ve
  WebGL tamponu temizlenmeden okunur.
- Görüntü ya da kamera karesi **hiçbir sunucuya gönderilmez**. Ağ isteği yalnızca `src/api/client.js`
  üzerinden yapılır ve yalnızca katalog, puan/yorum, favori, hesap verisi ve (yalnızca SVM / Karşılaştır
  modunda) 21 geometrik oranı taşır; kamera karesi ve yüz noktaları bu istemciye hiç verilmez. Bir test, başka hiçbir dosyada `fetch`, XHR,
  `sendBeacon` ya da WebSocket kullanılmadığını denetler. Yalnızca **İndir**'e basarsanız dosya
  bilgisayarınıza kaydedilir.
- Ekran görüntüsünde yüz noktaları ve geometri katmanları yer almaz; yalnızca kamera ve gözlük vardır.

| Komut | Açıklama |
|---|---|
| `npm run dev` | Geliştirme sunucusu |
| `npm test` | Birim testleri (Vitest) |
| `npm run build` | Üretim derlemesi (`dist/`) |
| `npm run bench:filter` | One Euro filtresi ölçüm tablosu (titreme azalması, gecikme; 15/30/60 FPS) |
| `npm run glasses` | Parametrik çerçevelerden SVG üretir, tüm SVG'leri `public/glasses/*.png`'ye çevirir |

## Klasör yapısı

```
src/
  core/        React'ten bağımsız, test edilebilir mantık (kamera, ölçüm, analiz)
  hooks/       React ile core arasındaki köprü (kamera, model, kare döngüsü)
  render/      Canvas / Three.js çizimleri
  components/  Arayüz bileşenleri
  pages/       Profil ve admin paneli sayfaları (Aşama 11)
  api/         Backend API istemcisi (tek ağ erişim noktası)
  styles/      CSS
tests/         Vitest birim ve arayüz testleri (fixtures/: MediaPipe kanonik yüz ağı)
backend/      FastAPI + PostgreSQL (app/, alembic/ migration'lar, tests/)
ml/            Aşama 12–14: veri seti, RF/SVM eğitimi ve modelin dışa aktarımı (Python; veri ve modeller Git dışında)
backend/app/ml SVM tahmin servisi (saf Python OvO SVM, manifest + SHA-256 doğrulaması)
docs/          Teknik rapor, ölçüm protokolü, demo planı, ham ölçümler (olcumler/)
scripts/       Yardımcı scriptler (model indirme, WASM kopyalama, gözlük PNG üretimi)
assets/        Gözlük görsellerinin SVG kaynakları (classic-black elle çizildi, diğerleri üretilir)
```

## Görünüm modları

Sağ paneldeki **2D (PNG) / 3D (Three.js)** seçimiyle iki yöntem arasında geçiş yapılır.
3D başlatılamazsa (WebGL yok vb.) panelde uyarı çıkar, 2D mod çalışmaya devam eder.

**2D:** Göz köşelerinden göz merkezleri, gözler arası mesafe ve eğim açısı hesaplanır;
şeffaf PNG gözlük afin dönüşümle (`ctx.setTransform`) yerleştirilir.

**3D:** Kodla üretilen gözlük modeli (çerçeve, camlar, köprü, menteşeler, saplar) Three.js ile çizilir.

| Bilgi | Kaynak |
|---|---|
| Dönme (yaw, pitch, roll) | MediaPipe yüz dönüşüm matrisi (4×4, sütun öncelikli) |
| Konum | İki göz merkezinin orta noktası (landmark) |
| Ölçek | Gözler arası 3D piksel mesafesi / 6.3 cm |

Koordinat sistemleri:

- **Video pikseli:** x sağa, y aşağı, z uzağa. z normalize ve görelidir, milimetre değildir; x ile aynı ölçekte olduğu için `z · genişlik` ile piksele çevrilir.
- **Three.js dünyası:** x sağa, y yukarı, z kameraya doğru. Dönüşüm: `(x, y, z) → (x, −y, −z)`.
- **MediaPipe metrik uzayı:** eksen yönleri Three.js dünyasıyla aynı, birim cm. Bu yüzden matrisin dönme kısmı doğrudan kullanılır. Öteleme kısmı ise MediaPipe'ın varsaydığı 63°'lik sanal kameraya göredir; gerçek kameranın açısı bilinmediği için kullanılmaz.
- **Kamera:** Piksel ölçeğinde ortografik kamera (zayıf perspektif yaklaşımı). Böylece 3D gözlük, 2D'deki gibi doğrudan landmark pikselleriyle hizalanır.
- **Aynalama:** Hesaplar ham video koordinatlarında yapılır. Video, 2D ve 3D canvas'lar aynı CSS `scaleX(−1)` kapsayıcısında olduğu için birlikte aynalanır.

Occlusion (saplar kafanın arkasına geçince gizlenir):

1. Yüz ağı maskesi (MediaPipe ağından 852 üçgen, her karede güncellenir) ve kafa elipsoidi yalnızca derinlik tamponuna yazılır, ekranda görünmez.
2. Saplar derinlik testiyle çizilir, maskelerin arkasında kalan kısımları gizlenir.
3. Derinlik tamponu temizlenir, ön çerçeve en üste çizilir.

Panelden **Occlusion maskelerini göster** seçilince maskeler tel kafes olarak görünür.

## Stabilizasyon (One Euro filtresi)

MediaPipe noktaları sabit bir yüzde bile kareden kareye 1–2 piksel oynar, bu da gözlüğün titremesine yol açar. Gözlüğü yerleştiren parametreler One Euro filtresinden geçirilir (`src/core/oneEuroFilter.js`, `src/core/stabilizer.js`):

```
α  = r / (r + 1),   r = 2π · fc · Δt        (Δt = gerçek kare süresi)
dx = alçak geçiren( (x − x̂_önceki) / Δt , dCutoff )
fc = minCutoff + beta · |dx|
x̂  = x̂_önceki + α · (x − x̂_önceki)
```

Yavaş harekette kesim frekansı düşük kalır ve titreme bastırılır. Hızlı harekette `beta` sayesinde kesim frekansı yükselir, gecikme azalır.

| Kanal | Filtrelenen büyüklük | Not |
|---|---|---|
| Konum | göz orta noktası x, y, z (px) | hız, gözler arası mesafeye bölünür (yakın/uzak yüzde aynı davranış) |
| Ölçek | log(gözler arası 2D ve 3D mesafe) | oransal değişim |
| Eğim (2D) | göz çizgisi açısı θ | ±180° sınırında açı açılır, sıçrama olmaz |
| Dönme (3D) | kafa pozu kuaterniyonu | slerp ve yarıküre kontrolü (q ≡ −q), Euler sıçraması yok |

2D afin matris ve 3D poz aynı filtrelenmiş ölçümden hesaplanır, bu yüzden mod değiştirmek filtreyi sıfırlamaz. Yüz kaybolunca veya kareler arasında 0,5 sn'den uzun boşluk olunca filtre sıfırlanır. Yüz yeniden görünürse ilk kare ham değerle başlar, eski konumdan kayma olmaz.

Varsayılan parametreler: `minCutoff = 1.0 Hz`, `beta = 2.0`, `dCutoff = 1.0 Hz`. Panelden değiştirilebilir, filtre kapatılabilir. Panelde ham ve filtrelenmiş değerler, canlı titreme ölçümü ve son 5 saniyenin grafiği gösterilir.

Simülasyon sonuçları (`npm run bench:filter`, σ = 1 px gürültü, 1 IPD = 120 px):

| FPS | Konum sapması azalması | Kareden kareye titreme azalması | Ani sıçrama %90 süresi | 360 px/s harekette gecikme |
|---|---|---|---|---|
| 15 | %52,0 | %76,0 | 133 ms (2 kare) | 18,4 ms |
| 30 | %67,8 | %86,4 | 67 ms (2 kare) | 16,1 ms |
| 60 | %79,1 | %92,2 | 33 ms (2 kare) | 13,4 ms |

Karşılaştırma: düz alçak geçiren filtre (`beta = 0`) aynı harekette 159 ms geride kalır ve sıçramaya 383–467 ms'de ulaşır. Hiçbir senaryoda aşma (overshoot) olmaz.

## Yüz şekli analizi ve gözlük önerileri

> Sonuç kesin bir yüz şekli teşhisi değil, yüz noktalarından hesaplanan **yaklaşık geometrik bir tahmindir**. Öneriler estetik eğilimlerdir, kural değildir.

### Ölçümler (`src/core/faceShape.js`)

| Ölçüm | Noktalar | Not |
|---|---|---|
| Alın genişliği | 54 ↔ 284 | kaş üstü, alnın iki yanı |
| Elmacık genişliği | 234 ↔ 454 | yüzün en geniş yeri, normalizasyon birimi |
| Çene genişliği | 172 ↔ 397 | çene köşeleri |
| Çene ucu genişliği | 149 ↔ 378 | çenenin sivriliği |
| Yüz uzunluğu | 10 ↔ 152 | yüz ağının üst sınırı → çene ucu (saç çizgisi değil) |
| Çene köşesi açısı | 234 – 172 – 152 | iki yanın ortalaması, küçük açı = köşeli |

Genişlikler 3D mesafedir (x, y piksel; z·genişlik), bu yüzden kafanın küçük dönmelerinden az etkilenir. Hepsi elmacık genişliğine bölünür, böylece ölçekten bağımsız beş oran elde edilir:
`L = uzunluk/elmacık`, `F = alın/elmacık`, `J = çene/elmacık`, `C = çene ucu/elmacık`, `A = çene açısı`.

### Sınıflandırma

Her şekil bir prototip oran vektörüdür. Uzaklık `d² = Σ((oran − prototip)/σ)²`, olasılık `exp(−d²/2)`'nin normalize edilmiş halidir. Referans "ortalama yüz" olarak MediaPipe model dosyasındaki kanonik yüz ağı kullanılır (L 1.153, F 0.819, J 0.775, C 0.419, A 132°). Prototipler bu ortalamadan şu yönlerde kaydırıldı:

| Şekil | L | F | J | C | A |
|---|---|---|---|---|---|
| Oval | 1.20 | 0.82 | 0.76 | 0.41 | 134° |
| Yuvarlak | 1.05 | 0.81 | 0.80 | 0.43 | 140° |
| Kare | 1.07 | 0.84 | 0.85 | 0.47 | 127° |
| Kalp | 1.15 | 0.87 | 0.72 | 0.37 | 133° |
| Uzun | 1.32 | 0.81 | 0.78 | 0.42 | 132° |
| Elmas | 1.17 | 0.75 | 0.71 | 0.38 | 136° |

σ: L 0.05, F/J/C 0.03, A 5°. En yüksek olasılık %60'ın altındaysa ya da ikinci şekle farkı %30'dan azsa sonuç "iki şekil arasında" diye gösterilir.

### Güvenilirlik kontrolleri (`src/core/faceShapeEstimator.js`)

Bir kare ölçüme ancak şu koşullarla eklenir: |yaw| ≤ 12°, |pitch| ≤ 12°, |roll| ≤ 15°; elmacık genişliği ≥ 110 px; yüz kadrajda; ağız kapalı; oranlar makul aralıkta; alın görünür. Tahmin için en az 30 geçerli kare gerekir. Son 60 karenin **medyanı** alınır. Örnekler arası yayılım (MAD) eşiği aşarsa "kararsız" denir ve tahmin verilmez.

**Alın kontrolü** (`src/core/skinCheck.js`): MediaPipe alın noktalarını saç altında da tahmin eder. Bu yüzden her 10 karede bir yanak ve alın noktalarının çevresindeki pikseller okunur ve YCrCb uzayına çevrilir. Yanaktan ten rengi modeli (Cr, Cb ortalama ± 2.5σ) çıkarılır. Alın piksellerinin %60'ından azı bu modele uyuyorsa alın kapalı sayılır.

### Öneri puanı (`src/core/recommendations.js`)

Yüz oranlarından dört tanımlayıcı (uzunluk, köşelilik, üst ağırlık, elmacık baskınlığı) ve her çerçevenin nitelikleri (köşelilik, cam derinliği, üst/alt ağırlık) çarpılarak "denge ve karşıtlık" kuralları uygulanır. Puan `50 + 18·Σ katkı` (0–100) olarak hesaplanır. Her kuralın katkısı kartta gerekçe olarak gösterilir. Ortalama yüzde tüm çerçeveler 50 puan alır.

### Çerçeveler

30 model var. Hepsi `src/core/frameStyles.js`'teki tek bir parametrik tanımdan üretilir. Bu tanım `npm run glasses` ile 2D PNG'ye, Three.js ile 3D modele dönüşür; bu yüzden her model iki modda da aynı ölçülerle denenebilir.

| Grup | Modeller |
|---|---|
| Yuvarlak / oval | Yuvarlak, Oval, Panto, Yuvarlak Kemik, Oversize Yuvarlak, Retro Yuvarlak, Minimalist Titanyum |
| Köşeli / geometrik | Wayfarer, Kare, Dikdörtgen, Büyük Kare, İnce Dikdörtgen, Wayfarer Havana, Clubmaster, Altıgen, Sekizgen, Geometrik Asimetrik, Şeffaf Kristal, İnce Altın Kare, Kalın Retro, Çift Köprü Kare |
| Kedi gözü / kelebek | Cat-eye, Kedi Gözü, Kelebek, Modern Kedi Gözü |
| Pilot / sportif | Aviator, Pilot Altın, Sportif |
| Çerçevesiz / yarım | Çerçevesiz, Yarım Çerçeve |

Grup, çerçevenin geometrisinden otomatik türetilir (`frameCategory`, `src/core/catalogData.js`). Katalogda gruba ve malzemeye (metal / asetat) göre filtrelenebilir; kart görselleri tembel yüklenir.

**Parametreler:**
- Cam hattı süperelipstir. `sides` verilirse köşeleri yuvarlatılmış çokgen olur (6 altıgen, 8 sekizgen); `polyRotation` ile asimetrik geometrik olur.
- `rim.style` çerçeve tipini seçer: `full`, `half` (üst yay + misina), `rimless` (çerçevesiz) ya da `browline` (clubmaster kaşı; `browWidth`, `browColor`).
- `rim.opacity` şeffaf asetat içindir; `lens.topBridge` çift köprüde üst köprünün yüksekliğini verir.
- Bu alanlar tanımlı değilse eski çizim birebir korunur. Admin formunda düzenlenmezler ama düzenlemede silinmezler.

**Yeni model eklemek:**

1. `src/core/frameStyles.js` dosyasındaki `FRAME_STYLES` listesine bir tanım ekleyin: cam genişliği ve yüksekliği, köşelilik `p`, `topFlare`, `catLift`, `teardrop`, köprü, çerçeve kalınlığı, malzeme, renk ve öneri nitelikleri. Kimliğinde `tortoise` geçen modeller kemik desenli çizilir.
2. `npm run glasses` ile görseli üretin.
3. `node backend/scripts/export_frontend_data.mjs` ile seed dosyasını güncelleyin.
4. `cd backend && .venv/bin/python -m app.seed` ile veri tabanına ekleyin. Mevcut kayıtlar silinmez.

Çerçevenin dış kenarı ile menteşe, 1200 px genişliğindeki görselin içinde kalmalıdır: yarı genişlik ve menteşe payı yaklaşık 7 cm'yi geçmemeli.

### Sınırlamalar

- Prototip eşikleri gerçek yüz verisiyle **kalibre edilmedi**. Sentetik testler algoritmanın tutarlılığını doğrular, gerçek yüzlerde doğruluğu kanıtlamaz.
- Yüz uzunluğu saç çizgisinden değil yüz ağının üst sınırından ölçülür. Alnı yüksek ya da kısa kişilerde L sapabilir.
- Çene hattı sakal veya gölgede MediaPipe tahminine dayanır.
- Ten kontrolü renk tabanlıdır: tene yakın renkte saç, güçlü renkli ışık veya makyaj yanıltabilir.
- Kamera lensi (geniş açı, yakın mesafe) yüz oranlarını perspektifle bozabilir. 50 cm civarı mesafe önerilir.

## Yüz şekli: SVM modu (Aşama 14)

Aşama 13'te seçilen model: **RBF SVM, 21 özellik** (C = 30, γ = 0,25/21; sürüm `svm-rbf-21f-v1`).

**İşlem hattı**
1. Tarayıcıda her karede geometrik tahmincinin kalite kapıları (poz, kadraj, uzaklık, ağız, makul oran, alın)
   değerlendirilir. Kapılardan geçen karelerde 21 özellik hesaplanır (`src/core/faceShapeFeatures.js`; Python
   eğitim koduyla birebir aynı formüller).
2. Son 60 geçerli karenin her özellik için medyanı alınır (en az 30 kare; `src/core/mlFeatureWindow.js`).
3. İstek **her karede değil**: geometrik ölçüm "hazır" iken, en az 2 sn arayla ve özellikler %1'den fazla
   değiştiyse gönderilir; hata sonrası 10 sn beklenir. Aynı anda en fazla bir istek vardır.
4. Her isteğe sıra numarası ve ölçüm dönemi eklenir; sırası bozulan, gecikmiş ya da önceki kişiye ait yanıtlar
   gösterilmez (`src/core/mlPredictor.js`). Yüz kaybolup tahminci sıfırlanınca eski sonuç silinir.
5. Sunucu: StandardScaler → RBF SVM, bire-bir oylama (10 ikili karşılaştırma). Sonuç: etiket + her sınıfın
   kazandığı karşılaştırma sayısı (en fazla 4).

**Arayüzde neler gösterilmez:** Güven yüzdesi (SVM olasılık için kalibre edilmedi); oylar "x/4" olarak gösterilir.
**Elmas** sınıfı yoktur (veri setinde yok); karşılaştırmada geometrik yöntem "elmas" derse bu açıkça belirtilir.

**Öneriler:** Öneri puanı oranlara dayandığı için SVM modunda tahmin edilen sınıfın tipik oranları (prototip)
kullanılır; geometrik modda kişinin ölçülen oranları. Panel hangi yönteme göre önerildiğini yazar. SVM
kullanılamazsa öneriler geometrik ölçüme döner ve bu belirtilir.

**Gizlilik:** Kamera görüntüsü ve 478 yüz noktası tarayıcıdan çıkmaz. Sunucuya yalnızca 21 sayı (oran/açı)
gönderilir; veri tabanına yazılmaz, günlüğe yazılmaz.

**Gerçek sonuçlar (Aşama 13, aynı 969 görüntülük test kümesi)** — ayrıntılar [ml/results/RAPOR.md](ml/results/RAPOR.md):

| Yöntem | Test doğruluk | Test makro F1 (%95 GA) |
|---|---|---|
| Geometrik (mevcut, 6 sınıf) | 0,465 | 0,415 [0,386–0,440] |
| Random Forest · 21 özellik | 0,675 | 0,672 [0,643–0,701] |
| **SVM (RBF) · 21 özellik** | **0,709** | **0,705 [0,675–0,732]** |

> Bu değerler veri setinin etiketleriyle **uyumdur**; gerçek dünyadaki yüz şekli doğruluğu değildir. Etiketler
> gürültülüdür, veri seti yalnızca kadın ünlülerden oluşur, kişi bazlı sızıntı tamamen önlenemedi ve canlı kamera
> performansı ölçülmedi.

**Ölçülen gecikme (MacBook Air M2, yerel):** Tarayıcıdan Vite proxy üzerinden 40 ardışık tahmin isteği:
medyan 7,2 ms, p95 9,1 ms, en fazla 13,1 ms (model yükleme ≈ 18 ms, tek tahmin ≈ 5 ms sunucuda).
Gecikme ve kamera FPS'i Algoritma Modu → "7 · Makine öğrenmesi (SVM)" adımında canlı izlenir.

## Algoritma Modu

Sunum ve anlatım içindir. Varsayılan olarak **kapalıdır**. Kapalıyken kare döngüsü bu modu tek bir `if` ile atlar:
ek çizim, hesap ya da React güncellemesi yapılmaz, panel içeriği de çizilmez.

Açıkken her karede yalnızca **mevcut hesapların çıktıları** çizilir (`computePlacement`, `measureFace`,
`FaceShapeEstimator`). Yeni bir algoritma yoktur ve filtre davranışı değişmez. Çizimler iki katmandadır:

| Katman | Aynalı mı? | İçerik |
|---|---|---|
| Nokta canvas'ı | evet (videoyla aynı ham piksel koordinatı) | noktalar, ağ, çizgiler, halkalar |
| Etiket canvas'ı (`.stage-labels`) | hayır | sayılar, 3D eksenler; ham x ekranda `genişlik − x` konumunda |

Her katman paneldeki **Katmanlar** bölümünden ayrı açılıp kapatılır:

1. **Yüz noktaları:** 478 nokta bölgelere göre renklenir: yüz ovali, göz, kaş, iris, dudak (MediaPipe kontur
   listeleri) ve burun (kanonik ağdan seçilmiş yaklaşık liste). İsteğe bağlı olarak z derinliğine göre
   renklenir ya da yüz ağı (tesselasyon) çizilir. Kritik noktalar (33, 133, 362, 263) beyaz halkayla gösterilir;
   gözlük yerleştirmesi yalnızca bu dört göz köşesine dayanır.
   **Yalnızca yüz noktaları** düğmesi diğer katmanları kapatır; noktaların gerçek yüzle hizasını tek başına
   kontrol etmek içindir. **Varsayılan katmanlar** önceki seçime döner.
2. **2D yerleştirme:**
   - Göz merkezleri: R = (p₃₃ + p₁₃₃)/2, L = (p₃₆₂ + p₂₆₃)/2.
   - Referans çizgisi: Δ = L − R, d = |Δ|, θ = atan2(Δy, Δx). Kesikli yatay çizgi θ = 0'dır.
   - Ölçek: sx = d₂D / d_görsel, sy = d₃D / d_görsel. d_görsel, PNG'deki iki göz noktası arasıdır (540 px).
   - Afin matris: a = sx·cos θ, b = sx·sin θ, c = −sy·sin θ, d = sy·cos θ. (e, f) ötelemesi görseldeki göz
     orta noktasını yüzdeki göz merkezine taşır. Canvas `setTransform(a, b, c, d, e, f)` ile
     x′ = a·x + c·y + e, y′ = b·x + d·y + f uygular.
   - Mavi kesikli dörtgen, dönüştürülmüş gözlük görselinin sınırıdır. Panel canlı matrisi gösterir.
3. **3D kafa pozu:**
   - Eksen gizmosu gözlük merkezinde çizilir: X kırmızı, Y yeşil, Z mavi (yüzün baktığı yön). Eksenler,
     filtrelenmiş kuaterniyonun dönme matrisi sütunlarıdır (`poseAxes`).
   - Sağ üst köşede yaw, pitch ve roll değerleri gösterilir.
   - Three.js dönüşümü: `quaternion` matrisin dönme kısmından gelir. `position` göz merkezidir (X = x, Y = −y).
     `scale` px/cm = d₃D / 6,3 cm'dir.
   - 3D modda occlusion maskeleri renkli gösterilebilir.
4. **One Euro filtresi:**
   - Gri halkalar ham göz merkezleri, yeşil noktalar filtreli değerlerdir. Filtre kapatılınca üst üste düşerler.
   - Panelde α = r/(r+1), r = 2π·fc·Δt formülü, minCutoff, beta ve dCutoff açıklamaları, titreme RMS
     değerleri ve ham/filtreli zaman grafiği bulunur.
5. **Yüz şekli (deneysel):**
   - Kamera üzerinde alın (54–284), elmacık (234–454), çene (172–397) ve çene ucu (149–378) genişlikleri, yüz
     uzunluğu (10–152) ve çene köşesi açıları (234–172–152, 454–397–152) çizilir. Yanlarına elmacık
     genişliğine bölünmüş oranları yazılır.
   - Panel bu karenin oranlarını, medyanı ve ortalama yüzü yan yana gösterir.
   - Altı kabul koşulu tek tek ✓/✗ ile listelenir: poz, kadraj, uzaklık, ağız, makul oran, alın. Sıra,
     tahmin edicinin reddetme önceliğiyle aynıdır (`evaluateGates`).
   - Sınıflandırma gerçek yüz verisiyle doğrulanmamıştır.
6. **Performans:**
   - Algoritma çizimi kendi süre kalemiyle (`Algoritma`) ölçülür.
   - Panel, mod açıkken ve kapalıyken alınan FPS ve kare süresi örneklerini ayrı ayrı ortalar
     (`ModeComparison`). Mod değişiminden sonraki 1,5 sn atılır.
   - FPS kamerayla sınırlı olduğundan asıl karşılaştırma kare süresidir.
   - Ölçülen CPU çizim maliyeti (Chrome, M2, 1280×720): varsayılan katmanlar ≈ 0,09 ms/kare, ağ dahil tüm
     katmanlar ≈ 0,15 ms/kare.
7. **Makine öğrenmesi (SVM):** SVM ya da Karşılaştır modunda canlı durum: model sürümü, özellik penceresi
   (kare sayısı, dönem), istek kararı ve nedeni (ör. "kalite kapıları", "en kısa aralık", "değişmedi"), son
   tahmin, gerçek API gecikmesi (son / medyan / p95), gönderilen / yanıtlanan / atılan / hatalı istek sayıları ve
   kamera FPS'i.
8. **Akademik karşılaştırma:** Aşama 13'ün gerçek sonuçları (`src/data/mlResults.json`, `ml/export_model.py`
   tarafından üretilir; elle yazılmış değer yoktur): veri seti ve temizleme, 21 özelliğin tanımları,
   Geometrik / RF / SVM doğruluk ve makro F1 (güven aralıklarıyla), sınıf bazlı F1, karışıklık matrisleri,
   özellik önemi, eğitim ve tahmin süreleri, McNemar testleri ve sınırlılıklar.

## Performans ölçümü

**Teknik ayrıntılar → Performans ölçümü** paneli, gerçek kamerayla 7 senaryoluk bir ölçüm protokolü çalıştırır:
Algoritma Modu kapalı/açık, varsayılan/tüm katmanlar, 2D/3D, One Euro kapalı/açık (sabit ve hareketli baş).
Her senaryo 3 sn ısınma ve 10 sn (ya da 20 sn) kayıttan oluşur. Ölçülen değerler:
- FPS;
- kare süresi ve aşama süreleri (ortalama ve p95);
- göz merkezi titremesi (ham/filtreli, azalma yüzdesi);
- filtre gecikmesi.

Sonuçlar JSON/CSV olarak indirilebilir ya da Markdown tablo olarak kopyalanabilir. Hepsi yalnızca tarayıcıda
kalır. Koşullar ve adımlar için [docs/olcum-protokolu.md](docs/olcum-protokolu.md) dosyasına bakın.

Sentetik filtre benchmark'ı (yapay gürültü ve hareket; gerçek kamera ölçümü değildir):

```bash
npm run bench:filter
```

### Gerçek kamera sonuçları (31.10.2026)

Koşullar: tek cihaz (Mac), Chrome 156, MediaPipe GPU, 1280×720 @ 30 FPS kamera, 3 tekrar. Tablolar
`node scripts/summarize-measurements.mjs` ile `docs/olcumler/` dosyalarından üretilir.

- **FPS:** Yedi senaryonun hepsinde ortalama ≈30. Bu, kameranın kare hızı sınırıdır.
- **Kare işleme süresi:** Ortalama 16,6–17,3 ms, p95 20,7–22,5 ms. 30 FPS için kare bütçesi 33,3 ms'dir.
- **Darboğaz:** Kare süresinin %94–98'i MediaPipe tespiti.
- **Ek çizim maliyetleri:** Algoritma Modu ≈0,18 ms (varsayılan) ve ≈0,60 ms (tüm katmanlar); 3D çizim ≈0,31 ms.
  Senaryolar arasındaki toplam kare süresi farkları, tekrarlar arası değişimden küçük olduğu için bu
  özelliklere atfedilmez.
- **Sabit başta One Euro:** Göz merkezi titremesini geçerli tekrarlarda %13–30 azalttı. Ham titreme zaten
  ≈0,2–0,6 px. Sentetik benchmark'taki %86'dan düşüktür.
- **Hareketli baş:** Yüz tespit oranı bazı tekrarlarda %90'ın altına düştü (%75–87). Filtrenin hareketli
  baştaki gecikmesi bu ölçümlerle kesin olarak belirlenemedi.

Ayrıntı ve yorumlar: [teknik rapor, Bölüm 13](docs/teknik-rapor.md#13-performans-karşılaştırmaları-gerçek-ölçüm).

## Testler

```bash
npm test               # 28 dosyada 511 test (Vitest; tarayıcı ve kamera gerekmez)
cd backend && .venv/bin/pytest   # 12 dosyada 200 test (PostgreSQL test veri tabanı gerekir)
npm run build          # üretim derlemesi
npm run bench:filter   # sentetik One Euro benchmark'ı
```

Testler şunları kapsar:
- geometri (göz merkezleri, afin dönüşüm), kafa pozu ve 3D model;
- occlusion, One Euro filtresi ve stabilizatör;
- yüz şekli ölçümü, tahmin edici koşulları ve öneriler;
- MediaPipe kanonik yüz ağıyla landmark hizalama ve bölge doğruluğu;
- Algoritma Modu çizimleri, ölçüm altyapısı, kamera durum makinesi;
- ekran görüntüsü ve arayüz;
- backend: katalog, değerlendirmeler, hesaplar, admin, PostgreSQL şeması (pytest);
- güvenlik: SQL enjeksiyonu denemeleri (giriş, admin araması, yol parametresi), HTML/script içeren yorum ve adların
  yalnızca veri olarak saklanması, oturum çerezi bayrakları (`HttpOnly`, `SameSite=Strict`, `Path=/api`), yetkisiz
  ve pasif hesap erişimi;
- SVM: 21 özelliğin Python ile aynı hesaplandığı (kanonik yüz, 1e-9), özellik sırasının model manifest'iyle aynı
  olduğu, API tahminlerinin eğitimdeki scikit-learn modeliyle aynı olduğu (60 referans girdi), geçersiz / eksik /
  fazla / aralık dışı / NaN özellik, liste hâlinde (sırası belirsiz) gönderim, eksik ya da bozuk model (SHA-256),
  bağlantı hatası, sürüm uyuşmazlığı, sırası bozulan ve eski yanıtların atılması, hız sınırı, özelliklerin
  kaydedilmediği ve günlüğe yazılmadığı.

Python–JS özellik tutarlılığı ayrıca gerçek görüntülerle denetlenir: `ml/.venv/bin/python ml/parity_check.py`
(300 gerçek görüntüde en büyük fark 5,7e-14).

Sentetik testler algoritmanın tasarlandığı gibi çalıştığını gösterir; gerçek yüzlerde doğruluk kanıtı değildir.

## Teknik sınırlamalar

- **Yüz şekli (geometrik)** tahmini elle belirlenmiş prototip oranlara dayanır. Aşama 13'te etiketli test kümesinde
  ölçüldü: makro F1 0,415, doğruluk 0,465. Paneldeki yüzdeler benzerliktir, doğruluk oranı değildir.
- **Tek yüz** takip edilir. Kadrajda birden fazla kişi varsa ilk algılanan kullanılır.
- **Işık ve kamera kalitesi** sonucu etkiler: karanlık ortam, arkadan ışık ya da düşük çözünürlük noktaları titretir,
  alın kontrolünü yanıltabilir.
- **Gözlük modelleri** parametrik olarak üretilmiştir; gerçek marka/model ölçülerini birebir yansıtmaz. Gözlük
  ölçüsü ortalama göz bebeği mesafesine (6,3 cm) göre ayarlanır.
- **3D mod** WebGL ister. Desteklenmezse uygulama 2D moda düşer. Occlusion yüz ağı ve basit bir kafa elipsoidiyle
  yapılır; saç ve kulaklar modellenmez.
- **Performans** cihaza bağlıdır. Ölçümler tek bir Mac'te (Chrome, GPU) yapıldı ve kameranın 30 FPS sınırına
  ulaştı. Başka donanımda, CPU çıkarımında ya da mobilde ölçülmedi. One Euro filtresi gerçek kare süresini
  kullandığı için davranışı FPS'ten büyük ölçüde bağımsızdır.
- **Tarayıcı:** Chrome ile test edildi. Safari ve Firefox'ta `requestVideoFrameCallback` ve WebGL davranışları
  farklılık gösterebilir; kapsamlı olarak denenmedi.
- **Ekran:** Masaüstü ve tablet (≥ 768 px) için tasarlandı. Telefon genişliğinde (375 px) taşma olmadan çalışır;
  geniş tablolar yatay kaydırılır.
- **SVM:** Test kümesindeki makro F1 ≈ 0,71 etiket uyumudur, gerçek dünya doğruluğu değildir. Veri seti yalnızca
  kadın ünlülerden oluşur (makyaj, stüdyo ışığı); etiketler gürültülüdür; aynı kişinin fotoğrafları eğitim ve
  testte olabilir. Model tek fotoğrafla değerlendirildi; canlı kameradaki (çok kareli medyan) başarısı ölçülmedi.
  Elmas sınıfı yoktur. SVM modu için backend gerekir.

## Hesaplar ve admin paneli (Aşama 11)

Backend'i çalıştırma ve ilk admin hesabını oluşturma adımları [backend/README.md](backend/README.md)'de.

- **Misafir:** Kamera, 2D/3D deneme, yüz şekli analizi, öneriler, ekran görüntüsü ve yorumları okuma.
  Hesap gerekmez.
- **Kullanıcı:** Başlıktaki **Giriş yap** → kayıt / giriş. Değerlendirmeler panelinde puan ve yorum yazma
  (gözlük başına bir değerlendirme; sonradan **Düzenle** / **Sil**), **♡ Favorilere ekle**. Başlıktaki adınıza
  tıklayınca profil sayfası (`#/profil`): hesap bilgisi, favoriler (**Dene** ile deneme ekranına döner),
  değerlendirmeler.
- **Admin:** Başlıkta **Admin paneli** (`#/admin`): genel bakış (kullanıcı, gözlük, yorum, ortalama puan),
  katalog (gözlük ekle / düzenle / pasife al), kullanıcılar (arama, pasife alma), yorumlar (silme).
- Sayfa değişince deneme ekranı yalnızca gizlenir; kamera ve yüz takibi kesilmez.

**Güvenlik özeti:** Parolalar scrypt ile özetlenir (Python standart kütüphanesi, ek bağımlılık yok).
Oturum, sunucu tarafında tutulan rastgele bir anahtardır. Bu anahtar tarayıcıda `HttpOnly` +
`SameSite=Strict` çerezde durur, veri tabanında ise yalnızca SHA-256 özeti saklanır. Başka siteden gelen yazma
istekleri Origin denetimiyle reddedilir; giriş denemeleri hız sınırına tabidir. Rol, arayüzde yalnızca görünüm
içindir: her admin isteği sunucuda yeniden denetlenir. Kayıt formu her zaman `user` rolü verir; admin yalnızca
sunucuda çalıştırılan komutla oluşturulur.

**Katalog yönetimi ve 2D/3D varlıklar:** Yeni gözlüğün 2D görseli `public/glasses/` altındaki mevcut PNG'lerden
seçilir (1200×460, göz noktaları sabit). 3D model aynı parametrelerden (cam, köprü, çerçeve) tarayıcıda üretilir.
Yeni bir çerçeve için özel PNG gerekiyorsa önce `npm run glasses` ile üretilmelidir; panel dosya yüklemez.
Gözlükler silinmez, pasife alınır: katalogdan ve önerilerden kalkar, yorum ve favorileri korunur.

## Aşamalar

- [x] **Aşama 0:** Kurulum, kamera, performans ölçüm altyapısı
- [x] **Aşama 1:** Yüz noktası tespiti (478 nokta, canvas çizimi, yüz yok uyarısı)
- [x] **Aşama 2:** 2D gözlük yerleştirme (göz merkezleri, mesafe, eğim açısı, afin dönüşüm)
- [x] **Aşama 3:** 3D gözlük (Three.js): kafa pozu matrisi, 3D model, occlusion, 2D/3D geçişi
- [x] **Aşama 4:** Stabilizasyon (One Euro filtresi): titreme azaltma, ham/filtreli karşılaştırma paneli (tamamlandı)
- [x] **Aşama 5:** Yüz şekli tahmini ve gözlük önerileri: oranlar, çok kareli tahmin, güvenilirlik kontrolleri, 6 çerçeve (tamamlandı)
- [x] **Aşama 6:** Profesyonel arayüz: yeni düzen, katalog, kamera durumları, ekran görüntüsü (tamamlandı)
- [x] **Aşama 7:** Algoritma Modu: landmark bölgeleri, yerleştirme geometrisi, kafa pozu eksenleri, filtre ve yüz şekli görselleştirmesi (tamamlandı)
- [x] **Aşama 8:** Son doğrulama, performans ölçümü ve teknik rapor (tamamlandı; rapor final sürümde 27 bölüm)
- [x] **Aşama 9:** Backend: FastAPI + PostgreSQL ile gözlük kataloğu ve öneri kuralları
- [x] **Aşama 10:** PostgreSQL yönetimi ve frontend–backend entegrasyonu (puan/yorum, katalog API'den)
- [x] **Aşama 11:** Kullanıcı ve admin sistemi: hesaplar, roller, favoriler, profil, admin paneli (tamamlandı)
- [x] **Aşama 12:** Yüz şekli veri seti araştırması ve özellik çıkarımı ([ml/README.md](ml/README.md); tamamlandı)
- [x] **Aşama 13:** Random Forest / SVM eğitimi ve geometrik algoritmayla karşılaştırma ([ml/results/RAPOR.md](ml/results/RAPOR.md); tamamlandı)
- [x] **Aşama 14:** SVM entegrasyonu (FastAPI servisi, Geometrik / SVM / Karşılaştır modları) ve akademik karşılaştırma paneli (tamamlandı)
- [x] **Final:** Uçtan uca kontroller, güvenlik testleri, tek komutla başlatma, teknik rapor (PDF/DOCX), sunum ve savunma notları

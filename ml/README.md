# Aşama 12 — Yüz şekli veri seti araştırması ve özellik çıkarımı

Amaç: mevcut geometrik yüz şekli sınıflandırmasına (src/core/faceShape.js) alternatif olarak, gerçek
etiketli bir veri setiyle eğitilecek küçük bir makine öğrenmesi modeli (Random Forest / SVM) için
zemini hazırlamak. **Bu aşamada model eğitilmedi.** Mevcut algoritma değiştirilmedi.

## 1. Mevcut algoritma (özet)

| Adım | Ayrıntı |
|---|---|
| Nokta tespiti | MediaPipe Face Landmarker, 478 nokta + 4×4 kafa pozu matrisi (`face_landmarker.task`) |
| Ölçümler | Alın 54↔284, elmacık 234↔454, çene köşesi 172↔397, çene ucu 149↔378, yüz uzunluğu 10↔152 (3D, z·genişlik); çene köşesi açısı 234–172–152 (2D, iki yanın ortalaması) |
| Normalizasyon | Hepsi elmacık genişliğine bölünür → 5 özellik: **L, F, J, C** (oran) ve **A** (derece) |
| Sınıflandırma | 6 prototip (oval, yuvarlak, kare, kalp, uzun, elmas), σ ağırlıklı uzaklık → olasılık. Prototipler kanonik yüzden elle kaydırıldı; **gerçek veriyle kalibre edilmedi** |
| Güvenilirlik | Kapılar: poz (|yaw|,|pitch| ≤ 12°, |roll| ≤ 15°), elmacık ≥ 110 px, kadraj, ağız kapalı, makul oranlar, alın görünür (YCrCb ten kontrolü); 30+ karenin medyanı, MAD kararlılık kontrolü |

## 2. Veri seti karşılaştırması

Bilgiler Kaggle API ve Hugging Face API'den 05.12.2026'da okundu.

| Veri seti | Görüntü / sınıf | Etiket güvenilirliği | Denge | Erişim / lisans | Sınıf uyumu | M2'de işlenebilirlik | Karar |
|---|---|---|---|---|---|---|---|
| [niten19/face-shape-dataset](https://www.kaggle.com/datasets/niten19/face-shape-dataset) (Kaggle) | 5.000 / 5 (kalp, uzun, oval, yuvarlak, kare) | Orta–düşük: etiketleme yöntemi belirtilmemiş; kadın ünlü fotoğrafları; aşağıda doğrulanmış etiket hataları | Tam dengeli (1.000/sınıf, 800 eğitim + 200 test) | Kaggle hesabı gerekir; **CC0** beyan edilmiş (fotoğrafların telif hakkı yükleyene ait olmayabilir → yalnızca akademik çalışma, yeniden dağıtım yok) | 5/6 (elmas yok) | 670 MB; 5.000 görüntü 67 s | **Seçildi** |
| [bkprocovid19/face_shape](https://huggingface.co/datasets/bkprocovid19/face_shape) (Hugging Face) | Aynı arşiv | — | — | Girişsiz indirilebilir; lisans belirtilmemiş | — | — | Bu kopya kullanıldı: boyut (670.249.355 B) ve açılmış boyut (727.687.097 B) Kaggle'ın bildirdiğiyle birebir aynı |
| [codernotme/face_shape](https://huggingface.co/datasets/codernotme/face_shape) (HF) | ~10.480 / 5 | Bilinmiyor: test klasörleri niten19 ile aynı yapıda, eğitim klasörleri ~1.900/sınıf (kaynağı belirsiz, olası tekrar/artırma) | Dengeli | MIT beyan edilmiş, kaynak belirtilmemiş | 5/6 | Kolay | Kaynağı doğrulanamadığı için kullanılmadı |
| [attanmhd/face-shape-oval-round-square](https://www.kaggle.com/datasets/attanmhd/face-shape-oval-round-square) | niten19'un 3 sınıflık alt kümesi | niten19 ile aynı | — | MIT (türev) | 3/6 | Kolay | Alt küme; ek bilgi yok |
| [zeyadkhalid/faceshape-processed](https://www.kaggle.com/datasets/zeyadkhalid/faceshape-processed) | niten19'un kırpılmış yüzleri | niten19 ile aynı | — | CC0 | 5/6 | Kolay | Kırpma, alın/çene noktalarını bozabilir; ham sürüm tercih edildi |
| [riandanalysis/faceshape-roboflow](https://www.kaggle.com/datasets/riandanalysis/faceshape-roboflow), Roboflow Universe projeleri | ~5.000 / 5 | niten19 türevi; 640×640'a **en-boy oranı bozularak** gerilmiş | — | Lisans bilinmiyor / proje başına değişken | 5/6 | Kolay | Gerilme oranları (L, A) bozar → **uygun değil** |
| [kutayahin/glass-match-ai-faces](https://www.kaggle.com/datasets/kutayahin/glass-match-ai-faces) | ~184.000 | Açıklamaya göre MediaPipe ile **yapay olarak üretilmiş** | — | CC0, 21 GB | — | Büyük | **Reddedildi**: yapay etiketler gerçek etiket yerine kullanılamaz |
| Sunhem & Pasupa (2016), Pasupa vd. (2019, *Expert Systems with Applications*) | 500 / 5 (kadın ünlüler) | Uzman bilgisine dayalı olduğu belirtiliyor | Dengeli | Herkese açık indirme bağlantısı bulunamadı | 5/6 | Kolay | Erişilemedi |

Sonuç: Herkese açık, gerçek etiketli ve sınıflarımıza uyan pratik tek kaynak **niten19**'dur; diğerleri
onun kopyası veya türevi, ya da yapaydır. **Elmas** sınıfı için gerçek etiketli açık veri bulunamadı.

## 3. Pilot çalışma (tüm 5.000 görüntü)

Ortam: MacBook Air M2, 16 GB, macOS 14; Python 3.13, mediapipe 1.1.1 (CPU), aynı `.task` modeli.

| Ölçüm | Sonuç |
|---|---|
| Süre | 5.000 görüntü 66,9 s; tespit medyan 8,4 ms (p95 9,5 ms) |
| Okunamayan dosya | 2 (`heart (633)`, `square (84)`: bozuk/kesik JPEG) |
| Yüz bulunamayan | 0 |
| Birden fazla yüz | 6 (ilk yüz kullanıldı) |
| Görüntü boyutu | medyan 450×577; en kısa kenar 101 px; 220 görüntünün kısa kenarı < 200 px |
| Canlı sistemin tüm kapılarından geçen | 1.510 / 4.998 (%30) |
| Reddetme nedenleri (birden fazla olabilir) | poz 1.717 (çoğunlukla pitch), ağız açık 1.654 (gülümseme), alın kapalı 948, yüz küçük 486, oran dışı 163, kadraj 15 |

Kapılardan geçme oranı sınıfa göre çok değişiyor (kalp 144, kare 497). Kalp sınıfında gülümseyen ve
başı eğik fotoğraf daha fazla. Kapılar tek başına filtre olarak kullanılırsa sınıf dengesi bozulur.

### Python ↔ JavaScript tutarlılığı

`parity_check.py` rastgele 300 görüntünün noktalarını hem Python'a hem uygulamanın kendi JS
modüllerine (`faceShape.js`, `headPose.js`, `skinCheck.js`) verdi. Sonuç: **geçti.**

| Büyüklük | En büyük fark |
|---|---|
| L, F, J, C, ağız açıklığı | ≤ 7·10⁻¹⁶ |
| A, açı farkı | ≤ 9·10⁻¹⁴ derece |
| Olasılık / fark (margin) | ≤ 2·10⁻¹⁴ |
| Tahmin edilen şekil | 300/300 aynı |
| Yaw/pitch/roll | ≤ 7,4·10⁻⁶ derece (JS kuaterniyon üzerinden, Python doğrudan matristen hesaplıyor; float32 matris) |
| Alın ten oranı | 0 (aynı pikseller verildiğinde) |

Sınırlamalar: Python piksel örnekleyicisi, tarayıcıdaki gibi 160 px'e küçültme yapmaz. Tarayıcıdaki
MediaPipe (GPU/WASM) noktaları Python CPU çıktısından küçük farklar gösterebilir. Bu fark ölçülmedi.

### Veri kalitesi

Kopya tespiti için üç yöntem kullanıldı:
- **MD5:** birebir aynı dosyalar.
- **dHash:** 8×8 algısal özet.
- **Nokta uzaklığı:** piksel uzayında hizalanmış 478 nokta arasındaki RMS uzaklık (elmacık genişliği birimiyle).

dHash tek başına benzer kadrajlı farklı kişileri de eşleştirdi; bu görsel kontrolle doğrulandı, bu yüzden yalnızca aday olarak kullanıldı. Eşikler de görsel kontrolle seçildi: RMS ≤ 0,0045 neredeyse hep aynı fotoğraf veya aynı çekim; 0,0045–0,0065 aralığında aynı fotoğraf ile aynı kişinin farklı fotoğrafları karışık.

| Bulgu | Sayı |
|---|---|
| Birebir aynı dosya (MD5) | 4 grup |
| Kopya grubu (aynı fotoğraf / aynı çekim) | 130 grup, 274 görüntü; tekilleştirmede 144 görüntü atılır |
| **Etiketi çelişen kopya grubu** (aynı fotoğraf farklı sınıfta, ör. yuvarlak ↔ kare, uzun ↔ oval) | 8 grup |
| **Eğitim/test sızıntısı** (test görüntüsünün eğitimde kopyası var) | 40 grup, 41 test görüntüsü |
| Belirsiz bölgedeki çiftler (çoğu aynı kişi, farklı fotoğraf) | 115 |

Temizlik sonrası 4.846 görüntü kalıyor (eğitim 3.894, test 952), sınıf başına 959–977 görüntüyle denge
korunuyor.

**Kimlik sızıntısı:** Aynı ünlüler veri setinde çok kez geçiyor. Yüz tanıma modeli olmadan bunu tam
ölçemiyoruz; ölçebildiğimiz yalnızca yakın kopyalar. Orijinal eğitim/test ayrımına güvenilmemeli.

### Etiket güvenilirliği ve özelliklerin ayırt ediciliği (model eğitilmeden)

η² (eta kare), sınıf etiketinin bir özelliğin varyansının ne kadarını açıkladığıdır (0–1):

| Özellik | η² |
|---|---|
| L (uzunluk / elmacık) | 0,54 |
| A (çene köşesi açısı) | 0,44 |
| mid_jaw (çene ortası genişliği) | 0,26 |
| J (çene / elmacık) | 0,26 |
| C (çene ucu) | 0,15 |
| chin_height | 0,12 |
| F (alın) | 0,08 |
| temple | 0,08 |
| eye_outer, forehead_height, lower_face | ≤ 0,04 |

Mevcut geometrik algoritmanın veri seti etiketleriyle uyumu (doğruluk değil, uyum; rastgele ≈ 0,20):

| Küme | Uyum |
|---|---|
| Yüz bulunan tüm görüntüler (4.998) | 0,444 |
| Tüm kapılardan geçenler (1.510) | 0,437 |

Karışıklık matrisinden öne çıkanlar:
- **Uzun:** 774/1.000 uyumlu.
- **Oval:** 813/1.000 uyumlu.
- **Kalp:** yalnızca 23/1.000 uyumlu, 794'ü oval tahmin edildi.
- **Yuvarlak:** 110/1.000 uyumlu, 603'ü oval tahmin edildi.

Sebep iki yönlü:
- **Prototipler:** Ortalama değerler mevcut prototiplerden farklı. Veri setindeki "kalp" yüzlerinin ortalama L değeri (1,24) ovalden bile büyük; çene oranı (J 0,79) ovalle aynı.
- **Etiket tanımı:** Veri setinin "kalp" tanımı, algoritmanın "geniş alın + dar çene" tanımıyla örtüşmüyor. Etiketlerin bir kısmı muhtemelen saç modeli veya görünüm üzerinden verilmiş.

## 4. Çıkarılabilecek özellikler

- **Mevcut 5 özellik:** L, F, J, C, A.
- **Pilotta hesaplanan ek oranlar:** şakak (21↔251), dış göz köşeleri (33↔263), çene ortası (136↔365), çene yüksekliği, alın yüksekliği, alt yüz yüksekliği.
- **Eklenebilecekler:** Yüz ovali konturunun (36 nokta) hizalanmış koordinatları ya da bu konturdan farklı yüksekliklerde genişlik profili (ör. 10 seviye); iki çene açısı ayrı ayrı; çene eğrisi eğriliği.
- **Kalite ve kontrol değişkenleri** (model girdisi değil, filtre veya analiz için): yaw, pitch, roll, ağız açıklığı, alın ten oranı.

## 5. Random Forest / SVM eğitim planı (Aşama 13, onay bekliyor)

1. **Temizlik:** Okunamayan 2 dosyayı, etiketi çelişen 8 kopya grubunu ve kopyaları çıkar (4.846 görüntü).
2. **Ayrım:** Orijinal eğitim/test ayrımını kullanma. Yakın kopya ve belirsiz bölge çiftlerinden oluşan grupları aynı tarafta tutarak 5 katlı **gruplu, tabakalı çapraz doğrulama** yap; %20'lik sabit bir test kümesini sona sakla.
3. **Filtre:** Canlı sistemle uyum için poz ≤ 20° ve kadraj kapısı. Ağız açıklığı filtre yerine özellik ya da analiz değişkeni olsun; filtre olursa kalp sınıfı yarıya iner.
4. **Özellik setleri:**
   - (a) mevcut 5 özellik;
   - (b) 5 + 6 ek oran;
   - (c) b + kontur genişlik profili.
   Ölçekleme yalnızca eğitim katında öğrenilsin.
5. **Modeller:**
   - Random Forest: 300–500 ağaç, max_depth, min_samples_leaf ızgarası.
   - SVM (RBF): C ve γ ızgarası, `class_weight="balanced"`.
   - Karşılaştırma tabanları: mevcut geometrik algoritma ve çoğunluk sınıfı.
6. **Ölçütler:**
   - Makro F1, sınıf başına doğruluk ve duyarlılık, karışıklık matrisi.
   - Olasılık kalibrasyonu (Brier skoru).
   - Önyükleme (bootstrap) ile güven aralığı.
7. **Uygulamaya entegrasyon (ayrı onayla):** Model küçükse (SVM ya da sığ RF) parametreler JSON olarak dışa aktarılıp tarayıcıda çalıştırılabilir. Geometrik algoritma silinmez; iki yöntem yan yana gösterilebilir.

**Tahmini süre (M2):** Bu süreler ölçülmedi, veri boyutuna dayanan kestirimlerdir.
- Özellik çıkarımı yapıldı: ~1 dk.
- Random Forest, 5 kat, birkaç onluk hiperparametre kombinasyonu: ~1–3 dk.
- RBF SVM, 5×5 ızgara, 5 kat (~4.000 örnek, ≤ 60 özellik): ~1–2 dk.
- Toplam: 10 dakikanın altında. CNN veya GPU gerekmez.

**Beklenti:** Etiket gürültüsü ve kimlik tekrarı nedeniyle yüksek doğruluk beklenmemeli. Bu veri setinde
bildirilen yüksek CNN doğrulukları (ör. Hugging Face'te 0,85 beyan eden modeller) orijinal ayrımdaki sızıntıdan etkilenmiş olabilir; bunu doğrulamadık. Sonuçlar "bu veri setinin
etiketleriyle uyum" olarak raporlanmalı, gerçek yüz şekli doğruluğu olarak sunulmamalı.

## 6. Sınırlamalar

- **Kapsam:** Yalnızca kadın ünlüler; makyaj, saç ve stüdyo fotoğrafı ağırlıklı. Erkekler ve farklı yaş grupları için genellenebilirlik bilinmiyor.
- **Elmas sınıfı:** Açık ve gerçek etiketli kaynak yok; model 5 sınıflı olur, elmas yalnızca geometrik algoritmada kalır.
- **Etiketler:** Etiketleme yöntemi belgelenmemiş ve doğrulanmış hatalar var.
- **Tek kare:** Pilot tek fotoğrafla çalışıyor; canlı sistem 30+ karenin medyanını kullanıyor.
- **Lisans:** Fotoğrafların telif durumu belirsiz. Veri seti ve ondan çıkarılan noktalar Git'e eklenmez; görüntüler yeniden dağıtılmaz.

## Çalıştırma

Veri seti proje dışında durur: `goruntu-isleme-projesi/veri/niten19/`. Arşivin SHA-256 özeti `4b0c3f42…d025efe`.

```bash
/opt/homebrew/bin/python3.13 -m venv ml/.venv && ml/.venv/bin/pip install -r ml/requirements.txt
D="../veri/niten19/FaceShape Dataset"
ml/.venv/bin/python -I ml/extract_features.py --data "$D"        # features.csv, landmarks.npz
ml/.venv/bin/python -I ml/parity_check.py --data "$D" --n 300    # Python ↔ JS
ml/.venv/bin/python -I ml/audit.py                               # audit.json, duplicate_groups.json
```

`ml/out/`, `ml/.venv/` ve veri seti `.gitignore` kapsamındadır.

## Aşama 13: model eğitimi ve karşılaştırma

Sonuçlar, grafikler ve yeniden üretme komutları [results/RAPOR.md](results/RAPOR.md) dosyasında.
Betikler: [train.py](train.py) (temizlik, gruplu iç içe CV, RF/SVM, test) ve [plot_results.py](plot_results.py).

## Aşama 14: modelin dışa aktarımı ve canlı sisteme bağlanması

```bash
ml/.venv/bin/python -I ml/export_model.py          # Aşama 13 çıktıları (ml/out/models) gerekir
ml/.venv/bin/python -I ml/make_feature_fixture.py  # tests/fixtures/mlFeaturesCanonical.json (JS ↔ Python)
```

`export_model.py` seçilen SVM'i (RBF, 21 özellik) JSON'a aktarır ve 4 846 temiz görüntünün tamamında
scikit-learn ile aynı sonucu verdiğini doğrular. Üretilenler: `backend/models/face_shape_svm.json` (Git dışında),
`backend/app/ml/model_manifest.json` (sürüm, SHA-256, özellik sırası), `backend/tests/fixtures/svm_reference.json`
ve arayüzdeki akademik panelin verisi `src/data/mlResults.json`. Servisin kullanımı:
[backend/README.md](../backend/README.md#yüz-şekli-svm-servisi-aşama-14).

# Gerçek Zamanlı Sanal Gözlük Deneme Sistemi — Teknik Rapor

**Ders:** Görüntü İşleme · **Tarih:** Aralık 2026 (ilk sürüm: 31 Ekim 2026)  
**Kaynak kod:** https://github.com/senanurceylan/virtual-glasses-try-on  
**Biçim:** Üniversiteye ait özel bir şablon verilmediği için standart akademik rapor düzeni (özet, yöntem, deney,
sonuç, kaynakça) kullanılmıştır.

> **Okuma notu.** Bu raporda dört tür bilgi birbirinden ayrı tutulmuştur:
> - **[Gerçek ölçüm]:** gerçek kamerayla ya da gerçek sistemde, tek bir cihazda (MacBook Air M2) toplanan veriler.
> - **[Sentetik]:** bilinen yapay girdilerle yapılan testler ve benchmark'lar. Algoritmanın tasarlandığı gibi
>   çalıştığını gösterir; gerçek dünya doğruluğunu kanıtlamaz.
> - **[Teorik]:** yöntemlerin formül ve gerekçeleri.
> - **[Veri seti etiket uyumu]:** herkese açık bir yüz şekli veri setinin etiketlerine göre hesaplanan doğruluk ve
>   F1 değerleri (Bölüm 13–17). Etiketler gürültülüdür ve veri seti dar bir kitleyi temsil eder; bu değerler
>   **gerçek dünyadaki yüz şekli doğruluğu değildir** ve canlı kamera performansını göstermez.

---

## İçindekiler

1. Proje başlığı
2. Özet
3. Projenin amacı ve kapsamı
4. Problem tanımı
5. Kullanılan teknolojiler
6. Sistem mimarisi
7. Görüntü işleme yöntemleri
8. MediaPipe ve yüz noktaları
9. 2D ve 3D gözlük yerleştirme
10. Geometrik dönüşümler
11. One Euro filtresi
12. Geometrik yüz şekli algoritması
13. Veri seti ve veri ön işleme
14. Özellik çıkarımı
15. Random Forest ve SVM modelleri
16. Deneysel yöntem
17. Model karşılaştırmaları
18. Performans sonuçları
19. FastAPI ve PostgreSQL mimarisi
20. Veri tabanı şeması
21. Kullanıcı ve admin sistemi
22. Test sonuçları
23. Güvenlik ve gizlilik
24. Uygulama ekran görüntüleri
25. Sınırlamalar ve gelecek çalışmalar
26. Sonuç
27. Kaynakça

Ek A — Tekrar üretilebilirlik

## 1. Proje başlığı

**Gerçek Zamanlı Sanal Gözlük Deneme Sistemi**
*(Real-time Virtual Glasses Try-On: MediaPipe yüz noktaları, 2D/3D yerleştirme, geometrik ve makine öğrenmesi
tabanlı yüz şekli analizi)*

Web kamerasından alınan görüntüde yüzü ve 478 yüz noktasını gerçek zamanlı izleyen, gözlük modellerini yüze uygun
konum, ölçek ve açıyla yerleştiren, yüz şeklini iki yöntemle (elle tanımlanmış geometrik prototipler ve veri
setiyle eğitilmiş bir SVM) tahmin ederek çerçeve öneren bir web uygulamasıdır. Destekleyici bileşenler olarak
FastAPI + PostgreSQL ile katalog, değerlendirme ve kullanıcı/admin sistemi bulunur.

## 2. Özet

Bu çalışmada web tarayıcısında çalışan, gerçek zamanlı bir sanal gözlük deneme sistemi geliştirilmiştir.
Sistem, kullanıcının kamera görüntüsünü yalnızca istemci tarafında işler; hiçbir görüntü sunucuya gönderilmez.

- **Yüz takibi:** Her karede MediaPipe Face Landmarker ile 478 yüz noktası ve 4×4 kafa pozu matrisi elde edilir.
- **2D yerleştirme:** Gözlük görseli, göz köşelerinden hesaplanan göz merkezlerine bir afin dönüşümle
  (öteleme, dönme, anizotropik ölçek) yerleştirilir.
- **3D yerleştirme:** Parametrik olarak üretilmiş bir gözlük modeli, kafa pozu kuaterniyonu ve piksel ölçekli
  ortografik kamerayla çizilir. Gözlük saplarının kafa arkasında gizlenmesi için yüz ağı ve kafa elipsoidinden
  oluşan, yalnızca derinliğe yazan maskeler kullanılır.
- **Stabilizasyon:** Yerleştirme parametrelerindeki titreme One Euro filtresiyle azaltılır.
- **Yüz şekli ve öneri:** Normalize yüz oranlarından altı yüz şekli için prototip tabanlı, açıklanabilir bir
  tahmin üretilir ve buna göre sezgisel (heuristic) çerçeve önerileri yapılır.
- **Algoritma Modu:** Ara işlem adımları kamera görüntüsü üzerinde canlı gösterilir.
- **Backend (Aşama 9–11):** FastAPI + PostgreSQL ile gözlük kataloğu, öneri kuralları, puan/yorum, kullanıcı
  hesapları, favoriler ve admin paneli. Görüntü ya da yüz noktası sunucuya gönderilmez.
- **Makine öğrenmesi (Aşama 12–14):** Herkese açık bir veri setinin (4 846 temiz görüntü, 5 sınıf) yüz
  noktalarından 21 geometrik özellik çıkarılmış; Random Forest ve RBF SVM, gruplu iç içe çapraz doğrulamayla
  eğitilip geometrik algoritmayla aynı test kümesinde karşılaştırılmıştır. Seçilen SVM, FastAPI'de ayrı bir
  servis olarak çalışır; tarayıcı yalnızca 21 oranın çok kareli medyanını gönderir.

İlk sürümde sistem 312 otomatik testle doğrulanmıştır (son durumda 511 frontend + 200 backend testi; Bölüm 22). Tek bir cihazda (1280×720 / 30 FPS kamera, Chrome 156, MediaPipe GPU
çıkarımı) yapılan üç tekrarlı ölçümde tüm senaryolarda ortalama hız yaklaşık 30 FPS'tir. Bu değer kameranın kare
hızı sınırıdır. Ortalama kare işleme süresi 16,6–17,3 ms arasındadır ve bu sürenin %94–98'ini yüz noktası
tespiti oluşturur.

## 3. Projenin amacı ve kapsamı

**Amaçlar**
- Tarayıcıda, kurulum gerektirmeden çalışan ve görüntüyü cihaz dışına çıkarmayan bir sistem.
- Hem 2D (görsel tabanlı) hem 3D (model tabanlı) yerleştirme ve aralarında kesintisiz geçiş.
- Her algoritmanın test edilebilir ve görselleştirilebilir olması (Algoritma Modu).
- Performansın ölçülebilir ve tekrar üretilebilir olması (ölçüm protokolü).

**Kapsam dışı**
- Birden fazla yüz: yalnızca bir yüz takip edilir (`numFaces = 1`).
- Gerçek marka/model gözlüklerin ölçüleri: çerçeveler parametrik olarak üretilmiştir.
- Kişiye özel göz bebeği mesafesi ölçümü: ölçek, ortalama göz bebeği mesafesi varsayımına dayanır.
- Yüz şekli sınıflandırmasının *kendi topladığımız* etiketli veriyle doğrulanması (Aşama 13–14'te yalnızca
  herkese açık bir veri setinin etiketleriyle karşılaştırma yapılmıştır; kamera görüntüsü toplanmamıştır).
- Mobil cihazlarda ve Safari/Firefox'ta kapsamlı test.

## 4. Problem tanımı

Gözlük alışverişinin çevrimiçi yapılması, kullanıcının çerçeveyi yüzünde görmeden seçmesini gerektirir.
Sanal deneme sistemleri bu sorunu artırılmış gerçeklik ile çözmeyi amaçlar. Problem, görüntü işleme açısından
şu alt problemlere ayrılır:

1. **Yüz geometrisinin kestirimi:** Tek bir RGB kameradan, her karede yüzün konumunu, ölçeğini ve yönünü bulmak.
2. **Geometrik yerleştirme:** Gözlük modelini bu geometriye göre görüntü düzlemine dönüştürmek.
3. **Görünürlük (occlusion):** Gözlüğün kafa tarafından örtülmesi gereken kısımlarını gizlemek.
4. **Zamansal kararlılık:** Kareden kareye oluşan tahmin gürültüsünün gözlükte titreme yaratmasını engellemek.
5. **Gerçek zamanlılık:** Tüm bunları tarayıcıda kare hızına yetişecek sürede yapmak.

Ek olarak, ölçülen yüz oranlarından yaklaşık bir yüz şekli tahmini ve buna dayalı çerçeve önerisi üretilmiştir.

## 5. Kullanılan teknolojiler

| Bileşen | Sürüm | Kullanım amacı |
|---|---|---|
| MediaPipe Tasks Vision (`@mediapipe/tasks-vision`) | 1.1.1 | Face Landmarker: 478 nokta, kafa pozu matrisi |
| Three.js | 0.186.1 | 3D gözlük modeli, ortografik kamera, occlusion |
| React | 19.3.1 | Arayüz bileşenleri |
| Vite | 8.3.5 | Geliştirme sunucusu ve derleme |
| Vitest | 5.0.5 | Birim ve arayüz testleri |
| resvg-js | 2.6.2 | Yalnızca derleme betiğinde: gözlük SVG'lerinden PNG üretimi |
| Web API'leri | — | `getUserMedia` (kamera), `requestVideoFrameCallback` (kare döngüsü), Canvas 2D, WebGL |
| FastAPI · Pydantic | 0.165 · 2 | REST API, istek şeması doğrulama (Aşama 9–14) |
| PostgreSQL · SQLAlchemy · psycopg · Alembic | 16 · 2.1 · 3 · — | Veri tabanı, ORM, sürücü, şema göçleri |
| pytest | — | Backend testleri (ayrı `_test` veri tabanında) |
| Python MediaPipe · scikit-learn · NumPy | 1.1.1 · 1.9.1 · 2 | Yalnızca çevrimdışı: veri setinden özellik çıkarımı ve model eğitimi (`ml/`) |

Dış görüntü işleme kütüphanesi (ör. OpenCV) kullanılmamıştır. Geometri, filtreleme, yüz şekli ve ten kontrolü
hesapları proje içinde, React'ten bağımsız saf JavaScript modülleri (`src/core`) olarak yazılmıştır.

## 6. Sistem mimarisi

Sistem üç parçadan oluşur: (i) tüm görüntü işlemenin yapıldığı tarayıcı uygulaması, (ii) katalog, hesap ve SVM
tahmini için FastAPI sunucusu, (iii) PostgreSQL veri tabanı. Ayrıca, yalnızca geliştirme sırasında çalıştırılan
çevrimdışı bir Python ortamı (`ml/`) veri setinden özellik çıkarır ve modelleri eğitir.

![Sistem mimarisi](diyagramlar/mimari.svg)

*Şekil 1. Sistem mimarisi ve gizlilik sınırı.*

### 6.1 Katmanlar

```
src/core/        Saf, test edilebilir mantık (geometri, filtre, yüz şekli, öneri, ölçüm, ML özellikleri)
src/render/      Canvas 2D ve Three.js çizimleri
src/hooks/       React ile core arasındaki köprü (kamera, model, kare döngüsü, ölçüm, SVM istekleri)
src/components/  Arayüz bileşenleri;  src/pages/  profil ve admin sayfaları
src/api/         Backend istemcisi (tek ağ erişim noktası)
backend/app/     FastAPI: routers/, models.py (SQLAlchemy), schemas.py (Pydantic), ml/ (SVM servisi)
backend/alembic/ Şema göçleri (0001 katalog/yorum/kurallar, 0002 kullanıcı/oturum/favori)
ml/              Çevrimdışı Python: özellik çıkarımı, veri denetimi, eğitim, modelin dışa aktarımı
```

Backend kapalıyken kamera, deneme, geometrik analiz ve öneriler çalışır; katalog yerel kopyadan yüklenir,
hesap işlemleri ve SVM "kullanılamıyor" olarak gösterilir.

## 7. Görüntü işleme yöntemleri

Görüntü işleme hattı her kamera karesinde tarayıcıda çalışır ve şu yöntemleri birleştirir:

| Adım | Yöntem | Bölüm |
|---|---|---|
| Yüz ve nokta tespiti | Evrişimli sinir ağı tabanlı yüz ağı kestirimi (MediaPipe Face Landmarker) | 8 |
| Geometrik ölçüm | Nokta koordinatlarından uzaklık, açı ve oran hesabı; normalize oranlar | 9, 12, 14 |
| Geometrik dönüşüm | 2D afin dönüşüm, 3D dönme (kuaterniyon), ortografik izdüşüm | 9, 10 |
| Zamansal filtreleme | One Euro uyarlanır alçak geçiren filtre | 11 |
| Görünürlük | Derinlik tamponuna yazan maskelerle occlusion | 9 |
| Renk analizi | Alın bölgesinde ten rengi kontrolü (YCbCr, BT.601) | 12 |
| Çok kareli kestirim | Kalite kapıları + özellik bazında medyan | 12, 19 |
| Sınıflandırma | Prototip benzerliği (geometrik) ve RBF SVM (öğrenilmiş) | 12, 15 |

![Görüntü işleme akışı](diyagramlar/isleme-hatti.svg)

*Şekil 2. Kare başına görüntü işleme akışı.*

### 7.1 Kare başına işlem hattı (`src/hooks/useFaceTracking.js`)

```
kamera karesi (requestVideoFrameCallback)
  → [Tespit]       MediaPipe Face Landmarker (VIDEO modu): 478 nokta + 4×4 dönüşüm matrisi
  → [Yerleştirme]  göz merkezleri, mesafe, açı; matristen kuaterniyon
                   → One Euro stabilizasyonu
                   → 2D afin matris ve 3D poz (ikisi de filtrelenmiş ölçümden)
  → [Çizim]        2D gözlük canvas'ı; nokta/geometri katmanları
  → [Algoritma]    yalnızca Algoritma Modu açıkken
  → [3D çizim]     yalnızca 3D modda: Three.js, occlusion
  → [Yüz şekli]    oran ölçümü + çok kareli tahmin; her 10 karede bir alın ten kontrolü
```

Kare döngüsü React durumuna bağlı değildir. Paneller, son sonuçları referanslar üzerinden periyodik olarak
(4–5 Hz) okur. Böylece arayüz yeniden çizimi kare döngüsünü yavaşlatmaz.

### 7.2 Görüntü katmanları ve aynalama

Video ve tüm canvas'lar aynı iç çözünürlüğe (video çözünürlüğü, ör. 1280×720) ve aynı `object-fit: cover`
yerleşimine sahiptir. Ayna görüntüsü, video ile çizim canvas'larını içeren kapsayıcıya tek bir CSS
`scaleX(−1)` dönüşümüyle verilir. Tüm hesaplar aynalanmamış ham görüntü koordinatlarında yapılır.

Yazı içeren katmanlar (Algoritma Modu etiketleri, durum göstergeleri) aynalanmamış kapsayıcıdadır. Bu katmanda
ham x koordinatı ekranda `W − x` konumuna yazılır. Hizalamanın doğruluğu Bölüm 22'deki testlerle sınanmıştır.

## 8. MediaPipe ve yüz noktaları

### 8.1 Model [Teorik]

Google'ın MediaPipe Face Landmarker görevi kullanılmıştır [1]. Model paketi iki aşamalıdır:
1. **BlazeFace** tabanlı yüz tespit edicisi yüzü bulur [2].
2. **Yüz ağı modeli** yüz bölgesinden 478 adet 3D noktayı kestirir: 468 yüz yüzeyi noktası ve 10 iris
   noktası [3][4].

Paket, isteğe bağlı olarak bir dönüşüm matrisi de üretir. Bu matris, kanonik (ortalama) yüz modelinin metrik
uzaydaki noktalarını o kareye eşleyen katı dönüşümü Procrustes analiziyle kestirir [5]. Noktalar normalize
koordinatlardadır:
- x, y ∈ [0, 1], görüntü genişliği ve yüksekliğine göre;
- z göreli derinliktir ve x ile yaklaşık aynı ölçektedir; mutlak mesafe değildir.

### 8.2 Uygulama (`src/core/faceLandmarker.js`)

| Ayar | Değer |
|---|---|
| Çalışma modu | `VIDEO` (kareler zaman damgasıyla; model kareler arası takip yapar) |
| `numFaces` | 1 |
| `minFaceDetectionConfidence`, `minFacePresenceConfidence`, `minTrackingConfidence` | 0,5 (varsayılan değerler [1]) |
| Dönüşüm matrisi | açık (`outputFacialTransformationMatrixes`) |
| Blendshape | kapalı (kullanılmıyor) |
| Hızlandırıcı | önce GPU (WebGL), başarısız olursa CPU |

Piksel dönüşümü: `p = (x·W, y·H, z·W)`. Burada W, H video çözünürlüğüdür.

Yüz var/yok durumu histerezisle izlenir (`facePresence.js`):
- 8 kare art arda yüz bulunamazsa "kayıp" sayılır;
- yüz 2 kare art arda bulunursa yeniden "görünür" olur.

Tek karelik tespit kaçırmaları kullanıcı uyarısını yanıp söndürmez.

### 8.3 Bölge sınıflandırması (Algoritma Modu)

Noktalar görselleştirme için yedi bölgeye ayrılır: yüz ovali, göz, kaş, iris, dudak, burun, diğer.
- **Oval, göz, kaş, iris ve dudak:** MediaPipe'ın kontur bağlantı listelerinden alınır.
- **Burun:** Kütüphanenin bu sürümü burun konturu vermediğinden, kanonik yüz ağından seçilmiş yaklaşık
  40 noktalık bir listedir.

Bölgelerin anatomik yerleri, model dosyasındaki kanonik yüz ağı üzerinde otomatik testle doğrulanmıştır
[Sentetik]:
- kaşlar gözlerin üstünde;
- burun orta hatta, göz ile dudak arasında ve yüzün en önünde;
- dudaklar burnun altında;
- oval noktaları yüz çevresinde.

## 9. 2D ve 3D gözlük yerleştirme

### 9.1 Göz merkezleri ve referans çizgisi (`src/core/eyeGeometry.js`)

Göz bebeği yerine göz köşeleri kullanılır, çünkü göz köşeleri bakış yönünden etkilenmez:

- R = (p₃₃ + p₁₃₃) / 2: kişinin sağ gözü (dış ve iç köşe)
- L = (p₃₆₂ + p₂₆₃) / 2: kişinin sol gözü

Bu iki merkezden şu büyüklükler türetilir:
- Δ = L − R
- d₂D = √(Δx² + Δy²)
- d₃D = √(Δx² + Δy² + Δz²)
- θ = atan2(Δy, Δx)
- merkez c = (R + L) / 2

### 9.2 Poz

- **Dönme:** Dönüşüm matrisi ayrıştırılır (konum, kuaterniyon, ölçek). Yalnızca dönme kısmı (birim
  kuaterniyon) kullanılır. Euler açıları 'YXZ' sırasıyla raporlanır: yaw (y), pitch (x), roll (z).
- **Konum ve ölçek:** Matrisin öteleme kısmı MediaPipe'ın varsaydığı sanal perspektif kameraya göredir. Gerçek
  kameranın iç parametreleri bilinmediğinden konum ve ölçek matristen alınmaz; landmark'lardan hesaplanır:
  - konum = göz merkezi c'nin dünya koordinatı (c_x, −c_y, −c_z);
  - ölçek: px/cm = d₃D / 6,3 cm.
- **Ölçek varsayımı:** 3D model santimetre cinsinden kurulmuştur. 6,3 cm, yetişkin göz bebeği mesafesi için
  literatürde verilen ortalamaya yakın bir değerdir [7]. Gerçek mesafe kişiden kişiye değiştiğinden, gözlüğün
  mutlak boyutu yaklaşıktır.

### 9.3 Occlusion (`src/render/three/occluders.js`)

Gözlük sapları kafa yana döndüğünde kafanın arkasında kalmalıdır. Bunun için renk tamponuna yazmayan
(`colorWrite = false`), yalnızca derinlik tamponuna yazan iki görünmez maske kullanılır [8]:

1. **Yüz ağı maskesi:** 478 noktadan her karede güncellenen gerçek yüz yüzeyi. Üçgenler MediaPipe tesselasyon
   kenarlarından elde edilir.
2. **Kafa elipsoidi:** Yüz ağı kafanın yalnızca önünü kapsar. Arka kısım için kafa pozuna bağlı bir elipsoid
   kullanılır (yerel merkez (0; 1,0; −8,6) cm, yarıçaplar (6,9; 9,2; 9,6) cm).

Çizim iki geçişte yapılır:
1. Maskeler (`renderOrder = −1`) ve saplar çizilir. Saplar derinlik testinden geçemezse gizlenir.
2. Derinlik tamponu temizlenir; ön çerçeve, camlar ve köprü çizilir. Böylece ön çerçeve burunla kesişip
   kırpılmaz.

**Sınırlama:** Saç ve kulaklar modellenmemiştir; elipsoid kaba bir kafa yaklaşımıdır.

## 10. Geometrik dönüşümler

### 10.1 Afin dönüşüm [Teorik + uygulama]

Gözlük görseli 1200×490 piksellik bir PNG'dir. Görseldeki göz noktaları (çapalar) a_R = (330, 230) ve
a_L = (870, 230) konumundadır; aralarındaki mesafe d_g = 540 px, açıları θ_g = 0'dır. Dönüşüm, görseli bu
çapalar yüzdeki göz merkezlerine oturacak şekilde ölçekler, döndürür ve öteler [6]:

```
sx = d₂D / d_g          sy = d₃D / d_g          φ = θ − θ_g
a = sx·cos φ            c = −sy·sin φ
b = sx·sin φ            d =  sy·cos φ
e = c_x − (a·m_x + c·m_y)      f = c_y − (b·m_x + d·m_y)      (m: çapaların orta noktası)

x′ = a·x + c·y + e
y′ = b·x + d·y + f      → Canvas setTransform(a, b, c, d, e, f)
```

**Anizotropik ölçek (sx ≠ sy).** Kafa yana döndüğünde göz çizgisinin görüntüdeki izdüşümü (d₂D) kısalır.
Derinlik bileşenini içeren d₃D ise yaklaşık sabit kalır. Yatay ölçeğin d₂D'den, dikey ölçeğin d₃D'den alınması,
düz bir görselde yanal dönüşün yaklaşık bir karşılığıdır. Gerçek bir perspektif dönüşüm değildir; büyük yaw
açılarında 3D mod tercih edilmelidir.

### 10.2 Koordinat sistemleri (`src/core/headPose.js`)

| Uzay | Eksenler |
|---|---|
| Video pikseli | x sağa, y aşağı, z kameradan uzağa |
| Three.js dünyası (bu projede) | X = x, Y = −y, Z = −z (x sağa, y yukarı, z kameraya doğru) |
| MediaPipe metrik uzayı | sağ el kuralı, y yukarı, z kameraya doğru, birim cm [5] |

### 10.3 Kamera modeli (`src/render/three/GlassesScene.js`)

Sahne, sınırları video pikselleriyle çakışan bir ortografik kamerayla çizilir. Böylece 3D gözlük 2D moddakiyle
aynı göz merkezine oturur. Bu, zayıf perspektif (weak perspective) yaklaşımıdır [6]: Webcam senaryosunda yüzün
kameraya uzaklığı yüzün kendi derinliğinden çok büyük olduğundan, perspektif bozulması küçüktür. Yaklaşımın
avantajı gerçek kameranın görüş açısını gerektirmemesidir.

## 11. One Euro filtresi

### 11.1 Yöntem [Teorik] (Casiez, Roussel ve Vogel [9])

```
α(fc, Δt) = r / (r + 1),   r = 2π · fc · Δt
ẋ  = (x − x̂ₖ₋₁) / Δt
ẋ̂ = ẋ̂ₖ₋₁ + α(dCutoff, Δt) · (ẋ − ẋ̂ₖ₋₁)
fc = minCutoff + β · |ẋ̂|
x̂ = x̂ₖ₋₁ + α(fc, Δt) · (x − x̂ₖ₋₁)
```

- Yavaş harekette fc ≈ minCutoff olur ve güçlü yumuşatma yapılır (titreme azalır).
- Hızlı harekette fc büyür ve filtre ham değeri yakından izler (gecikme azalır).
- Δt gerçek kare zaman damgalarından alınır. Böylece filtre farklı FPS'lerde saniye cinsinden benzer davranır.

### 11.2 Uygulama (`src/core/oneEuroFilter.js`, `src/core/stabilizer.js`)

Parametreler: minCutoff = 1,0 Hz, β = 2,0, dCutoff = 1,0 Hz (arayüzden ayarlanabilir).

| Kanal | Filtrelenen büyüklük | Normalizasyon |
|---|---|---|
| Konum | göz orta noktası (x, y, z) | hız, göz arası mesafeye bölünür ("saniyede kaç IPD"), böylece β uzaklıktan bağımsızdır |
| Ölçek | log d₂D, log d₃D | oransal değişim |
| Açı | θ | ±π sarmasına karşı açı farkı sarılır |
| Dönme | kuaterniyon | açısal hız; yumuşatma küresel doğrusal ara değerle (slerp) [10] |

- **Ortak durum:** 2D ve 3D modlar aynı filtrelenmiş durumu kullanır. Bu yüzden modlar arası geçişte sıçrama olmaz.
- **Sıfırlama:** Yüz kaybolduğunda ya da kareler arasında 0,5 sn'den uzun boşluk olduğunda filtre durumu
  sıfırlanır. Böylece yeniden görünen yüz eski konumdan "kayarak" gelmez.

## 12. Geometrik yüz şekli algoritması

> **Önemli:** Bu bölümdeki sınıflandırma, gerçek etiketli bir yüz veri kümesiyle eğitilmemiş ve
> doğrulanmamıştır. Prototip değerleri, kanonik yüz modeline göre literatürdeki niteliksel tanımlar yönünde
> elle belirlenmiştir. Sonuç, kullanıcıya "yaklaşık tahmin" olarak sunulur.

### 12.1 Ölçümler (`src/core/faceShape.js`)

| Ölçü | Landmark'lar | Uzay |
|---|---|---|
| Alın genişliği | 54 ↔ 284 | 3D |
| Elmacık genişliği (normalizasyon birimi) | 234 ↔ 454 | 3D |
| Çene genişliği | 172 ↔ 397 | 3D |
| Çene ucu genişliği | 149 ↔ 378 | 3D |
| Yüz uzunluğu | 10 ↔ 152 | 3D |
| Çene köşesi açısı | 234–172–152 ve 454–397–152 (iki yanın ortalaması) | 2D |
| Ağız açıklığı | iç dudak çiftleri 13↔14, 82↔87, 312↔317 ortalaması | 3D |

**Normalize oranlar** (ölçek ve uzaklıktan bağımsız):
- L = uzunluk / elmacık
- F = alın / elmacık
- J = çene / elmacık
- C = çene ucu / elmacık
- A = çene köşesi açısı (°)

Kanonik yüzde bu değerler L = 1,153, F = 0,819, J = 0,775, C = 0,419, A = 132,2°'dir.

### 12.2 Sınıflandırma

Her şekil bir prototip vektörüyle tanımlanır:

| Şekil | L | F | J | C | A (°) |
|---|---|---|---|---|---|
| Oval | 1,20 | 0,82 | 0,76 | 0,41 | 134 |
| Yuvarlak | 1,05 | 0,81 | 0,80 | 0,43 | 140 |
| Kare | 1,07 | 0,84 | 0,85 | 0,47 | 127 |
| Kalp | 1,15 | 0,87 | 0,72 | 0,37 | 133 |
| Uzun | 1,32 | 0,81 | 0,78 | 0,42 | 132 |
| Elmas | 1,17 | 0,75 | 0,71 | 0,38 | 136 |

Ölçek parametreleri σ_L = 0,05, σ_F = σ_J = σ_C = 0,03 ve σ_A = 5°'dir. Sınıflandırma şöyle yapılır:

```
d²(s) = Σₖ ((rₖ − protoₖ(s)) / σₖ)²
P(s)  = exp(−d²(s)/2) / Σ_s′ exp(−d²(s′)/2)
```

En yüksek olasılıklı şekil tahmindir. Sonuç ancak P ≥ 0,6 ve ikinci şekle göre fark ≥ 0,3 ise "belirgin"
olarak sunulur; aksi halde iki şekil arasında kalındığı belirtilir. P değeri bir benzerlik ölçüsüdür;
**doğrulanmış bir doğruluk oranı değildir.**

### 12.3 Güvenilirlik koşulları (`src/core/faceShapeEstimator.js`)

Bir karenin ölçümü yalnızca aşağıdaki koşulların hepsi sağlanırsa örneğe eklenir. İlk sağlanmayan koşul
kullanıcıya bildirilir.

1. **Baş düz:** |yaw| ≤ 12°, |pitch| ≤ 12°, |roll| ≤ 15°.
2. **Kadraj:** Ölçülen noktalar kadraj içinde.
3. **Uzaklık:** Elmacık genişliği ≥ 110 px.
4. **Ağız kapalı.** Açık ağız çeneyi indirip L'yi büyütür. Histerezis uygulanır: açıklık > 0,045 olunca "açık"
   durumuna geçilir, < 0,03 olunca çıkılır.
5. **Makul oranlar:** Oranlar makul aralıkta ve iki çene açısı farkı ≤ 15°.
6. **Alın görünür.** Ten oranı ≥ 0,6. Bu oran YCrCb uzayında yanak ten modeline göre hesaplanır [11]:
   - eşikler: |ΔCr|, |ΔCb| ≤ max(2,5σ, 6) ve Y ≥ 0,55·μ_Y;
   - her 10 karede bir, en uzun kenarı 160 px'e küçültülmüş görüntüden örneklenir.

Kararlılık için son 60 geçerli örneğin her oranda **medyanı** alınır. En az 30 örnek gerekir. Medyan mutlak
sapma (MAD) eşiği aşılırsa ölçüm "kararsız" sayılır ve tahmin verilmez. Yüz 15 kare boyunca görünmezse
örnekler silinir; kameranın önüne başka biri geçmiş olabilir.

### 12.4 Değerlendirme

**[Sentetik]** 51 test, istenen oranlara sahip sentetik yüzlerle şunları doğrular:
- ölçümlerin oranları geri bulması;
- ölçek ve roll değişimine dayanıklılık;
- küçük yaw'da (±10°) kararlılık;
- büyük yaw'da (25°) çene açısının bozulduğunun ve bu yüzden reddedildiğinin gösterilmesi;
- ağız histerezisi;
- medyanın aykırı karelere dayanıklılığı.

Bu testler algoritmanın **iç tutarlılığını** gösterir: prototipe göre üretilmiş bir yüz o prototip olarak
sınıflanır. Gerçek yüzlerde sınıflandırma doğruluğu hakkında bilgi vermez. İlk sürümde etiketli veri
olmadığından doğruluk, kesinlik, duyarlılık ya da F1 değeri raporlanmamıştı. Aşama 13'te geometrik algoritma
değiştirilmeden herkese açık bir veri setinde de değerlendirilmiştir (Bölüm 17: makro F1 0,415). Bu da
gerçek dünya doğruluğu değil, gürültülü etiketlerle uyumdur.

**[Gerçek gözlem, nitel]** Gerçek kamera testlerinde güvenilirlik koşullarının (baş dönük, ağız açık, uzak,
saç alnı kapatıyor) uyarıları beklendiği gibi verdiği gözlenmiştir. Bu gözlem tahminin doğru olduğu anlamına
gelmez.

### 12.5 Gözlük öneri sistemi

Öneriler, optik perakendede yaygın olan "denge ve karşıtlık" ilkesinin sayısal bir yorumudur. Bilimsel olarak
doğrulanmış bir model değil, **estetik/sezgisel (heuristic) bir yaklaşımdır.** Puan, yüz şekli etiketine değil
doğrudan ölçülen oranlara dayanır. Böylece iki şekil arasında kalan yüzler de tutarlı puan alır
(`src/core/recommendations.js`).

**Yüz tanımlayıcıları** (kanonik yüze göre, [−2, 2] ile sınırlı):

```
uzunluk     = (L − 1,153) / 0,08
köşelilik   = (132,2 − A) / 6
üst ağırlık = ((F − J) − 0,044) / 0,06
elmacık     = (0,797 − (F + J)/2) / 0,035
```

**Çerçeve nitelikleri:** köşelilik ∈ [0, 1], üst ağırlık, alt ağırlık ve cam derinliği (yükseklik/genişlik).
Otuz çerçeve tek bir parametrik tanımdan hem 2D görsel hem 3D model olarak üretilir. Cam hattı süper elips
ya da (isteğe bağlı `sides`) köşeleri yuvarlatılmış çokgendir (altıgen, sekizgen; `polyRotation` ile asimetrik
geometrik). Çerçeve tipi tam, yarım (üst yay + misina), çerçevesiz (yalnızca cam kenarı) ya da browline
(ince metal çerçeve + asetat kaş) olabilir; asetat için opaklık (şeffaf asetat) ve çift köprüde üst köprü
yüksekliği tanımlanabilir. Bu seçenekler tanımlı değilken eski davranış birebir korunur. İlk on iki model
(Wayfarer, Yuvarlak, Kare, Dikdörtgen, Aviator, Cat-eye, Oval, Büyük Kare, Panto, İnce Dikdörtgen, Kedi Gözü,
Yuvarlak Kemik) değiştirilmemiştir; teslim aşamasında eklenen on sekiz model Bölüm 22.5'te listelenmiştir.
Eklenen modellerin öneri nitelikleri (köşelilik, üst/alt ağırlık) mevcutlarla aynı ölçekte geometrilerine göre
elle atanmıştır ve gerçek kullanıcı verisiyle doğrulanmamıştır. Katalog arayüzünde modeller geometriden türetilen
beş şekil grubuna (yuvarlak/oval, köşeli/geometrik, kedi gözü/kelebek, pilot/sportif, çerçevesiz/yarım) ve
malzemeye göre süzülebilir; kart görselleri tembel yüklenir.

**Kurallar** (puan = 50 + 18·Σ ağırlık·katkı, [0, 100] ile sınırlı):

| Kural | Ağırlık | İlke |
|---|---|---|
| Karşıtlık | 1,3 | köşeli yüz → yuvarlak çerçeve; yumuşak hatlı yüz → köşeli çerçeve |
| Uzunluk | 0,8 | uzun yüz → derin cam; kısa yüz → sığ, geniş cam |
| Denge | 0,8 | alnı geniş yüz → altı ağır çerçeve; çenesi baskın yüz → üstü ağır çerçeve |
| Elmacık | 0,6 | elmacık baskın yüz → üst kenarı vurgulu, yumuşak hatlı çerçeve |

Her öneri, katkısı belirgin kuralların metinsel gerekçesiyle sunulur. **[Sentetik]** 41 test kuralların
tutarlılığını sınar; örneğin kare yüzde yuvarlak çerçevenin ilk üçte, yuvarlak yüzde köşeli ve sığ
dikdörtgen çerçevenin önde olması. Bu testler önerilerin kullanıcı memnuniyetini ölçmez.

## 13. Veri seti ve veri ön işleme

Gerçek etiketli veri olmadan yüz şekli sınıflandırmasının doğruluğu hakkında bir şey söylenemeyeceği için
herkese açık veri setleri araştırılmıştır (`ml/README.md`). Gerçek etiketli, sınıflarımıza uyan ve pratik olarak
kullanılabilen tek kaynak niten19 "Face Shape Dataset" olmuştur [15]. Yapay (algoritmayla) etiketlenmiş ya da
en-boy oranı bozulmuş türev setler, oranları bozacağı veya etiketleri gerçek olmadığı için kullanılmamıştır.
Kendi kamera görüntülerimiz toplanmamıştır.

- **Kaynak:** Herkese açık "Face Shape Dataset" (niten19; 5 sınıf: kalp, uzun, oval, yuvarlak, kare; sınıf başına
  1 000 görüntü). Veri seti ve yüz görüntüleri depoya eklenmemiştir.
- **Temizleme:** 5 000 ham görüntü → 2 okunamayan, etiketi çelişen kopya gruplarındaki 20 görüntü ve 132 kopya
  atıldı → **4 846 temiz görüntü**. Kopyalar algısal özet (dHash) + yüz noktası benzerliğiyle doğrulandı.
- **Ayrım:** `StratifiedGroupKFold` (seed 13) ile 3 877 geliştirme / 969 nihai test. Hizalanmış nokta RMS ≤ 0,0065
  olan görüntüler aynı gruba kondu (4 753 grup); bir grup hem eğitim hem testte bulunmaz.
- **Etiket gürültüsü:** Etiketleme yöntemi belgelenmemiştir; aynı fotoğrafın farklı sınıflarla etiketlendiği
  durumlar bulundu. Etiketler "doğru yüz şekli" değil, veri setini hazırlayanların yargısıdır.
- **Kişi bazlı sızıntı:** Kimlik bilgisi yoktur, yüz tanıma kullanılmadı. Aynı ünlünün farklı fotoğrafları hem
  eğitimde hem testte olabilir; sonuçlar bu nedenle iyimser olabilir.
- **Kapsam:** Veri seti yalnızca kadın ünlülerden oluşur (makyaj, stüdyo ışığı, profesyonel kamera). Erkekler,
  farklı yaş grupları ve web kamerası görüntüleri için genellenebilirlik ölçülmemiştir. Elmas sınıfı yoktur.

**Ön işleme adımları**
1. Her görüntüde MediaPipe Face Landmarker (Python, sürüm 1.1.1; canlı sistemle aynı model) ile 478 nokta
   çıkarıldı; yüz bulunamayan ya da okunamayan dosyalar atıldı.
2. Kopyalar algısal özet (dHash) ile adaylandı, hizalanmış yüz noktası uzaklığıyla doğrulandı (aynı fotoğrafın
   yeniden boyutlanmış/kırpılmış hâlleri). Aynı gruptaki etiketler çelişiyorsa grubun tamamı atıldı.
3. Python ve JavaScript özellik kodlarının aynı sonucu verdiği 300 gerçek görüntüde doğrulandı (en büyük fark
   5,7·10⁻¹⁴).
4. Veri seti, görüntüler ve çıkarılan noktalar Git'e eklenmedi (`ml/out/`, depo dışı `veri/`).

## 14. Özellik çıkarımı

Özellikler, canlı sistemle aynı MediaPipe yüz noktalarından hesaplanır (Python: `ml/face_features.py`,
JS: `src/core/faceShapeFeatures.js`; iki uygulama testle birebir eşlenir):
- **A (5):** L (uzunluk/elmacık), F (alın), J (çene), C (çene ucu), A (çene köşesi açısı) — geometrik algoritmanın
  kullandığı ölçümler.
- **B (+6):** şakak, dış göz köşeleri, çene ortası genişlikleri; çene, alın ve alt yüz yükseklikleri.
- **C (+10):** yüz kenar çizgisinin (36 nokta) göz hattı yatay olacak şekilde döndürülüp 10 yükseklik seviyesinde
  ölçülen genişliği (`w05`…`w95`).
Tüm uzunluklar elmacık genişliğine bölünür (ölçekten bağımsız); en etkili özellikler permütasyon önemine göre
L, A, C, w05 ve w35'tir.

**21 özelliğin tam listesi** (uzunluklar elmacık genişliğine, 234↔454, bölünmüştür):

| # | Özellik | Tanım | Set |
|---|---|---|---|
| 1 | L | Yüz uzunluğu (10↔152) / elmacık genişliği | A |
| 2 | F | Alın genişliği (54↔284) / elmacık | A |
| 3 | J | Çene köşeleri genişliği (172↔397) / elmacık | A |
| 4 | C | Çene ucu genişliği (149↔378) / elmacık | A |
| 5 | A | Çene köşesi açısı 234–172–152 (iki yanın ortalaması, derece) | A |
| 6 | temple | Şakak genişliği (21↔251) / elmacık | B |
| 7 | eye_outer | Dış göz köşeleri arası (33↔263) / elmacık | B |
| 8 | mid_jaw | Çene köşesi ile ucu arası genişlik (136↔365) / elmacık | B |
| 9 | chin_height | Çene köşeleri hattının ortasından çene ucuna (152) / yüz uzunluğu | B |
| 10 | forehead_height | Alın üstünden (10) kaş hattı ortasına / yüz uzunluğu | B |
| 11 | lower_face | Burun altından (2) çene ucuna (152) / yüz uzunluğu | B |
| 12–21 | w05 … w95 | Yüz kenar çizgisinin alın üstü %0 → çene ucu %100 arasında %5, %15, …, %95 yüksekliklerdeki genişliği | C |

Profil özellikleri için yüz ovalinin 36 noktası göz hattı yatay olacak şekilde döndürülür; her seviyede sol ve sağ
kenarın kesişimi doğrusal enterpolasyonla bulunur. Böylece baş eğikliği (roll) profili etkilemez (testle
doğrulanmıştır). Tüm özellikler ölçekten bağımsızdır; bu nedenle kameraya uzaklık sonucu doğrudan değiştirmez.

## 15. Random Forest ve SVM modelleri

### 15.1 Random Forest [Teorik]

Random Forest [17], çok sayıda karar ağacının oylamasıyla sınıflandırma yapar. Her ağaç eğitim verisinin
önyükleme (bootstrap) örneğiyle ve her düğümde rastgele seçilen özellik alt kümesiyle büyütülür; bu iki rastgelelik
ağaçlar arasındaki ilişkiyi azaltır ve tek bir ağaca göre varyansı düşürür. Tahmin, ağaçların çoğunluk oyudur.
Ölçeklemeye ihtiyaç duymaz ve özellik önemi (safsızlık azalması) verir. Bu çalışmada 300 ağaç kullanılmış;
`max_depth` {∞, 10}, `min_samples_leaf` {1, 5, 15} ve `max_features` {√n, 0,5} üzerinde arama yapılmıştır.

### 15.2 Destek vektör makinesi ve RBF çekirdeği [Teorik]

SVM [18], iki sınıfı ayıran ve en yakın örneklere (destek vektörleri) uzaklığı, yani **marjı** en büyük olan
hiperdüzlemi bulur. Yumuşak marjlı biçimde C parametresi, marj genişliği ile eğitim hatası arasındaki dengeyi
ayarlar (büyük C → eğitim örneklerine daha sıkı uyum). Doğrusal olarak ayrılamayan veriler için örnekler bir
**çekirdek** fonksiyonuyla dolaylı olarak daha yüksek boyutlu bir uzaya taşınır. RBF (Gauss) çekirdeği:

```
K(x, x′) = exp(−γ · ‖x − x′‖²)
```

γ, bir destek vektörünün etki alanının genişliğini belirler (büyük γ → daha yerel, daha karmaşık sınır).
Karar fonksiyonu f(x) = Σᵢ αᵢ yᵢ K(xᵢ, x) + b biçimindedir; yalnızca destek vektörleri (αᵢ > 0) katkı yapar.

**Çok sınıflı sınıflandırma.** libsvm [19] (scikit-learn `SVC`) bire-bir (one-vs-one) yöntemini kullanır: 5 sınıf
için 10 ikili SVM eğitilir; her biri bir oy verir ve en çok oy alan sınıf seçilir (eşitlikte sıradaki ilk sınıf).
Bu nedenle arayüzde olasılık yerine "4/4" biçiminde oy sayısı gösterilir.

**Ölçekleme.** RBF uzaklığa dayandığı için özellikler `StandardScaler` ile (eğitim ortalaması 0, standart sapma 1)
ölçeklenir. Açı (A, ~130°) ile oranlar (~0,8) aynı ölçeğe gelmezse uzaklığa açı egemen olurdu. Ölçekleme
parametreleri yalnızca eğitim verisinden öğrenilir ve modelle birlikte dışa aktarılır.

**Arama ızgarası:** C ∈ {0,3; 1; 3; 10; 30}, γ ∈ {0,25; 0,5; 1; 2; 4} / özellik sayısı (25 kombinasyon).

### 15.3 Seçilen model

Model seçimi yalnızca geliştirme kümesindeki iç içe çapraz doğrulama makro F1'ine göre yapılmıştır:
**SVM (RBF) + 21 özellik**, C = 30, γ = 0,25/21 ≈ 0,0119, 2 508 destek vektörü. C ızgaranın üst sınırında
seçilmiştir; test sonucu görüldükten sonra ızgara genişletilmemiştir (bu, testi seçim sürecine sızdırmamak
içindir).

### 15.4 Neden SVM?

- Geliştirme kümesinde her üç özellik setinde de RF'den daha yüksek CV makro F1 verdi (0,691'e karşı 0,649).
- Nihai testte fark istatistiksel olarak anlamlıdır (McNemar p ≈ 0,007).
- Model küçüktür (≈ 1,1 MB JSON) ve tahmin, ek kütüphane olmadan saf Python ile uygulanabilir; sunucuda tek tahmin
  ≈ 5 ms sürer.
- Az sayıda (21), ölçeklenmiş, sürekli özellikte RBF SVM güçlü ve yerleşik bir yöntemdir.

## 16. Deneysel yöntem

İç içe, gruplu ve tabakalı çapraz doğrulama (dış 5 kat performans, iç 3 kat hiperparametre). Ölçekleme ve arama
`Pipeline` içindedir. Model seçimi yalnızca geliştirme kümesindeki CV makro F1'e göre yapıldı; nihai test bir kez
kullanıldı. Geometrik algoritma eğitilmeden, değiştirilmeden aynı test kümesinde çalıştırıldı; ürettiği "elmas"
tahminleri yanlış sayılır (testte hiç elmas tahmini yapmadı).

**Ek ayrıntılar**
- **Ayrım:** `StratifiedGroupKFold` ile sınıf dengesi korunarak, hizalanmış nokta RMS ≤ 0,0065 olan görüntüler
  aynı grupta tutularak yapılmıştır; geliştirme ile test arasında ortak grup sayısı 0'dır (kodda `assert`).
- **Ölçütler:** Doğruluk (accuracy) ve makro F1. Makro F1, her sınıfın F1 değerinin (kesinlik ve duyarlılığın
  harmonik ortalaması) basit ortalamasıdır; her sınıfa eşit ağırlık verir.
- **Güven aralıkları:** Test ölçütleri için %95 GA, grup düzeyinde 2 000 önyükleme (bootstrap) ile [21].
- **Anlamlılık:** Aynı test örneklerinde iki yöntemin hataları kesin McNemar testiyle karşılaştırılmıştır [20].
- **Özellik önemi:** Permütasyon önemi (bir özellik karıştırıldığında makro F1'deki düşüş), CV dış katlarında.
- **Tekrarlanabilirlik:** seed 13; iki ayrı çalıştırma aynı sonucu vermiştir. Ortam: MacBook Air M2 (8 çekirdek CPU,
  16 GB), Python 3.13, scikit-learn 1.9.1 [16]; toplam süre 441 s.
- **Geometrik algoritmanın değerlendirilmesi:** Eğitilmeden, değiştirilmeden çalıştırılmıştır. Ürettiği "elmas"
  tahminleri yanlış sayılır; tek fotoğrafla değerlendirildiği için tasarlandığı çok kareli koşuldan daha zor bir
  koşuldadır.

## 17. Model karşılaştırmaları

Nihai test (969 görüntü, tek fotoğraf), MacBook Air M2:

| Yöntem | CV makro F1 | Test doğruluk | Test makro F1 (%95 GA) | Kalite kapılı alt küme F1 (297) |
|---|---|---|---|---|
| Geometrik (mevcut) | 0,382 | 0,465 | 0,415 [0,386–0,440] | 0,386 |
| Random Forest · A (5) | 0,584 | 0,609 | 0,602 [0,569–0,632] | 0,559 |
| SVM · A (5) | 0,603 | 0,616 | 0,609 [0,581–0,638] | 0,569 |
| Random Forest · B (11) | 0,635 | 0,656 | 0,653 [0,623–0,681] | 0,624 |
| SVM · B (11) | 0,673 | 0,700 | 0,696 [0,666–0,724] | 0,642 |
| Random Forest · C (21) | 0,649 | 0,675 | 0,672 [0,643–0,701] | 0,613 |
| **SVM · C (21)** | **0,691** | **0,709** | **0,705 [0,675–0,732]** | **0,663** |

- Seçilen SVM'in sınıf bazlı F1 değerleri: kalp 0,624 · uzun 0,877 · oval 0,536 · yuvarlak 0,707 · kare 0,779.
  En sık karışma oval ↔ kalp arasındadır (karışıklık matrisleri: `ml/results/figures/02*`).
- McNemar: SVM ile geometrik arasında p ≈ 1e-33; SVM ile RF (21 özellik) arasında p ≈ 0,007.
- Süreler: SVM tek tahmin ≈ 0,26 ms (scikit-learn), RF ≈ 6,5 ms; tüm deney ≈ 7,4 dk.
- SVM'in C değeri arama ızgarasının üst sınırında (30) seçilmiştir; test sonucu görüldükten sonra ızgara
  genişletilmemiştir.

**Yorum:** Öğrenilen modeller, aynı veri setinin etiketleriyle geometrik prototiplerden belirgin biçimde daha
uyumludur. Bu sonuç %70,9'luk bir gerçek dünya doğruluğu **olarak yorumlanmamalıdır**: etiketler gürültülüdür,
kitle dardır, kişi bazlı sızıntı olasıdır ve değerlendirme tek fotoğrafla yapılmıştır.

![Model karşılaştırması](../ml/results/figures/01_model_karsilastirma.png)

*Şekil 3. Yöntemlerin CV ve test makro F1 değerleri (güven aralıklarıyla).*

![Karışıklık matrisi — geometrik](../ml/results/figures/02a_karisiklik_geometrik.png)
![Karışıklık matrisi — Random Forest](../ml/results/figures/02b_karisiklik_rf.png)
![Karışıklık matrisi — SVM](../ml/results/figures/02c_karisiklik_svm.png)

*Şekil 4. Nihai test karışıklık matrisleri (satır: veri seti etiketi, sütun: tahmin). Geometrik yöntemde elmas
ayrı bir sütundur. Köşegen doğru sınıflanan örneklerdir; köşegen dışı hücreler hangi sınıfların karıştığını
gösterir. SVM'de en büyük karışma kalp ↔ oval arasındadır; geometrik yöntem kalp yüzlerin büyük kısmını oval
olarak sınıflar.*

![Sınıf bazlı F1](../ml/results/figures/03_sinif_bazli_f1.png)

*Şekil 5. Sınıf bazlı F1.*

![Özellik önemi](../ml/results/figures/04_ozellik_onemi.png)

*Şekil 6. SVM permütasyon önemi: L, A ve C en etkili özelliklerdir.*

![Kalite kapıları alt kümesi](../ml/results/figures/06_kalite_kapilari.png)

*Şekil 7. Canlı sistemin kalite kapılarından geçebilecek test görüntüleri (297/969) üzerindeki sonuçlar.*

## 18. Performans sonuçları

### 18.1 Ortam ve yöntem

| Özellik | Değer |
|---|---|
| Cihaz | Geliştirmede kullanılan MacBook Air M2 (cihaz modeli ölçüm dosyalarına kaydedilmemiştir) |
| Tarayıcı | Chrome 156 |
| MediaPipe çıkarımı | GPU (WebGL) |
| Kamera | 1280×720, 30 FPS |
| Protokol | 7 senaryo × (3 sn ısınma + 10 sn kayıt), **3 tam tekrar** (31.10.2026) |
| Ham veri | `docs/olcumler/olcum-2026-10-31-15-33.json`, `-15-38.json`, `-15-39.json` |
| Tablo üretimi | `node scripts/summarize-measurements.mjs` |

Dördüncü dosya (`-15-36.json`) yalnızca S1–S3'ü içeren ara bir dışa aktarımdır. İçindeki değerler `-15-38`
dosyasıyla aynıdır; ayrı bir tekrar olarak sayılmamıştır.

Ölçüm altyapısı (`src/core/benchmark.js`) her karenin şu verilerini kaydeder:
- kare aralığı ve işlem süresi;
- aşama süreleri;
- ham ve filtreli göz orta noktası.

Bu verilerden ortalama, p95, titreme (ardışık karelerde göz orta noktası yer değiştirmesinin RMS'i) ve gecikme
(filtreli dizinin ham diziye en iyi oturduğu zaman kayması) hesaplanır.

**Ölçüm sınırlamaları:**
- Tüm sonuçlar tek cihaz, tek kamera ve tek kullanıcıyla alınmıştır; başka donanımlara genellenemez.
- 30 FPS, kameranın kare hızıdır. Ölçülen FPS'in bu değere eşit olması sistemin daha hızlı çalışamayacağı
  anlamına gelmez; kare hızının işlem tarafından düşürülmediğini gösterir.
- Chrome, `performance.now()` çözünürlüğünü bu ortamda 0,1 ms'ye sınırlar. Yerleştirme ve çizim gibi
  0,1 ms'nin altındaki aşamaların ortalamaları yaklaşıktır. p95 değerlerinin tam 0,100 çıkması bu
  çözünürlükten kaynaklanır.
- Senaryolar ardışık çalıştırıldığından ortam koşulları (ışık, kullanıcının duruşu) tekrarlar arasında
  değişebilir.

### 18.2 Kare hızı ve kare işleme süresi

Değerler üç tekrarın ortalamasıdır; köşeli parantez içinde en küçük–en büyük değer verilmiştir.

| Senaryo | FPS | Kare süresi ort (ms) | Kare süresi p95 (ms) | Kare aralığı p95 (ms) | Yüz bulunan kare (%) |
|---|---|---|---|---|---|
| S1 2D, Algoritma kapalı, filtre açık (referans) | 30,00 [30,00–30,00] | 17,21 [16,33–17,90] | 21,84 [21,10–23,00] | 39,6 [34,4–50,0] | 100 |
| S2 2D, Algoritma açık (varsayılan) | 29,98 [29,95–30,00] | 16,56 [15,47–18,12] | 21,38 [20,33–22,31] | 38,2 [34,7–43,8] | 100 |
| S3 2D, Algoritma açık (tüm katmanlar) | 30,00 [30,00–30,00] | 17,29 [16,96–17,53] | 22,20 [21,40–23,71] | 44,0 [34,9–49,6] | 100 |
| S4 3D, Algoritma kapalı | 30,00 [30,00–30,00] | 17,05 [15,56–18,35] | 21,77 [21,40–22,40] | 37,8 [34,3–44,8] | 100 |
| S5 2D, filtre kapalı, sabit baş | 29,95 [29,95–29,95] | 16,77 [16,02–17,68] | 20,73 [20,20–21,20] | 44,9 [34,4–50,1] | 100 |
| S6 2D, filtre açık, hareketli baş | 29,94 [29,85–30,00] | 17,01 [16,68–17,47] | 22,47 [22,01–22,80] | 41,5 [34,4–46,0] | 87,3 [75,3–100] |
| S7 2D, filtre kapalı, hareketli baş | 29,98 [29,95–30,00] | 17,18 [16,48–17,63] | 22,20 [20,50–24,10] | 42,9 [39,0–50,0] | 92,7 [78,0–100] |

### 18.3 Aşama süreleri (ortalama, ms)

| Senaryo | Tespit | Yerleştirme | Çizim | 3D çizim | Algoritma | Yüz şekli |
|---|---|---|---|---|---|---|
| S1 | 16,77 | 0,016 | 0,021 | – | – | 0,395 |
| S2 | 15,95 | 0,012 | 0,019 | – | 0,177 [0,166–0,184] | 0,388 |
| S3 | 16,29 | 0,017 | 0,018 | – | 0,604 [0,598–0,609] | 0,350 |
| S4 | 16,30 | 0,015 | 0,010 | 0,314 [0,303–0,322] | – | 0,406 |
| S5 | 16,38 | 0,011 | 0,022 | – | – | 0,349 |
| S6 | 16,66 | 0,017 | 0,022 | – | – | 0,300 |
| S7 | 16,84 | 0,009 | 0,018 | – | – | 0,300 |

p95 değerleri: Tespit 19,9–21,9 ms; Algoritma 0,3 ms (varsayılan) ve 0,7 ms (tüm katmanlar); 3D çizim
0,43 ms; Yüz şekli 2,2–2,9 ms. Tablonun tamamı ölçüm betiğinin çıktısındadır.

### 18.4 Bulgular ve yorum

1. **Gerçek zamanlılık.** Tüm senaryolarda ortalama FPS kamera sınırına (≈30) eşittir. Ortalama kare süresi
   (16,6–17,3 ms) ve p95 kare süresi (20,7–22,5 ms), 30 FPS'in kare bütçesi olan 33,3 ms'nin altındadır.
2. **Darboğaz.** Kare süresinin %94–98'i MediaPipe tespitidir (≈16–17 ms). Projede yazılan
   yerleştirme, filtre ve 2D çizim hesapları kare başına 0,1 ms'nin altındadır.
3. **Algoritma Modu maliyeti.** Doğrudan ölçülen ek çizim süresi varsayılan katmanlarda ≈0,18 ms, tüm
   katmanlarda ≈0,60 ms'dir. Toplam kare süresinde S1→S2 farkı −0,65 ms, S2→S3 farkı +0,73 ms çıkmıştır.
   Ancak tekrarlar arası değişim (ör. S1'de 16,33–17,90 ms) bu farklardan büyüktür. Bu nedenle toplam kare
   süresi farkları Algoritma Modu'na **atfedilemez.** Maliyet en doğru biçimde doğrudan ölçülen "Algoritma"
   aşama süresiyle ifade edilir.
4. **3D maliyeti.** Three.js çizimi ≈0,31 ms'dir (p95 ≈0,43 ms). 2D/3D arasında toplam kare süresi farkı
   tekrarlar arası değişimin içinde kalmıştır.
5. **Yüz şekli p95.** Ortalama ≈0,3–0,4 ms iken p95 ≈2,4 ms'dir. Fark, her 10 karede bir yapılan alın ten
   kontrolündeki piksel okumasından (`getImageData`) kaynaklanır.
6. **Kare aralığı p95.** Değerin 34–50 ms aralığında olması, kayıtların bir kısmında ara sıra bir kamera
   karesinin atlandığını (≈50 ms = iki kare aralığı) gösterir. Ortalama FPS'e etkisi %0,5'ten küçüktür.

### 18.5 Stabilizasyon: gerçek kamera sonuçları

Titreme, filtre açıkken aynı kayıtta hem ham hem filtreli dizi üzerinden ölçülür. Bu nedenle "azalma" değeri
aynı karelerin ham ve filtreli hâllerinin karşılaştırmasıdır.

**Sabit baş koşulunun denetimi.** Sabit baş senaryolarında (S1–S5), göz orta noktasının x yönündeki hareket
genliği 0,3·IPD'yi aşmışsa baş sabit tutulmamış kabul edilmiştir. Bu ölçüt S3 ve S4'ün 2 tekrarını, S5'in
2 tekrarını dışarıda bırakmıştır. O tekrarlarda genlik 33–129 px'tir. Bu tekrarların titreme değeri gerçek baş
hareketini içerdiğinden aşağıdaki tabloya alınmamıştır (ayrıntı: ölçüm betiği Tablo D).

| Senaryo | Geçerli tekrar | Titreme ham (px) | Titreme filtreli (px) | Filtreli / IPD (%) | Azalma (%) |
|---|---|---|---|---|---|
| S1 (filtre açık) | 3/3 | 0,41 [0,31–0,60] | 0,32 [0,22–0,51] | 0,34 | 22,1 [14,2–29,3] |
| S2 (filtre açık) | 3/3 | 0,25 [0,21–0,28] | 0,18 [0,15–0,21] | 0,19 | 27,9 [25,4–30,3] |
| S3 (filtre açık) | 1/3 | 0,15 | 0,11 | 0,12 | 25,7 |
| S4 (filtre açık, 3D) | 1/3 | 0,48 | 0,42 | 0,45 | 12,7 |
| S5 (filtre kapalı) | 1/3 | 0,32 | 0,32 | 0,34 | 0 (tanım gereği) |

IPD burada göz merkezleri arası 3D piksel mesafesidir (≈91–97 px).

**Yorum.**
- Baş sabitken One Euro filtresi göz orta noktasının kareden kareye titremesini bu cihazda, geçerli
  tekrarlarda %13–30 (S1–S2 ortalaması ≈%22–28) azaltmıştır.
- Ham titreme zaten küçüktür: ≈0,2–0,6 px, yani göz arası mesafenin ≈%0,2–0,6'sı.
- Gerçek azalma, sentetik benchmark'taki %86'dan belirgin biçimde düşüktür. Olası açıklamalar şunlardır;
  bunlar **sınanmamış varsayımlardır:**
  - MediaPipe VIDEO modunun kareler arası takip yaptığından ham çıktının zaten kısmen yumuşak olması;
  - "sabit" başta da bulunan nefes, duruş salınımı gibi düşük frekanslı gerçek hareketlerin filtrenin geçirmek
    üzere tasarlandığı bantta kalması;
  - sentetik testteki beyaz gürültünün gerçek gürültü dağılımını temsil etmemesi.
- Senaryolar arası farklar (ör. S1 ile S2 ham titremesi) koşul değişiminden çok kullanıcının duruşundaki
  farklılıklardan kaynaklanıyor olabilir. Bu nedenle senaryolar arası titreme karşılaştırması yapılmamıştır.

**Hareketli baş (S6, S7).** S6'da (filtre açık) gecikme tahmini 64, 30 ve 35 ms olarak ölçülmüştür. Ancak:
- iki tekrarda yüz bulunan kare oranı %90'ın altındadır (%87, %75);
- S7'nin bir tekrarında da oran %78'dir;
- hareket genliği tekrarlar arasında çok farklıdır (40–241 px);
- yüz kaybolduğunda filtre sıfırlandığından, kesintili kayıtlarda gecikme kestirimi daha kısa parçalara dayanır.

Bu nedenle **filtrenin hareketli baştaki davranışı (gecikme ve yumuşatma) bu ölçümlerle kesin olarak
kanıtlanmamıştır.** Gecikme değerleri yalnızca büyüklük mertebesi olarak (onlarca milisaniye)
değerlendirilmelidir. Hareketli başta "titreme azalması" (%1,7–7,9) gerçek hareketi de içerdiğinden titreme
ölçüsü olarak yorumlanmamalıdır.

### 18.6 Makine öğrenmesi süreleri [Gerçek ölçüm]

| Yöntem | Tek eğitim (s) | 1 000 örnek tahmini (ms) | Tek örnek (ms) |
|---|---|---|---|
| Geometrik | — | 10,4 | 0,010 |
| Random Forest · 21 özellik | 4,28 | 30,2 | 6,5 |
| SVM · 21 özellik | 0,22 | 110,1 | 0,26 |

![Süreler](../ml/results/figures/05_sureler.png)

*Şekil 8. Eğitim ve tahmin süreleri (scikit-learn, M2 CPU).*

**Canlı sistemdeki SVM gecikmesi [Gerçek ölçüm, kamerasız]:** Tarayıcıdan Vite proxy üzerinden yerel backend'e 40
ardışık tahmin isteği: medyan 7,2 ms, p95 9,1 ms, en fazla 13,1 ms. Sunucuda model yükleme ≈ 18 ms, tek tahmin
≈ 5 ms (saf Python). İstekler en az 2 sn arayla ve kare döngüsünü beklemeden gönderildiği için kare hızını
etkilemesi beklenmez; **SVM modu açıkken gerçek kamerayla FPS bu raporda ölçülmemiştir** (kontrol listesi:
`docs/asama14-kamera-kontrol.md`).

## 19. FastAPI ve PostgreSQL mimarisi

FastAPI uygulaması (`backend/app/main.py`) yönlendiricilere ayrılmıştır: katalog ve öneri kuralları, puan/yorum,
kimlik doğrulama, profil/favoriler, admin ve SVM. İstek gövdeleri Pydantic şemalarıyla doğrulanır; bilinmeyen
alanlar reddedilir, 8 KB üzeri gövdeler kabul edilmez. Veri tabanı hataları ayrıntı sızdırmadan 503 döner.
Frontend `/api` isteklerini Vite proxy ile aynı kökenden gönderir; CORS gerekmez.

**Neden FastAPI?** Python tabanlı olduğu için makine öğrenmesi kodu ile aynı dilde çalışır; istek ve yanıt
şemaları Pydantic ile tanımlanıp otomatik doğrulanır ve belgelenir (Swagger, `/docs`) [22].

**Neden PostgreSQL?** Kullanıcılar, oturumlar, favoriler ve yorumlar ilişkisel ve tutarlılık gerektiren verilerdir
(yabancı anahtarlar, benzersizlik, kısmi indeks, işlem bütünlüğü). PostgreSQL ayrıca gözlük çizim parametrelerini
JSONB, modları dizi olarak tutabilir [23]. Şema değişiklikleri Alembic göçleriyle sürümlenir; erişim SQLAlchemy ORM
ile parametreli sorgularla yapılır [24].

**Model dağıtımı.** Eğitilmiş scikit-learn modeli pickle yerine JSON'a aktarılır (`ml/export_model.py`):
StandardScaler parametreleri, 2 508 destek vektörü, ikili katsayılar ve kesişimler (≈ 1,1 MB). Backend libsvm'in
bire-bir oylamasını saf Python ile uygular (`backend/app/ml/svm.py`); scikit-learn gerekmez ve dosyayı yüklemek
kod çalıştırmaz. Model dosyası Git'e eklenmez; depodaki manifest sürüm, SHA-256, özellik sırası ve sınıfları
tanımlar. Uygulama açılışta modeli bir kez yükler ve bunların hepsini denetler; tutmazsa SVM devre dışı kalır,
uygulama çalışmaya devam eder.

**İşlem hattı.**

```
her kare: kalite kapıları (geometrik tahminciyle aynı) ──geçti──▶ 21 özellik (tarayıcı)
   → son 60 geçerli karenin özellik bazında medyanı (≥ 30 kare)
   → istek politikası: ölçüm "hazır" + ≥ 2 sn + değişim > %1 (hata sonrası 10 sn) + aynı anda tek istek
   → POST /api/ml/face-shape/predict {21 ad: değer, model_version}
   → sunucu: ad → eğitim sırası, aralık denetimi, standardizasyon, 10 ikili RBF SVM, oylama
   → yanıt {etiket, oylar, ikili karar değerleri, probability: null}
   → istemci: sıra numarası ve ölçüm dönemi güncel değilse yanıt atılır
```

**Arayüz.** Yüz analizi panelinde Geometrik / SVM (ML) / Karşılaştır modları vardır. SVM sonucu, oy sayılarıyla
("4/4") gösterilir; kalibre edilmemiş karar değerleri güven yüzdesi olarak sunulmaz. Öneri puanı oranlara dayandığı
için SVM modunda tahmin edilen sınıfın prototip oranları kullanılır; karşılaştırma modunda öneri kaynağını
kullanıcı seçer. Algoritma Modu'nda SVM adımı (pencere, istek kararı, gecikme, kamera FPS) ve Aşama 13'ün gerçek
sonuçlarını gösteren akademik panel (karışıklık matrisleri, özellik önemi, süreler, sınırlılıklar) bulunur.

**Gecikme [Gerçek ölçüm, kamerasız].** MacBook Air M2, yerel backend, tarayıcıdan Vite proxy üzerinden 40
ardışık tahmin: medyan 7,2 ms, p95 9,1 ms, en fazla 13,1 ms. Sunucuda model yükleme ≈ 18 ms, tek tahmin ≈ 5 ms
(saf Python). İstekler en az 2 sn arayla gönderildiğinden kare döngüsünü etkilemez. Gerçek kamera ile SVM
modundaki FPS ve canlı sınıflandırma davranışı bu raporda ölçülmemiştir (kullanıcı kontrol listesi: README).

## 20. Veri tabanı şeması

![ER diyagramı](diyagramlar/er.svg)

*Şekil 9. Veri tabanı ER diyagramı.*

| Tablo | Temel sütunlar | İlişki / kısıt |
|---|---|---|
| `glasses` | slug (benzersiz), name, description, image_path, modes[], anchors/lens/rim/traits (JSONB), bridge, sort_order, is_active | gözlükler silinmez, pasife alınır |
| `reviews` | glasses_id, user_id, rating (1–5), comment (≤ 1000), created_at, updated_at | → glasses (CASCADE), → users (SET NULL); kullanıcı başına gözlükte bir değerlendirme |
| `recommendation_rules` | key, weight, face_descriptor, formüller ve açıklama metinleri | `src/core/recommendations.js` ile birebir (testle denetlenir) |
| `users` | email (benzersiz), display_name, password_hash (scrypt), role (user/admin), is_active, last_login_at | — |
| `user_sessions` | user_id, token_hash (SHA-256, benzersiz), expires_at | → users (CASCADE) |
| `favorites` | (user_id, glasses_id) birincil anahtar | → users, → glasses (CASCADE) |

Yüz verisi, görüntü ya da SVM özellikleri için tablo **yoktur**.

## 21. Kullanıcı ve admin sistemi

- Roller: misafir (kamera, deneme, analiz, öneri, yorum okuma), `user` (puan/yorum, favoriler, profil), `admin`
  (istatistikler, katalog yönetimi, kullanıcıları pasife alma, yorum denetimi). Admin yalnızca sunucuda
  çalıştırılan bir komutla oluşturulur; kayıt formu her zaman `user` verir.
- Parola: scrypt (N = 2¹⁷, r = 8, p = 1), kullanıcı başına tuz, sabit zamanlı karşılaştırma.
- Oturum: 256 bit rastgele anahtar, `HttpOnly` + `SameSite=Strict` çerez; veri tabanında yalnızca SHA-256 özeti.
- CSRF: yazma isteklerinde Origin denetimi. Giriş, yorum ve SVM uçlarında IP başına hız sınırı (yalnızca bellekte).
- Rol arayüzde yalnızca görünümü değiştirir; her admin isteği sunucuda yeniden denetlenir.

**Arayüz:** Misafirler kamera, deneme, analiz ve önerileri girişsiz kullanır. Kullanıcılar başlıktaki
**Giriş yap** ile kayıt olur/giriş yapar; değerlendirme yazar, kendi yorumunu düzenler/siler, favori ekler ve
profil sayfasında (`#/profil`) bunları görür. Admin paneli (`#/admin`) genel bakış, katalog (ekle / düzenle /
pasife al), kullanıcılar (arama, pasife alma) ve yorum denetimi sekmelerinden oluşur (Bölüm 24). İlk admin hesabı
yalnızca sunucuda çalıştırılan komutla oluşturulur:

```bash
cd backend && .venv/bin/python -m app.create_admin --email <e-posta> --name "<ad>"   # parola gizli sorulur
```

## 22. Test sonuçları

### 22.1 Otomatik testler [Sentetik]

`npm test` ile ilk sürümde 23 dosyada **312 test** çalışıyordu (31.10.2026). Son durumda (Aralık 2026)
28 dosyada **511 frontend testi** ve backend'de (`pytest`, PostgreSQL test veri tabanı) 12 dosyada **200 test** vardır (toplam 711);
hepsi başarılıdır. Aşama 14 öncesindeki 483 testin (348 + 135) tamamı geçer. Katalog 6'dan 12'ye, sonra 30 gözlüğe çıkarılınca
yalnızca gözlük sayısını ve sıralamasını sabit olarak bekleyen beklentiler yeni sayıya göre güncellenmiştir (Bölüm 22.5).

| Alan | Dosyalar (test sayısı) |
|---|---|
| Kamera ve durum makinesi | camera (5), cameraController (8), facePresence (6) |
| Landmark ve hizalama | landmarkUtils (4), landmarkOverlay (6), faceContours (2), faceMesh (4), landmarkAlignment (13) |
| 2D geometri | eyeGeometry (15), glassesRenderer (3) |
| 3D poz ve model | headPose (17), glassesModel3D (10), occluders (4) |
| Stabilizasyon | oneEuroFilter (24), stabilizer (10) |
| Yüz şekli, ten kontrolü ve öneri | faceShape (51), faceShapePanel (5), recommendations (167; ten kontrolü testleri dahil, her çerçeve için 2D/3D tutarlılık ve 3D model testleri) |
| Algoritma Modu | algorithmMode (34) |
| Ölçüm altyapısı | benchmark (18), perfMonitor (7) |
| Arayüz ve ekran görüntüsü | ui (21; katalog filtreleri dahil), snapshot (7) |

Öne çıkan doğrulamalar:
- **Landmark hizalama:** MediaPipe kanonik yüz ağı 6 farklı baş pozuna döndürülüp ölçeklendiğinde, 478 noktanın
  her biri tam landmark pikseline çizilir. Göz köşesi noktaları gözlüğün kullandığı göz merkezleriyle aynıdır.
  Aynalanmamış etiket katmanı aynı noktayı `W − x` konumuna yazar. İki kasıtlı hata (aynalı çizim, yanlış bölge
  rengi) eklendiğinde bu testlerin başarısız olduğu ayrıca doğrulanmıştır.
- **Kafa pozu:** Bilinen Euler açılarından üretilen matrislerden yaw/pitch/roll ve işaret yönleri geri bulunur.
  3D konumun göz merkezlerinin orta noktası, ölçeğin d₃D / 6,3 cm olduğu ve yüz yaklaşınca ölçeğin oransal
  büyüdüğü doğrulanır.
- **Gizlilik:** Ağ erişimi yalnızca `src/api/client.js` üzerinden yapılır; diğer kaynak dosyalarda ağ çağrısı yoktur.

Sonradan eklenen test grupları:

| Alan | Dosyalar (test sayısı) |
|---|---|
| Backend entegrasyonu ve hesap arayüzü (frontend) | backendIntegration (14), accountUi (22) |
| SVM özellikleri, istek politikası, istemci | mlFeatures (13), mlPredictor (8), mlPanels (13) |
| Backend: katalog, yorum, kurallar, sağlık, şema | glasses_api (5), reviews_api (39), recommendation_rules_api (2), health (4), database (12), frontend_parity (3) |
| Backend: hesaplar ve admin | auth (23), profile_favorites (5), admin_api (49) |
| Backend: SVM servisi | ml_svm (22), ml_api (23) |
| Backend: güvenlik (SQL enjeksiyonu, XSS, çerez) | security (13) |

SVM testlerinde doğrulananlar:
- 21 özelliğin JS hesabı, Python eğitim koduyla aynıdır (kanonik yüz ağı, iki çözünürlük ve roll, 1e-9);
  ayrıca 300 gerçek veri seti görüntüsünde en büyük fark 5,7e-14'tür (`ml/parity_check.py`).
- Özellik sırası JS, model manifest'i ve akademik panel verisinde aynıdır.
- API'nin tahminleri, eğitimdeki scikit-learn modelinin 60 referans girdideki etiket ve ikili karar değerleriyle
  aynıdır; dışa aktarım sırasında 4 846 görüntünün tamamında etiket farkı 0, en büyük karar farkı 3,5e-11'dir.
- Geçersiz girdiler: eksik/fazla özellik, aralık dışı değer, sayı olmayan değer, NaN/Infinity, bilinmeyen alan,
  liste hâlinde (sırası belirsiz) gönderim → 422; hatalar gönderilen değeri geri yansıtmaz.
- Eksik model, bozuk dosya (SHA-256 uyuşmazlığı), manifest ile özellik sırası uyuşmazlığı → model devre dışı,
  `/predict` 503, uygulamanın geri kalanı çalışır. Sürüm uyuşmazlığı → 409.
- İstemci: bağlantı hatası, 503, 409; sırası bozulan ve önceki döneme ait yanıtların atılması; iptal; gerçek
  gecikme ölçümü. Hız sınırı (429) ve başka kökenden yazma isteği (403).
- Özellikler veri tabanına yazılmaz ve günlüğe düşmez.

### 22.2 Sentetik filtre benchmark'ı [Sentetik] (`npm run bench:filter`)

Girdiler yapaydır: σ = 1 px beyaz gürültü, 120 px (1 IPD) ani sıçrama ve 360 px/s sabit hızlı hareket.
Bu girdiler gerçek kamera gürültüsünü temsil etmeyebilir.

| Durum | 15 FPS | 30 FPS | 60 FPS |
|---|---|---|---|
| Sabit yüz, kareden kareye titreme azalması | %76,0 | %86,4 | %92,2 |
| Ani sıçramada %90'a ulaşma süresi | 133 ms | 67 ms | 33 ms |
| Aynı, β = 0 (düz alçak geçiren) | 467 ms | 433 ms | 383 ms |
| 360 px/s harekette gecikme | 18,4 ms | 16,1 ms | 13,4 ms |

Sentetik sonuç, hız terimi (β) sayesinde düz alçak geçiren filtreye göre gecikmenin büyük ölçüde azaldığını
gösterir. Gerçek kamera sonuçları (Bölüm 18.4–18.5) ayrıca ve farklı biçimde değerlendirilmelidir.

### 22.3 Gerçek kamera ile işlevsel kontroller [Gerçek gözlem, nitel]

Her geliştirme aşamasının sonunda kullanıcı gerçek kamerayla kontrol listeleri uygulamıştır. Doğrulanan
işlevler:
- kamera başlatma/durdurma ve izin hataları;
- 478 noktanın ve renkli bölgelerin yüzle hizası;
- baş hareketlerinin izlenmesi;
- 2D ve 3D yerleştirme;
- occlusion;
- ham/filtreli karşılaştırma;
- yüz şekli kabul koşulları ve ağız histerezisi;
- ekran görüntüsü.

Bu kontroller nitel gözlemdir; sayısal bir doğruluk ölçüsü değildir.

### 22.4 Tarayıcıda uçtan uca kontroller [Gerçek sistem, kamerasız]

Aralık 2026'da MacBook Air M2 üzerinde, çalışan frontend + backend + PostgreSQL ile yapılmıştır:
- Yöntem seçimi (Geometrik / SVM / Karşılaştır), model bilgisinin yüklenmesi, gizlilik notu ve SVM sınırlılık metni.
- Backend kapalıyken: SVM "Sunucuya ulaşılamıyor… Geometrik analiz çalışmaya devam ediyor" ve **Tekrar dene**;
  katalog yerel kopyadan yüklenir, hesap işlemleri devre dışıdır.
- 40 ardışık gerçek SVM isteğiyle gecikme ölçümü (Bölüm 18.6).
- Test veri tabanında örnek kullanıcı ve admin ile: kayıt, giriş/çıkış, değerlendirme yazma, favori ekleme, profil,
  admin genel bakış / katalog / kullanıcılar / yorumlar ekranları; masaüstü (1440 px) ve mobil (390 px) görünüm.
  Bu kontrolde bulunan iki arayüz sorunu düzeltilmiştir (dar ekranda admin tablolarının sıkışması, SVM adımındaki
  yazı boyutu). Ana veri tabanındaki gerçek verilere dokunulmamıştır.
- Frontend üretim derlemesi (`npm run build`) başarılıdır.

**Yapılamayanlar:** Bu ortamda kamera erişimi olmadığından gerçek kamerayla SVM modundaki FPS, canlı yüz şekli
sonuçları ve kamera üzerindeki görseller bu kontrollere dahil değildir; kullanıcı kontrol listesi:
`docs/asama14-kamera-kontrol.md`.

### 22.5 Katalog genişletmesi (6 → 12 → 30 gözlük)

Teslim aşamasında katalog 6'dan 12 modele çıkarılmıştır. Yeni modeller `src/core/frameStyles.js` içinde
tanımlanıp `npm run glasses` ile PNG'ye çevrilmiş, `node backend/scripts/export_frontend_data.mjs` ile seed
dosyasına aktarılmış ve `python -m app.seed` ile veri tabanına eklenmiştir. Seed slug üzerinden ekle/güncelle yaptığı için
mevcut kayıtlar ve yorumlar etkilenmez; işlem öncesinde ana veri tabanının yedeği alınmıştır. Mevcut altı PNG
yeniden üretimde bayt bayt aynı kalmıştır.

Güncellenen test beklentileri yalnızca katalog büyüklüğüne bağlı olanlardır: kart sayısı (6 → 12), seed ve
istatistik sayıları, katalog sırası ve admin panelinden eklenen gözlüğün sıra numarası (7 → 13). İki öneri testi
sabit model adı yerine aynı özelliği denetleyecek biçimde genelleştirilmiştir: "kare yüzde ilk üçte yumuşak
hatlı (köşelilik ≤ 0,1) bir çerçeve bulunur" ve "uzun yüzde en sığ camlı çerçeve en sondadır, ilk üçün hepsi
derin camlıdır (yükseklik/genişlik ≥ 0,85)". Yeni modellerin kameradaki 2D/3D oturuşu gerçek kamerayla ayrıca
kontrol edilmelidir.

İkinci genişletmede 18 model daha eklenmiş ve katalog 30 modele ulaşmıştır:

| Model | Tarz | Geometri / çerçeve | Renk |
|---|---|---|---|
| Pilot Altın | Aviator | iri damla cam, çift köprü | altın metal |
| Wayfarer Havana | Wayfarer | trapez, küçük cam | havana asetat |
| Clubmaster | Browline | metal çerçeve + asetat kaş | siyah / altın |
| Altıgen | Altıgen | 6 kenarlı çokgen | altın metal |
| Sekizgen | Sekizgen | 8 kenarlı çokgen | gümüş metal |
| Çerçevesiz | Çerçevesiz | yalnızca cam kenarı, titanyum köprü/sap | gümüş |
| Yarım Çerçeve | Yarım çerçeve | üst yay + misina | lacivert asetat |
| Oversize Yuvarlak | Oversize | iri, geniş cam | pudra pembe asetat |
| Retro Yuvarlak | Retro yuvarlak | küçük tam yuvarlak, kalın çerçeve, geniş köprü | siyah asetat |
| Geometrik Asimetrik | Geometrik | 16° döndürülmüş altıgen | rose gold metal |
| Şeffaf Kristal | Şeffaf asetat | yumuşak kare, opaklık 0,6 | şeffaf |
| İnce Altın Kare | İnce altın metal | yuvarlatılmış kare, 0,8 mm çerçeve | altın metal |
| Kalın Retro | Kalın retro asetat | 4,8 mm çerçeve, üstü güçlü | bordo asetat |
| Kelebek | Kelebek | dışa açılan iri cam (kalkık köşe + damla) | lila asetat |
| Modern Kedi Gözü | Modern kedi gözü | keskin kalkık köşe, ince cam | mint asetat |
| Çift Köprü Kare | Çift köprülü | yumuşak kare, iki köprü | gümüş metal |
| Sportif | Sportif | geniş, yana incelen, yarım çerçeve | grafit asetat |
| Minimalist Titanyum | Minimalist titanyum | 0,7 mm füme metal, küçük cam | füme metal |

Doğrulama:

- Mevcut 12 PNG, üretim betiği değiştirildikten sonra yeniden üretildiğinde bayt bayt aynı kalmıştır.
- Her model için bir test, 3D camın sınırlarının 2D çiziminde kullanılan aynı cam hattından geldiğini denetler.
- 3D ön genişlik 12–15,5 cm aralığındadır. Bu sınırı geçemeyen iki küçük model, test gevşetilmek yerine büyütülmüştür.
- Yeni geometri alanları backend şemasında doğrulanır ve admin formunda düzenlemede korunur (testli).
- Ana veri tabanı işlemden önce yedeklenmiştir. Kullanıcı, yorum, favori ve oturum sayıları değişmemiştir.

Bu ikinci genişletmede iki öneri testi daha genelleştirilmiştir:

- "Elmas yüzde ilk öneri kalkık köşeli (catLift ≥ 0,25) ve üstü ağır (topWeight ≥ 0,75) bir cat-eye olur."
  Yeni Modern Kedi Gözü bu ölçütle ilk sıraya geçmiştir.
- Katalog boyutuna bağlı sayılar 30'a güncellenmiştir.

**Kırpılma düzeltmesi (teslim öncesi):** Görsel denetimde dört modelin (Kare, Büyük Kare, Panto, Yuvarlak Kemik) üst
kenarının 1200×460 tuvalin sınırında kırpıldığı görülmüştü. Cam ve çerçeve geometrisi değiştirilmeden bütün görsellerin
tuvali üstten 30 px genişletilmiş (1200×490), göz noktaları da aynı miktarda kaydırılmıştır (y = 200 → 230). Böylece
gözlüğün yüzdeki yeri ve ölçeği değişmemiştir. Üretim betiği, çerçeve görselin herhangi bir kenarına değerse artık hata
verir; 30 modelin PNG boyutu, göz noktaları ve üst/alt kenar saydamlığı testle denetlenir.

Genişleyen tuval, gümüş Aviator'da üst köprünün camların üstünde, çerçeveden kopuk çizildiğini de ortaya çıkarmıştır.
Köprü yüksekliği Aviator Altın'daki değere (`topBridge = 0,17`) getirilmiştir; 2D ve 3D aynı tanımı kullandığından ikisi
birlikte düzelmiştir. Cam ve çerçeve ölçüleri aynıdır.

Gerçek kamerayla denetlenmesi gerekenler: yeni modellerin göz hizasına oturması, çerçevesiz ve yarım çerçeveli
modellerde cam kenarının ve şeffaf asetatın kamera görüntüsü üzerinde seçilebilirliği, clubmaster kaşının ve
geniş modellerin (Sportif, Kelebek) yüz genişliğine uyumu, 3D'de sapların başı çevirince gizlenmesi.

## 23. Güvenlik ve gizlilik

Görüntü işleme tamamen tarayıcıda yapılır. Ekran görüntüsü ve ölçüm sonuçları yalnızca kullanıcının
bilgisayarına indirilir. Backend eklendikten sonra tüm ağ erişimi tek bir modülden (`src/api/client.js`)
yapılır; uygulama kodunun geri kalanında doğrudan ağ çağrısı (`fetch(`, `XMLHttpRequest`, `sendBeacon`,
`WebSocket`) bulunmadığı bir testle denetlenir. Sunucuya giden veriler: katalog/yorum/hesap istekleri ve SVM
modunda yalnızca 21 geometrik oran. Bu oranlar veri tabanına ve günlüğe yazılmaz (testle denetlenir); şema
bilinmeyen alanları (ör. `landmarks`) reddeder.

### 23.1 Güvenlik önlemleri ve davranışsal doğrulama

| Risk | Önlem | Doğrulama (otomatik test) |
|---|---|---|
| Parola ele geçirme | scrypt (N = 2¹⁷), kullanıcı başına tuz, sabit zamanlı karşılaştırma [25] | test_auth |
| Oturum çalınması | 256 bit rastgele anahtar, `HttpOnly`, `SameSite=Strict`, `Path=/api`; DB'de yalnızca SHA-256 | test_security (çerez bayrakları) |
| Yetki aşımı | Her admin isteğinde sunucu tarafı rol denetimi; misafir 401, kullanıcı 403 | test_admin_api |
| Başkasının yorumu | Sahiplik denetimi; başka kullanıcı 403, misafir 401, admin yalnızca silebilir | test_reviews_api |
| SQL enjeksiyonu | ORM ile parametreli sorgular, LIKE kaçışlama | test_security: giriş, admin araması, URL yolu |
| XSS | Yorumlar düz metin; arayüz React ile yazdırır (`innerHTML` yok) | test_security + accountUi (kaçışlanmış çıktı) |
| CSRF | `SameSite=Strict` + yazma isteklerinde Origin denetimi | test_ml_api, test_auth |
| Kaba kuvvet / kötüye kullanım | IP başına hız sınırı (giriş, yorum, SVM) | test_auth, test_reviews_api, test_ml_api |
| Hata sızıntısı | DB hataları ayrıntısız 503; doğrulama hataları girdiyi geri yansıtmaz | test_ml_api |
| Gizli bilgiler | Parola ve bağlantı bilgisi yalnızca `backend/.env` (Git dışı); depoda yalnızca örnek | Git geçmişi taraması |
| Model bütünlüğü | JSON biçimi (pickle yok), manifest + SHA-256, sürüm/özellik sırası denetimi | test_ml_svm |

### 23.2 Gizlilik

- Kamera görüntüsü ve 478 yüz noktası tarayıcıdan çıkmaz. SVM modunda sunucuya yalnızca 21 sayı gider; istek
  gövdesinin yalnızca bu alanları içerdiği istemci testinde, sunucunun başka alanları (ör. `landmarks`) reddettiği
  backend testinde doğrulanır.
- Özellikler veri tabanına yazılmaz ve günlüğe düşmez (testte veri tabanı sayıları ve günlük kayıtları denetlenir).
- Kullanıcıya arayüzde "🔒 … yalnızca 21 geometrik oranın çok kareli medyanı sunucuda işlenir; kaydedilmez ve
  günlüğe yazılmaz" notu gösterilir.
- İstek her karede değil, ölçüm hazır ve değiştiğinde (en az 2 sn arayla) gönderilir; gecikmiş ya da sırası
  değişmiş yanıtlar sıra numarası ve ölçüm dönemiyle ayıklanır.
- Veri seti, yüz fotoğrafları, eğitim çıktıları, model dosyası ve veri tabanı yedekleri Git dışındadır.

## 24. Uygulama ekran görüntüleri

Aşağıdaki görüntüler uygulamanın gerçek arayüzünden, **test veri tabanındaki** örnek hesaplarla (ana veri tabanına
dokunulmadan) headless Chrome ile alınmıştır. Bu ortamda kamera olmadığından kamera alanı "Kamera izni verilmedi"
durumunu gösterir.

> **Eksik görseller:** Gerçek kamera görüntüsü üzerinde 2D/3D gözlük, Algoritma Modu katmanları ve canlı yüz şekli
> sonucu gösteren ekran görüntüleri bu raporu hazırlayan ortamda alınamamıştır. Bunlar kullanıcı tarafından
> uygulamanın **📷 Ekran görüntüsü** düğmesiyle alınıp `docs/ekran-goruntuleri/` klasörüne eklenmelidir. Yapay
> (temsili) kamera görüntüsü üretilmemiştir.

![Ana ekran (misafir): katalog, yüz analizi, değerlendirmeler](ekran-goruntuleri/01-ana-sayfa-misafir.jpg)

*Şekil 10. Ana ekran (misafir): katalog, yüz analizi, değerlendirmeler.*

![Giriş/kayıt penceresi](ekran-goruntuleri/02-giris-penceresi.jpg)

*Şekil 11. Giriş/kayıt penceresi.*

![Yüz analizi — Karşılaştır modu (kamera yokken)](ekran-goruntuleri/03c-yuz-analizi-karsilastir.jpg)

*Şekil 12. Yüz analizi — Karşılaştır modu (kamera yokken).*

![Algoritma Modu paneli: katmanlar, adımlar, SVM adımı](ekran-goruntuleri/03b-algoritma-paneli.jpg)

*Şekil 13. Algoritma Modu paneli: katmanlar, adımlar, SVM adımı.*

![Akademik karşılaştırma paneli (gerçek Aşama 13 sonuçları)](ekran-goruntuleri/03d-akademik-panel.jpg)

*Şekil 14. Akademik karşılaştırma paneli (gerçek Aşama 13 sonuçları).*

![Kullanıcı profili: favoriler ve değerlendirmeler](ekran-goruntuleri/05-profil.jpg)

*Şekil 15. Kullanıcı profili: favoriler ve değerlendirmeler.*

![Admin — genel bakış](ekran-goruntuleri/06-admin-1.jpg)

*Şekil 16. Admin — genel bakış.*

![Admin — katalog yönetimi](ekran-goruntuleri/06-admin-2.jpg)

*Şekil 17. Admin — katalog yönetimi.*

![Admin — kullanıcılar](ekran-goruntuleri/06-admin-3.jpg)

*Şekil 18. Admin — kullanıcılar.*

![Admin — yorum denetimi](ekran-goruntuleri/06-admin-4.jpg)

*Şekil 19. Admin — yorum denetimi.*

![Mobil görünüm (390 px)](ekran-goruntuleri/07-mobil-ana.jpg)

*Şekil 20. Mobil görünüm (390 px).*

![Mobil admin tablosu (yatay kaydırma)](ekran-goruntuleri/09b-mobil-admin-kullanicilar.jpg)

*Şekil 21. Mobil admin tablosu (yatay kaydırma).*

## 25. Sınırlamalar ve gelecek çalışmalar

**Sınırlamalar**
- **Yüz şekli (geometrik):** Prototip eşikleri elle seçilmiştir; herkese açık veri setinde etiket uyumu düşüktür
  (makro F1 0,415). Yüz uzunluğu
  saç çizgisinden değil yüz ağının üst sınırından ölçülür. Kamera perspektifi, makyaj, sakal ve ışık ölçümleri
  etkileyebilir.
- **Öneriler:** Estetik ilkelere dayalı sezgisel kurallardır; kullanıcı çalışmasıyla değerlendirilmemiştir.
- **Ölçek:** Gözlük boyutu ortalama göz bebeği mesafesi (6,3 cm) varsayımına dayanır. Gerçek mesafe kişiye, yaşa ve
  cinsiyete göre değişir [7]; bu yüzden gözlüğün mutlak boyutu yaklaşıktır.
- **3D:** Zayıf perspektif varsayımı vardır; occlusion kaba bir kafa elipsoidiyle yapılır, saç ve kulak yoktur.
  Işıklandırma sahneye göre uyarlanmaz.
- **Performans ölçümü:** Tek cihaz, tek kamera, tek kullanıcı ve üç tekrarla alınmıştır. Zayıf donanımda,
  CPU çıkarımında, başka tarayıcılarda ve mobilde ölçülmemiştir.
- **Stabilizasyon:** Hareketli baş ölçümleri yüz kaybı ve değişken hareket genliği nedeniyle sonuç vermemiştir.
  Filtre parametreleri gerçek veriyle optimize edilmemiştir.
- **Tarayıcı:** Yalnızca Chrome'da test edilmiştir.
- **SVM:** Etiket gürültüsü, yalnızca kadın ünlülerden oluşan veri, olası kişi bazlı sızıntı ve tek fotoğrafla
  değerlendirme nedeniyle test makro F1'i (0,705) gerçek dünya doğruluğu değildir. Canlı kamera (çok kareli medyan)
  performansı ölçülmemiştir. Elmas sınıfı yoktur; olasılık kalibrasyonu yapılmamıştır. SVM modu backend gerektirir.
- **Backend:** Tek sunucu ve yerel geliştirme ortamında test edildi; hız sınırları bellektedir (çok süreçli
  dağıtımda paylaşılmaz). Üretimde HTTPS ve güvenli çerez ayarı gerekir.

**Gelecek çalışmalar**
1. Kişi kimliği bilinen, farklı cinsiyet/yaş gruplarını içeren, izinli ve birden çok uzmanca etiketlenmiş bir veri
   setiyle değerlendirme; web kamerasıyla kontrollü bir canlı değerlendirme protokolü; SVM olasılık kalibrasyonu.
2. Hareketli baş için kontrollü protokol: metronomla sabit tempo, sabit genlik ve daha uzun kayıt. Filtre
   parametrelerinin (minCutoff, β) gerçek veriyle ayarlanması.
3. Birden fazla cihazda (farklı GPU'lar, CPU çıkarımı, mobil) ve tarayıcıda ölçüm.
4. Kamera iç parametrelerinin kestirimiyle perspektif doğru 3D yerleştirme ve kişiye özel ölçek.
5. Saç ve kulak bölütlemesiyle daha gerçekçi occlusion; ortam ışığına uyarlanmış malzeme.
6. Öneri sisteminin kullanıcı çalışmasıyla değerlendirilmesi.

## 26. Sonuç

Çalışmada tarayıcıda ve tamamen istemci tarafında çalışan bir sanal gözlük deneme sistemi geliştirilmiştir.
MediaPipe'ın 478 noktalı yüz ağı üzerine şu bileşenler, test edilebilir modüller olarak eklenmiştir:
- 2D afin ve 3D poz tabanlı yerleştirme;
- derinlik maskeleriyle occlusion;
- One Euro filtresiyle stabilizasyon;
- güvenilirlik kontrollü, açıklanabilir bir yüz şekli tahmini;
- sezgisel bir öneri sistemi;
- işlem adımlarını gösteren Algoritma Modu;
- FastAPI + PostgreSQL ile katalog, değerlendirme, kullanıcı ve admin sistemi;
- herkese açık bir veri setiyle eğitilip ayrı bir servis olarak sunulan, görüntü göndermeden çalışan bir SVM
  yüz şekli sınıflandırıcısı.

Tek bir cihazda yapılan ölçümlerde sistem kameranın 30 FPS sınırında çalışmış; kare işleme süresi kare
bütçesinin yaklaşık yarısında kalmış ve bu sürenin büyük kısmını yüz noktası tespiti oluşturmuştur. Filtre,
sabit başta küçük olan ham titremeyi yaklaşık %13–30 azaltmıştır. Veri seti etiketleriyle karşılaştırmada 21
özellikli SVM, geometrik algoritmadan belirgin biçimde daha uyumlu bulunmuştur (makro F1 0,705'e karşı 0,415).
Hareketli baştaki filtre davranışı ve yüz şekli sınıflandırmasının gerçek dünyadaki ve canlı kameradaki doğruluğu
bu çalışmada doğrulanmamıştır; bu konular gelecek çalışma olarak belirtilmiştir.

## 27. Kaynakça

[1] Google AI Edge. *Face landmark detection guide (MediaPipe Face Landmarker).*
https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker (erişim: 31.10.2026)

[2] V. Bazarevsky, Y. Kartynnik, A. Vakunov, K. Raveendran, M. Grundmann. "BlazeFace: Sub-millisecond Neural
Face Detection on Mobile GPUs." *CVPR Workshop on Computer Vision for Augmented and Virtual Reality*, 2019.
arXiv:1907.05047.

[3] Y. Kartynnik, A. Ablavatski, I. Grishchenko, M. Grundmann. "Real-time Facial Surface Geometry from Monocular
Video on Mobile GPUs." *CVPR Workshop on Computer Vision for Augmented and Virtual Reality*, 2019.
arXiv:1907.06724.

[4] I. Grishchenko, A. Ablavatski, Y. Kartynnik, K. Raveendran, M. Grundmann. "Attention Mesh: High-fidelity Face
Mesh Prediction in Real-time." *CVPR Workshop on Computer Vision for Augmented and Virtual Reality*, 2020.
arXiv:2006.10962.

[5] Google. *MediaPipe Face Mesh (Legacy Solutions) — Face Transform Module.*
https://github.com/google-ai-edge/mediapipe/blob/master/docs/solutions/face_mesh.md (erişim: 31.10.2026)

[6] R. Szeliski. *Computer Vision: Algorithms and Applications*, 2nd ed. Texts in Computer Science. Springer,
Cham, 2022. doi:10.1007/978-3-030-34372-9.

[7] N. A. Dodgson. "Variation and extrema of human interpupillary distance." *Proc. SPIE 5291, Stereoscopic
Displays and Virtual Reality Systems XI*, pp. 36–46, 2004. doi:10.1117/12.529999.

[8] three.js. *Documentation* (Material, OrthographicCamera, WebGLRenderer), r186. https://threejs.org/docs/
(erişim: 31.10.2026)

[9] G. Casiez, N. Roussel, D. Vogel. "1€ Filter: A Simple Speed-based Low-pass Filter for Noisy Input in
Interactive Systems." *Proceedings of the SIGCHI Conference on Human Factors in Computing Systems (CHI '12)*,
pp. 2527–2530. ACM, 2012. doi:10.1145/2207676.2208639.

[10] K. Shoemake. "Animating rotation with quaternion curves." *ACM SIGGRAPH Computer Graphics* 19(3)
(SIGGRAPH '85), pp. 245–254, 1985. doi:10.1145/325165.325242.

[11] ITU-R. *Recommendation BT.601-7: Studio encoding parameters of digital television for standard 4:3 and wide
screen 16:9 aspect ratios.* International Telecommunication Union, 2011.

[12] C. Lugaresi, J. Tang, H. Nash, C. McClanahan, E. Uboweja, M. Hays, F. Zhang, C.-L. Chang, M. G. Yong, J. Lee,
W.-T. Chang, W. Hua, M. Georg, M. Grundmann. "MediaPipe: A Framework for Building Perception Pipelines."
arXiv:1906.08172, 2019.

[13] W3C. *Media Capture and Streams* (Candidate Recommendation Draft). https://www.w3.org/TR/mediacapture-streams/

[14] WICG. *HTMLVideoElement.requestVideoFrameCallback()* (Draft Community Group Report).
https://wicg.github.io/video-rvfc/

[15] N. Lama (niten19). *Face Shape Dataset.* Kaggle, CC0 olarak yayımlanmış.
https://www.kaggle.com/datasets/niten19/face-shape-dataset (erişim: 05.12.2026; birebir aynı arşivin Hugging Face
kopyası `bkprocovid19/face_shape` kullanılmıştır, SHA-256 `4b0c3f42…d025efe`).

[16] F. Pedregosa et al. "Scikit-learn: Machine Learning in Python." *Journal of Machine Learning Research* 12,
pp. 2825–2830, 2011.

[17] L. Breiman. "Random Forests." *Machine Learning* 45(1), pp. 5–32, 2001. doi:10.1023/A:1010933404324.

[18] C. Cortes, V. Vapnik. "Support-vector networks." *Machine Learning* 20(3), pp. 273–297, 1995.
doi:10.1007/BF00994018.

[19] C.-C. Chang, C.-J. Lin. "LIBSVM: A library for support vector machines." *ACM Transactions on Intelligent
Systems and Technology* 2(3), article 27, 2011. doi:10.1145/1961189.1961199.

[20] Q. McNemar. "Note on the sampling error of the difference between correlated proportions or percentages."
*Psychometrika* 12(2), pp. 153–157, 1947. doi:10.1007/BF02295996.

[21] B. Efron, R. J. Tibshirani. *An Introduction to the Bootstrap.* Chapman & Hall/CRC, 1993.

[22] FastAPI. *Documentation.* https://fastapi.tiangolo.com/ (erişim: 08.12.2026)

[23] The PostgreSQL Global Development Group. *PostgreSQL 16 Documentation.* https://www.postgresql.org/docs/16/
(erişim: 08.12.2026)

[24] SQLAlchemy. *SQLAlchemy 2.x Documentation* ve *Alembic Documentation.* https://docs.sqlalchemy.org/ ,
https://alembic.sqlalchemy.org/ (erişim: 08.12.2026)

[25] C. Percival, S. Josefsson. *The scrypt Password-Based Key Derivation Function.* RFC 7914, IETF, 2016.
doi:10.17487/RFC7914.

### Ek A — Tekrar üretilebilirlik

```bash
npm install
npm run model          # MediaPipe model dosyası (WASM dosyaları dev/build öncesi otomatik kopyalanır)
npm test               # 511 frontend testi
npm run bench:filter   # sentetik filtre benchmark'ı
node scripts/summarize-measurements.mjs   # gerçek ölçüm tabloları (docs/olcumler)

cd backend && .venv/bin/pytest            # 200 backend testi (PostgreSQL _test veri tabanı)

# Makine öğrenmesi (veri seti Git dışında; ayrıntılar ml/README.md)
D="../veri/niten19/FaceShape Dataset"
ml/.venv/bin/python -I ml/extract_features.py --data "$D" && ml/.venv/bin/python -I ml/audit.py
ml/.venv/bin/python -I ml/train.py           # seed 13; ≈ 7,4 dk (M2)
ml/.venv/bin/python -I ml/export_model.py    # backend/models/face_shape_svm.json + manifest + test referansları
```

Ölçüm protokolü: `docs/olcum-protokolu.md`.

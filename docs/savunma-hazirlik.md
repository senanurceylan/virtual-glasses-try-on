# Savunma Hazırlık Notları

Bu dosya, proje sunumunda sorulabilecek sorulara kısa ve anlaşılır cevaplar içerir. Sayılar
`ml/results/metrics.json` ve `docs/teknik-rapor.md` dosyalarından alınmıştır; uydurma bir değer yoktur.
Her cevabın ilk cümlesi tek başına söylenebilecek kısa cevaptır, sonrası ayrıntıdır.

---

### 1. Projenin amacı nedir?

Kullanıcının bilgisayar kamerasında gözlüğü **gerçek zamanlı** olarak denemesini sağlamak ve yüz şekline göre
çerçeve önermek. Görüntü işleme tarayıcıda çalışır; kamera görüntüsü hiçbir sunucuya gönderilmez. İkinci amaç eğitim
amaçlıdır: **Algoritma Modu**, yüz noktalarını, ölçümleri, afin matrisi ve filtreleri canlı görüntünün üzerinde
göstererek görüntü işleme adımlarını görünür yapar.

### 2. Projede görüntü işleme nerede kullanılıyor?

Her kamera karesinde şu adımlar çalışır:

1. Kare alınır (`getUserMedia`, `requestVideoFrameCallback`).
2. MediaPipe Face Landmarker yüzü bulur ve 478 noktayı çıkarır.
3. Noktalardan geometrik ölçümler yapılır: göz merkezleri, gözler arası mesafe, eğim açısı, yüz genişlikleri ve oranlar.
4. One Euro filtresi titremeyi azaltır.
5. Gözlük görseli afin dönüşümle (2D) ya da kafa pozu matrisiyle (3D) görüntünün üstüne yerleştirilir.
6. 3D modda derinlik tamponuyla örtme (occlusion) yapılır.
7. Yüz şekli analizi için oranlar birçok kare boyunca toplanır, medyanı alınır ve kalite kapılarından geçirilir.

### 3. MediaPipe nedir, neden kullandınız?

Google'ın açık kaynaklı, hazır eğitilmiş görüntü işleme modelleri kütüphanesi. Biz **Face Landmarker**
görevini kullanıyoruz. Bu model tarayıcıda (WebAssembly + GPU) çalışır, yaklaşık 30 FPS'e yetecek kadar
hızlıdır ve görüntüyü dışarı göndermez. Yüz noktası tespiti için bir modeli sıfırdan eğitmek büyük bir
etiketli veri seti ve aylar süren bir çalışma gerektirirdi. Bu nedenle bu adımda hazır model kullandık ve kendi
katkımızı onun **üzerine** kurduk: yerleştirme, filtreleme, ölçüm ve sınıflandırma.

### 4. 478 nokta ne demek?

MediaPipe yüzü 468 noktalı bir yüz ağı ve 10 iris noktası (her göz için 5) olmak üzere 478 noktayla temsil
eder. Her noktanın `x`, `y` (görüntüye göre 0–1 arası) ve `z` (göreli derinlik) değeri vardır. Noktaların
numaraları sabittir; örneğin 234 ve 454 elmacık kemiklerinin iki ucu, 10 alın üstü, 152 çene ucudur. Bu
sabitlik sayesinde "şu iki nokta arasındaki mesafe" gibi ölçümleri her karede aynı şekilde yapabiliyoruz.

### 5. 2D gözlük yerleştirme nasıl çalışıyor?

Önce göz köşelerinden iki göz merkezi bulunur. Göz bebeğini kullanmıyoruz, çünkü bakış yönü değiştikçe kayar.
Sonra üç değer hesaplanır:

- **Konum (t):** iki göz merkezinin ortası;
- **Ölçek (s):** gözler arası mesafe `d`. Gözlük genişliği bununla orantılı ayarlanır;
- **Açı (θ):** `θ = atan2(Δy, Δx)`, yani baş ne kadar yana yatık.

Gözlük görseli bu üç değerle dönüştürülüp canvas'a çizilir. Baş yana döndüğünde 2D göz mesafesi kısalır ama
gerçek (3D) mesafe değişmez. Bu yüzden yatay ölçek 2D mesafeden, dikey ölçek 3D mesafeden alınır; gözlük
yana dönüşte daralır ama basıklaşmaz.

### 6. 3D mod nasıl çalışıyor?

MediaPipe, noktaların yanında yüzün 3B yönünü veren 4×4 bir **dönüşüm matrisi** de verir. Bu matristen kafanın
yaw (sağa-sola), pitch (yukarı-aşağı) ve roll (yana yatma) açıları elde edilir. three.js ile çizilen 3D gözlük
modeli bu matrisle hizalanır. Ortografik (paralel) kamera kullanıyoruz, çünkü gerçek kameranın görüş açısı
bilinmiyor; yüz kameraya göre sığ olduğu için bu yaklaşım yeterli ve 3D gözlük 2D ile aynı piksele oturuyor.

**Örtme:** Görünmez bir yüz ağı ve kafa elipsoidi yalnızca derinlik tamponuna (depth buffer) yazılır. Gözlük
sapı kafanın arkasına geçtiğinde bu yüzeylerin arkasında kaldığı için çizilmez. Bu kaba bir yaklaşımdır: saç
ve kulak modeli yoktur.

### 7. Afin dönüşüm nedir?

Bir görüntüyü **öteleme, döndürme, ölçekleme** (ve eğme) ile dönüştüren, düz çizgileri düz ve paralel
çizgileri paralel bırakan dönüşümdür. Matris biçiminde:

```
[x']   [ s·cosθ  −s·sinθ  tx ] [x]
[y'] = [ s·sinθ   s·cosθ  ty ] [y]
[1 ]   [   0        0      1 ] [1]
```

Gözlük görselinin her pikseli bu matrisle yüzdeki doğru yere taşınır. Algoritma Modu'nda bu matris canlı
olarak panelde gösterilir.

### 8. One Euro filtresi nedir, neden gerekli?

MediaPipe'ın verdiği noktalar her karede birkaç piksel oynar; bu titreme gözlüğün "titremesine" yol açar.
Klasik bir alçak geçiren filtre titremeyi azaltır ama hareketi geciktirir. **One Euro filtresi** kesim
frekansını hıza göre ayarlar: baş durağansa güçlü yumuşatır (titreme azalır), hızlı hareket ediyorsa az
yumuşatır (gecikme azalır). Sentetik bir testte bir adım değişikliğinin %90'ına ulaşma süresi sabit filtrede
(β = 0) 433 ms, One Euro ile 67 ms çıktı (30 FPS). Algoritma Modu'nda gri halka ham ölçümü, yeşil halka
filtrelenmiş değeri gösterir.

### 9. Yüz şekli nasıl belirleniyor (geometrik yöntem)?

Noktalardan alın, elmacık, çene ve çene ucu genişlikleri, yüz uzunluğu ve çene köşesi açısı ölçülür. Hepsi
**elmacık genişliğine bölünür**; böylece kameraya uzak ya da yakın olmanın etkisi ortadan kalkar. Elde edilen 5
değer (L, F, J, C, A), altı yüz şekli prototipiyle karşılaştırılır ve en yakını seçilir. Kalite kapıları vardır:
baş dönükse, ağız açıksa ya da yüz küçükse o kare kullanılmaz. Sonuç tek kareden değil, birçok karenin
medyanından çıkar. Bu yöntem el ile yazılmış kurallara dayanır; test kümesinde makro F1 değeri **0.415**.

### 10. 21 özellik nedir?

SVM'e verilen sayılardır. Hepsi yüz noktalarından hesaplanan oranlardır; görüntünün kendisi değildir.

| Grup | Özellikler | Anlamı |
|---|---|---|
| 1–5 | L, F, J, C, A | Geometrik yöntemin oranları: yüz uzunluğu, alın, çene, çene ucu (elmacık genişliğine bölünmüş) ve çene köşesi açısı |
| 6–11 | temple, eye_outer, mid_jaw, chin_height, forehead_height, lower_face | Şakak, dış göz köşeleri ve çene ortası genişlikleri; çene, alın ve alt yüz yükseklikleri |
| 12–21 | w05 … w95 | Yüz kenar çizgisinin alından çeneye 10 seviyedeki genişliği (yüzün "profili") |

Üç özellik kümesi denendi: A (5), B (11) ve C (21). En iyi sonuç C ile alındı (SVM makro F1: 0.609 → 0.696 → 0.705).
Aynı formüller tarayıcıda (JavaScript) ve eğitimde (Python) ayrı ayrı yazıldı. 300 gerçek görüntüde iki sürüm
arasındaki en büyük fark 5.7 × 10⁻¹⁴ çıktı; yani ikisi aynı sonucu veriyor.

### 11. Random Forest nedir?

Çok sayıda **karar ağacının** oylamasıyla karar veren bir yöntem. Her ağaç verinin rastgele bir alt kümesiyle ve
her bölmede özelliklerin rastgele bir kısmıyla eğitilir; sonuçta çoğunluk oyu alınır. Biz 300 ağaç kullandık.
21 özellikle test makro F1 değeri **0.672** oldu. Tek bir tahmini yaklaşık 6.5 ms sürüyor.

### 12. SVM ve RBF çekirdeği nedir?

**SVM (Destek Vektör Makinesi)** iki sınıfı ayıran sınırı, sınıflara olan uzaklığı (marjı) **en büyük** olacak
şekilde çizer. Sınıra en yakın örneklere "destek vektörü" denir; model yalnızca onları hatırlar (bizde 2508
tane).

Veriler düz bir çizgiyle ayrılamıyorsa **çekirdek (kernel)** kullanılır. **RBF (Gauss) çekirdeği** iki örneğin
benzerliğini `exp(−γ·‖x − y‖²)` ile ölçer; bu sayede sınır eğri olabilir.

- `C` parametresi hatalara ne kadar ceza verileceğini belirler (seçilen değer: C = 30).
- `γ` her örneğin etki alanının genişliğini belirler (seçilen değer: γ = 0.25/21 ≈ 0.0119).

5 sınıf için **bire-bir (OvO)** yöntem kullanılır: her sınıf çifti için ayrı bir SVM, toplam 10 tane. Her biri
bir oy verir ve en çok oyu alan sınıf seçilir. Arayüzde gösterilen "x/4" oy çubukları bu oylardır.

### 13. Neden SVM seçtiniz?

1. **Daha iyi sonuç verdi.** Model seçimi test kümesine bakmadan, geliştirme kümesinde iç içe çapraz
   doğrulamayla yapıldı ve en iyi çıkan SVM oldu. Testte de makro F1 SVM için 0.705, RF için 0.672. McNemar
   testine göre bu fark anlamlı (p ≈ 0.007).
2. **Hızlı ve küçük.** scikit-learn'de tek tahmin yaklaşık 0.26 ms, RF'de yaklaşık 6.5 ms. Uygulamadaki saf
   Python sürümü yaklaşık 5 ms sürer.
3. **Bağımlılık gerektirmiyor.** Model bir JSON dosyası olarak dışa aktarıldı ve sunucuda saf Python ile
   çalışıyor. Sunucuda scikit-learn kurmaya gerek yok. Dosyanın bütünlüğü SHA-256 manifest ile doğrulanıyor.
4. **Özellik sayısı az, örnek sayısı orta düzeyde.** Bu durumda RBF-SVM bilinen, güçlü bir seçimdir.

### 14. Makro F1 nedir, neden doğruluk (accuracy) yerine onu kullandınız?

Bir sınıf için:

- **Kesinlik:** "Bu sınıf" dediklerimizin ne kadarı doğru.
- **Duyarlılık:** O sınıfın örneklerinin ne kadarını bulduk.
- **F1:** Bu ikisinin harmonik ortalaması.

**Makro F1**, beş sınıfın F1 değerlerinin basit ortalamasıdır; her sınıfa eşit ağırlık verir. Doğruluk tek
başına yanıltıcı olabilir: her şeye çoğunluk sınıfını diyen bir model bile belirli bir doğruluğa ulaşır.
Bizde bu "çoğunluk" modelinin doğruluğu 0.201, makro F1 değeri ise 0.067. Makro F1, modelin **her** sınıfta
iyi olup olmadığını gösterir.

SVM test sonuçları:

- makro F1 **0.705** (%95 güven aralığı 0.675–0.732);
- doğruluk **0.709** (%95 güven aralığı 0.679–0.737).

### 15. Karışıklık matrisi neyi gösteriyor?

Satırlar veri setindeki etiketi, sütunlar modelin tahminini gösterir; köşegen doğru tahminlerdir. SVM'de:

- **Uzun** yüzler en iyi tanınıyor (satırın %93'ü doğru, F1 0.877).
- **Oval** en zor sınıf (%50 doğru, F1 0.536). Ovallerin %31'i kalp olarak tahmin ediliyor. Oval, diğer
  şekillerin "ortasında" bir şekil olduğu için en çok karışan sınıf.
- Yuvarlak ile kare de birbirine karışıyor (%15 ve %11).

Bu karışıklıklar insan etiketleyicilerin de en çok tereddüt ettiği sınıf çiftleridir.

### 16. Veri sızıntısını (data leakage) nasıl önlediniz?

Sızıntı, test kümesindeki bilginin bir şekilde eğitime karışması ve sonucun olduğundan iyi görünmesidir.
Aldığımız önlemler:

1. **Yinelenen ve çakışan görüntüler çıkarıldı:** 132 yinelenen görüntü ve farklı etiketle iki kez bulunan
   20 görüntü.
2. **Kişi sızıntısı:** Aynı kişinin farklı fotoğrafları hem eğitimde hem testte olursa model kişiyi
   ezberleyebilir. Veri setinde kişi kimliği yok. Bu yüzden yüz noktaları birbirine çok benzeyen görüntüler
   (hizalanmış nokta RMS ≤ 0.0065) **aynı gruba** konuldu ve bir grubun tamamı ya eğitime ya teste verildi
   (94 bağlantı, 4753 grup). Eğitim ve test arasında ortak grup sayısı 0.
3. **Test kümesi en sona saklandı:** Model ve hiperparametre seçimi yalnızca geliştirme kümesinde (3877 görüntü),
   iç içe gruplu çapraz doğrulamayla (dış 5, iç 3 kat) yapıldı. Test kümesi (969 görüntü) yalnızca bir kez,
   en sonda kullanıldı.
4. Özellikler ölçeklendirilirken ölçek, her katta yalnızca o katın eğitim verisinden öğrenildi (Pipeline).

Yine de kişi kimliği olmadığı için sızıntı **tamamen dışlanamaz**; bunu raporda açıkça yazdık.

### 17. Veri setinin sınırlamaları nelerdir?

- **Kaynak:** Kaggle "Face Shape Dataset" (niten19, CC0 lisanslı), 5000 görüntü, temizlik sonrası 4846.
- **Temsil:** Yalnızca **ünlü kadınların** fotoğrafları. Erkekler, farklı yaş grupları ve farklı etnik kökenler
  yeterince temsil edilmiyor olabilir.
- **Etiket gürültüsü:** Yüz şekli öznel bir kavram; etiketler tek bir kişinin ya da topluluğun görüşü. Bu yüzden
  %70.9, modelin **veri setindeki etiketlerle uyumu** anlamına gelir, "yüz şeklini %70.9 doğru bilir" demek
  değildir.
- **Elmas sınıfı yok:** Veri setinde bulunmadığı için SVM 5 sınıf tahmin eder. Geometrik yöntemde elmas var.
- **Tek fotoğraf ↔ canlı akış:** Model durağan fotoğraflarla eğitildi. Canlı kamerada birçok karenin medyanı
  kullanılıyor, ancak canlı akıştaki başarı ayrıca ölçülmedi.
- Fotoğraflar makyajlı, poz verilmiş ve farklı ışıklarda çekilmiş.

### 18. Neden PostgreSQL?

Kullanıcılar, favoriler, yorumlar ve katalog arasında **ilişkiler** var: bir yorum bir kullanıcıya ve bir gözlüğe
bağlı. İlişkisel bir veri tabanı bunları yabancı anahtarlarla, tutarlı biçimde saklar. PostgreSQL açık
kaynaklıdır, kısıtlamaları (tekil e-posta, puan 1–5 aralığı gibi) veri tabanı düzeyinde uygular ve gerçek
projelerde yaygın kullanılır. Şema değişiklikleri **Alembic** migration'larıyla sürümlenir. Uygulamanın kendi
verileri ve testleri ayrı veri tabanlarında tutulur (`sanal_gozluk`, `sanal_gozluk_test`). Yüz görüntüsü ya da
yüz noktası saklanmaz; bunun için bir tablo bile yoktur.

### 19. Neden FastAPI?

Python tabanlı ve hızlı bir web çatısıdır. Bu proje için önemli üç nedeni var:

1. **Model ile aynı dil.** SVM modeli Python ile eğitildi; tahmin de Python'da yapılıyor.
2. **Otomatik doğrulama.** İstek gövdeleri Pydantic şemalarıyla tanımlanır. Örneğin SVM isteğinde tam olarak
   21 sonlu sayı olmalıdır; yanlış istek otomatik olarak 422 hatası alır.
3. **Otomatik belge.** `http://127.0.0.1:8000/docs` adresinde tüm API'nin etkileşimli belgesi kendiliğinden
   oluşur.

Ek olarak: parolalar scrypt ile özetlenir, oturum HttpOnly ve SameSite=Strict çerezde tutulur, yönetici yetkisi
her istekte sunucuda denetlenir. Veri tabanı erişimi SQLAlchemy ile parametreli sorgularla yapılır; SQL
enjeksiyonu testlerle denendi.

### 20. Projenin özgün katkısı nedir?

- **Gerçek zamanlı yerleştirme hattı:** Afin 2D ve poz matrisli 3D yerleştirme, One Euro filtresi, derinlik
  tamponuyla örtme. Hepsi tarayıcıda, görüntü dışarı çıkmadan çalışıyor.
- **Algoritma Modu:** Noktaları, ölçümleri, afin matrisi, ham ve filtrelenmiş değerleri ve SVM istek kararlarını
  canlı gösteren eğitim amaçlı bir görünüm.
- **Kendi eğittiğimiz yüz şekli modeli:**
  - 21 özellik tasarımı;
  - kişi sızıntısına karşı gruplama;
  - iç içe çapraz doğrulama;
  - istatistiksel karşılaştırma (bootstrap güven aralıkları, McNemar);
  - modelin bağımlılıksız JSON olarak dışa aktarılması;
  - tarayıcı ile Python arasında birebir aynı özellik hesabı.
- **Parametrik gözlük kataloğu:** 30 model tek bir parametrik tanımdan üretilir. Her model süperelips ya da
  çokgen cam; tam, yarım, çerçevesiz veya clubmaster çerçeve; şeffaf asetat seçeneklerinden oluşur ve aynı
  tanımdan hem 2D PNG hem 3D model çıkar. Bir test, her modelde 2D ve 3D cam hattının aynı olduğunu denetler.
- **Gizlilik odaklı tasarım:** Sunucuya yalnızca 21 sayı gider. Bu bir testle de doğrulanıyor.
- **Dürüst değerlendirme:** Geometrik yöntemin ölçülen başarısı (0.415) ve SVM'in sınırlamaları gizlenmeden
  raporlandı.
- **Test kapsamı:** 711 otomatik test (frontend 511, backend 200).

### 21. Hangi kısımlar hazır model, hangileri kendi eğittiğiniz model?

| Bileşen | Hazır mı, bizim mi? |
|---|---|
| Yüz tespiti ve 478 nokta (MediaPipe Face Landmarker) | **Hazır**, önceden eğitilmiş Google modeli. Değiştirilmedi, yeniden eğitilmedi. |
| Kafa pozu matrisi | **Hazır** (MediaPipe çıktısı). Açılara çevirme ve hizalama bizim. |
| 2D afin yerleştirme, One Euro, 3D çizim, örtme | **Bizim kodumuz** (model değil, algoritma). |
| Geometrik yüz şekli sınıflandırması | **Bizim kural tabanlı yöntemimiz** (eğitim yok; prototipler elle belirlendi). |
| SVM yüz şekli modeli | **Bizim eğittiğimiz model.** 4846 görüntü üzerinde scikit-learn ile eğitildi, JSON olarak dışa aktarıldı ve sunucuda kendi saf Python kodumuzla çalıştırılıyor. |
| Random Forest | **Bizim eğittiğimiz**, yalnızca karşılaştırma için; uygulamada kullanılmıyor. |

---

## Hızlı sayı kartı

| Konu | Değer |
|---|---|
| Ham / temiz veri | 5000 / 4846 (okunamayan 2, çakışan 20, yinelenen 132) |
| Geliştirme / test | 3877 / 969 |
| SVM (21 özellik) test | makro F1 0.705, doğruluk 0.709 |
| RF (21 özellik) test | makro F1 0.672, doğruluk 0.675 |
| Geometrik test | makro F1 0.415, doğruluk 0.465 |
| SVM hiperparametreleri | C = 30, γ = 0.25/21, 2508 destek vektörü |
| SVM tek tahmin | ≈ 0.26 ms (scikit-learn), ≈ 5 ms (uygulamada, saf Python) |
| JS ↔ Python özellik farkı | en fazla 5.7 × 10⁻¹⁴ |
| Testler | 711 (frontend 511, backend 200) |
| Gözlük kataloğu | 30 parametrik model (2D + 3D), 5 şekil grubu |

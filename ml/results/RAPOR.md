# Aşama 13 — Random Forest ve SVM ile geometrik algoritmanın karşılaştırılması

> **Önemli:** Bu sayılar, niten19 veri setinin **etiketleriyle uyumu** ölçer; gerçek dünyadaki yüz şekli
> doğruluğu değildir. Etiketleme yöntemi belgelenmemiştir ve Aşama 12'de etiket hataları doğrulanmıştır.
> Model canlı sisteme entegre edilmedi; mevcut geometrik algoritma değiştirilmedi.

Tüm sayılar [metrics.json](metrics.json) dosyasındandır. Sabit seed (13) ile iki ayrı çalıştırmada
zamanlama dışındaki tüm sonuçlar birebir aynı çıktı.

## 1. Veri hazırlama

| Adım | Sayı |
|---|---|
| Ham görüntü | 5.000 |
| Bozuk dosya (atıldı) | 2 |
| Etiketi çelişen kopya gruplarındaki görüntüler (hangi etiketin doğru olduğu bilinmediği için hepsi atıldı) | 20 |
| Kopyalar (her gruptan bir temsilci kaldı) | 132 |
| **Temiz veri** | **4.846** |
| Geliştirme kümesi (model ve özellik seçimi, CV) | 3.877 (sınıf başına 767–782) |
| **Nihai test kümesi** (yalnızca son değerlendirmede, bir kez) | **969** (sınıf başına 192–195) |

**Gruplama ve sızıntı:**
- Aşama 12'deki kopya grupları temizlik sırasında tek görüntüye indirildi. Kalan görüntülerde hizalanmış yüz noktası uzaklığı ≤ 0,0065 olan çiftler (aynı çekim ya da büyük olasılıkla aynı kişi) birleşim-bulma ile aynı gruba kondu: 94 bağlantı, 4.753 grup (83 grup 2'li, 5 grup 3'lü).
- Bir grup hiçbir zaman hem eğitim hem değerlendirme tarafına düşmez; nihai test ile geliştirme kümesi arasında ortak grup sayısı 0 (kodda `assert` ile kontrol ediliyor).
- **Kişi bazlı sızıntı tamamen önlenmedi.** Veri setinde kişi kimliği yok ve yüz tanıma modeli kullanılmadı. Aynı ünlünün farklı fotoğrafları büyük olasılıkla farklı gruplara düşüyor ve hem eğitimde hem testte yer alabiliyor. Bu nedenle sonuçlar bir miktar iyimser olabilir.

**Ayrım:**
- **Nihai test:** `StratifiedGroupKFold` (5 kat, karıştırmalı, seed 13) ile ayrılan ilk kat (%20).
- **Geliştirme kümesi:** İç içe gruplu ve tabakalı çapraz doğrulama. Dış döngü 5 kat (performans tahmini), iç döngü 3 kat (hiperparametre araması).
- **Sızıntı önlemi:** Ölçekleme (`StandardScaler`) ve hiperparametre araması `Pipeline` içinde; yalnızca o katın eğitim verisinde öğreniliyor.
- **Nihai modeller:** Tüm geliştirme kümesinde 5 katlı gruplu CV ile arama yapılıp yeniden eğitildi ve test kümesinde **bir kez** değerlendirildi.
- **Model seçimi:** Yalnızca geliştirme kümesindeki iç içe CV makro F1'e göre yapıldı; test sonuçları seçimde ve ayarlamada kullanılmadı.

## 2. Özellik setleri

| Set | Özellikler | Sayı |
|---|---|---|
| A: mevcut 5 | L, F, J, C, A (canlı sistemle aynı formüller, Aşama 12'de JS ile birebir doğrulandı) | 5 |
| B: 5 + 6 oran | A + şakak, dış göz köşeleri, çene ortası, çene yüksekliği, alın yüksekliği, alt yüz yüksekliği | 11 |
| C: B + profil | B + yüz kenar çizgisinin (FACE_OVAL, 36 nokta) alın üstünden çene ucuna 10 seviyedeki genişliği (`w05`…`w95`, göz hattı yatay, elmacık genişliğine bölünmüş) | 21 |

## 3. Yöntemler

| Yöntem | Ayrıntı |
|---|---|
| Geometrik (mevcut) | Eğitim yok. 6 sınıflı (elmas dahil) prototip sınıflandırması, değiştirilmeden çalıştırıldı |
| Çoğunluk sınıfı | Alt sınır için başvuru noktası |
| Random Forest | 300 ağaç; arama: `max_depth` {∞, 10} × `min_samples_leaf` {1, 5, 15} × `max_features` {√n, 0,5} = 12 kombinasyon |
| SVM (RBF) | StandardScaler + SVC; arama: C {0,3, 1, 3, 10, 30} × γ {0,25, 0,5, 1, 2, 4}/n_özellik = 25 kombinasyon |

**Geometrik algoritma ile 5 sınıflı veri setini karşılaştırma politikası:**
- Algoritma 6 sınıf üretir; veri setinde elmas yoktur.
- Elmas tahminleri başka sınıfa **çevrilmez** ve örnekler değerlendirmeden **çıkarılmaz**: elmas tahmini her zaman yanlış sayılır.
- Makro ölçütler veri setinin 5 sınıfı üzerinden hesaplanır.
- Karışıklık matrisinde elmas ayrı bir sütun olarak gösterilir.
- Sonuç: Test kümesinde algoritma hiç elmas tahmini yapmadı (tüm test 0, kalite alt kümesi 0).

**Tek kare notu:** Canlı sistem 30'dan fazla karenin medyanını ve kalite kapılarını kullanır. Burada her
örnek tek bir fotoğraftır; geometrik algoritma tasarlandığından daha zor bir koşulda çalışıyor.

## 4. Sonuçlar

![Model karşılaştırması](figures/01_model_karsilastirma.png)

### 4.1 Karşılaştırma tablosu (tüm temiz veri)

GA = güven aralığı.
- **CV:** 5 dış katın ortalaması; %95 GA t dağılımıyla. Katlar tam bağımsız olmadığından aralık yaklaşıktır.
- **Test:** %95 GA, grup düzeyinde 2.000 bootstrap ile.

| Yöntem | CV makro F1 (%95 GA) | CV doğruluk | Test doğruluk (%95 GA) | Test makro P | Test makro R | Test makro F1 (%95 GA) |
|---|---|---|---|---|---|---|
| Çoğunluk sınıfı | 0,067 [0,067–0,067] | 0,202 | 0,201 [0,176–0,227] | 0,040 | 0,200 | 0,067 [0,060–0,074] |
| Geometrik (mevcut) | 0,382 [0,369–0,396] | 0,440 | 0,465 [0,433–0,497] | 0,526 | 0,465 | 0,415 [0,386–0,440] |
| RF · A | 0,584 [0,567–0,600] | 0,588 | 0,609 [0,574–0,640] | 0,599 | 0,609 | 0,602 [0,569–0,632] |
| SVM · A | 0,603 [0,590–0,616] | 0,607 | 0,616 [0,587–0,646] | 0,607 | 0,616 | 0,609 [0,581–0,638] |
| RF · B | 0,635 [0,603–0,666] | 0,637 | 0,656 [0,626–0,687] | 0,651 | 0,656 | 0,653 [0,623–0,681] |
| SVM · B | 0,673 [0,659–0,686] | 0,674 | 0,700 [0,670–0,728] | 0,694 | 0,699 | 0,696 [0,666–0,724] |
| RF · C | 0,649 [0,627–0,671] | 0,652 | 0,675 [0,646–0,705] | 0,671 | 0,675 | 0,672 [0,643–0,701] |
| **SVM · C** (CV ile seçilen) | **0,691 [0,678–0,705]** | 0,692 | **0,709 [0,679–0,737]** | 0,703 | 0,709 | **0,705 [0,675–0,732]** |

- Geometrik algoritmanın bu tablodaki değerleri, Aşama 12'deki %44'lük değerle doğrudan karşılaştırılmamalı. O değer tüm 4.998 görüntüde (kopyalar dahil) ölçülmüştü; buradakiler temiz verinin aynı CV katları ve aynı test kümesi üzerindedir.
- **İstatistiksel karşılaştırma** (nihai testte, kesin McNemar testi):
  - SVM · C ile geometrik algoritma karşılaştırıldığında yalnızca SVM'in doğru bildiği 319, yalnızca geometriğin doğru bildiği 83 örnek var (p ≈ 1·10⁻³³).
  - RF · C ile SVM · C karşılaştırıldığında yalnızca RF'nin doğru bildiği 54, yalnızca SVM'in doğru bildiği 87 örnek var (p = 0,007).
  - Not: Bu ikinci karşılaştırma test sonuçlarına bakılarak seçilmedi, önceden belirlenmişti.
- **CV ile test tutarlılığı:** Test değerleri CV'den biraz yüksek, ancak her yöntemde CV güven aralığına yakın ve sıralama aynı. Bu fark, testteki tek bir kat ile CV'deki daha küçük eğitim kümelerinden kaynaklanabilir.

### 4.2 Sınıf bazlı F1 (nihai test)

| Yöntem | Kalp | Uzun | Oval | Yuvarlak | Kare |
|---|---|---|---|---|---|
| Geometrik | 0,018 | 0,736 | 0,428 | 0,294 | 0,596 |
| RF · C | 0,587 | 0,822 | 0,520 | 0,683 | 0,749 |
| SVM · C | 0,624 | 0,877 | 0,536 | 0,707 | 0,779 |

Tüm modellerin tüm sınıflardaki değerleri `metrics.json` dosyasındadır.

![Sınıf bazlı F1](figures/03_sinif_bazli_f1.png)

**Karışıklık matrisleri** (nihai test, satır yüzdesi, parantez içinde sayı):

![Geometrik](figures/02a_karisiklik_geometrik.png)
![Random Forest](figures/02b_karisiklik_rf.png)
![SVM](figures/02c_karisiklik_svm.png)

Yorum:
- Geometrik algoritma kalp ve yuvarlak yüzlerin çoğunu oval olarak tahmin ediyor. Prototipleri bu veri setinin etiket tanımlarıyla örtüşmüyor (Aşama 12).
- Modellerde en zor sınıf **oval**. Örneklerin %31'i kalp, %9'u yuvarlak olarak tahmin ediliyor. Oval, diğer şekiller arasında "orta" bir sınıf olduğu için sınırları en belirsiz olan sınıf.

### 4.3 Canlı kalite kapılarından geçen alt küme

Canlı sistemin kapıları (poz, yüz boyutu, kadraj, ağız kapalı, makul oranlar, alın görünür) tek kare
için uygulandı.

| Yöntem | Test makro F1 (tümü) | Kapı alt kümesi doğruluk | Kapı alt kümesi makro F1 (%95 GA) | CV kapı alt kümesi makro F1 |
|---|---|---|---|---|
| Geometrik | 0,415 | 0,441 | 0,386 [0,334–0,432] | 0,371 |
| RF · C | 0,672 | 0,667 | 0,613 [0,552–0,669] | 0,581 |
| SVM · C | 0,705 | 0,700 | 0,663 [0,602–0,719] | 0,646 |

- **Kapsama:** Nihai testte 969 örneğin 297'si (%30,7) kapılardan geçti; CV'de bu oran %29,9.
- **Sınıf dengesi bozuluyor:** Alt kümede sınıf başına kalp 35, uzun 29, oval 47, yuvarlak 88, kare 98 örnek var. Gülümseyen ve başı eğik fotoğraflar, en çok kalp ve uzun sınıflarında reddediliyor.
- **Sonuçların yorumu:** Alt kümedeki makro F1'in tüm veriye göre düşük çıkması kapıların işe yaramadığını göstermez. Az örnekli sınıflar (kalp 35) makro ortalamayı ağırlıklı etkiliyor ve aralıklar geniş.
- **Modellerin eğitimi:** Tüm modeller tüm temiz veriyle eğitildi; kapılar yalnızca değerlendirmede alt küme seçmek için kullanıldı.

![Kalite kapıları](figures/06_kalite_kapilari.png)

## 5. Özelliklerin katkısı

**Özellik seti karşılaştırması (CV makro F1):**

| Set | RF | SVM |
|---|---|---|
| A (mevcut 5) | 0,584 | 0,603 |
| B (+6 oran) | 0,635 (+0,051) | 0,673 (+0,070) |
| C (+profil) | 0,649 (+0,014) | 0,691 (+0,018) |

- En büyük kazanç ek oranlardan geliyor; profil küçük ama tutarlı bir katkı yapıyor.
- Aynı 5 özellikle bile öğrenilmiş modeller (0,58–0,60) elle belirlenmiş prototiplerden (0,38) çok daha iyi. Yani mevcut özellikler bilgi taşıyor; sorun, prototiplerin bu etiketlere kalibre olmaması.

**Permütasyon önemi** (SVM · C; bir özellik karıştırıldığında makro F1'in ne kadar düştüğü, CV dış katlarında ölçüldü):
- **En önemliler:** L (yüz uzunluğu / elmacık) 0,276; A (çene açısı) 0,132; C (çene ucu) 0,106. Ardından profilin alın (`w05`, `w25`, `w35`) ve çene (`w85`, `w95`) seviyeleri geliyor.
- **RF ile tutarlılık:** Random Forest'ın safsızlık (impurity) önemi de ilk iki özellik olarak L (0,21) ve A'yı (0,09) gösteriyor.
- **Yorum sınırı:** Profil genişlikleri birbirleriyle ilişkili olduğundan tek tek önem değerleri olduğundan düşük görünebilir.

![Özellik önemi](figures/04_ozellik_onemi.png)

## 6. Süreler (MacBook Air M2, 16 GB, CPU)

| Yöntem | Nihai arama (5 katlı CV, s) | Tek eğitim (s) | 1000 örnek tahmini (ms) | Tek örnek (ms) |
|---|---|---|---|---|
| Geometrik | — | — | 10,4 | 0,010 |
| RF · A | 14,4 | 0,91 | 25,3 | 6,4 |
| SVM · A | 7,9 | 0,18 | 113,1 | 0,25 |
| RF · B | 24,7 | 2,35 | 31,3 | 6,6 |
| SVM · B | 9,3 | 0,22 | 110,4 | 0,26 |
| RF · C | 37,6 | 4,28 | 30,2 | 6,5 |
| SVM · C | 8,8 | 0,22 | 110,1 | 0,26 |

- **Toplam süre** (temizlik, iç içe CV, permütasyon önemi, nihai arama, test): 441 s (7,4 dk). İlk çalıştırma 398 s sürdü.
- **İç içe CV eğitim süresi:** RF · C 92 s, SVM · C 20 s.
- **Tek örnek tahmini:** SVM'in tek örnek tahmini 0,26 ms ve canlı sistemde kare başına sorun yaratmaz (bu ölçüm Python'da). RF'nin tek örnek süresinin büyük kısmı scikit-learn'ün çağrı başına sabit yüküdür.

![Süreler](figures/05_sureler.png)

## 7. En başarılı model

**SVM (RBF) + özellik seti C (21 özellik)**, C = 30, γ = 0,0119 (= 0,25/21).
- Geliştirme kümesinde iç içe CV ile seçildi: makro F1 0,691 [0,678–0,705].
- Nihai testte makro F1 0,705 [0,675–0,732], doğruluk 0,709.
- Geometrik algoritmaya göre makro F1'de yaklaşık +0,29 fark, McNemar p ≈ 1·10⁻³³.

**Not:** SVM için seçilen C = 30 arama ızgarasının üst sınırında (B ve C setlerinde). Daha geniş bir ızgara
CV sonucunu biraz artırabilir. Ancak test sonuçları görüldükten sonra ızgarayı genişletmek, test
kümesine göre ayarlama riski taşıyacağı için bu çalışmada yapılmadı.

## 8. Sınırlamalar

- **Etiketler:** Etiket güvenilirliği bilinmiyor. Sonuçlar gerçek yüz şekli doğruluğu değil, bu veri setinin etiketleriyle uyumdur. Etiketlerin bir kısmı geometrik tanımlarla çelişiyor; örneğin bu veri setindeki "kalp" yüzleri ortalamada ovalden daha uzun.
- **Kişi bazlı sızıntı:** Tamamen önlenmedi. Kimlik bilgisi ve yüz tanıma yok; yalnızca aynı çekim ve çok benzer görüntüler gruplandı.
- **Veri kapsamı:** Yalnızca kadın ünlüler; makyaj, stüdyo ışığı ve saç modelleri ağırlıklı. Erkekler, farklı yaş grupları ve web kamerası görüntüleri için genellenebilirlik ölçülmedi.
- **Elmas sınıfı:** Veri setinde yok. Eğitilen modeller 5 sınıflıdır; elmas yalnızca geometrik algoritmada kalır.
- **Tek kare:** Değerlendirme tek fotoğrafla yapıldı. Canlı sistem çok kareli medyan kullandığından canlı performans farklı olabilir; bu ölçülmedi.
- **Güven aralıkları:** CV aralıkları (5 kat, t dağılımı) yaklaşık; test aralıkları tek bir test kümesine dayanıyor.
- **Arama ızgarası:** SVM'in C parametresi ızgara sınırında seçildi.
- **Tarayıcı ve Python farkı:** Tarayıcıdaki MediaPipe (GPU/WASM) noktaları ile Python CPU noktaları arasındaki fark ölçülmedi.

## 9. Yeniden üretme

`sanal-gozluk/` klasöründen çalıştırın. Veri seti `../veri/niten19/` altında olmalı (bkz. [../README.md](../README.md)).

```bash
ml/.venv/bin/pip install -r ml/requirements.txt
D="../veri/niten19/FaceShape Dataset"
ml/.venv/bin/python -I ml/extract_features.py --data "$D"   # ~1 dk: noktalar ve özellikler
ml/.venv/bin/python -I ml/audit.py                          # kopyalar, gruplar
ml/.venv/bin/python -I ml/train.py                          # ~7 dk: iç içe CV, nihai modeller, test
ml/.venv/bin/python -I ml/plot_results.py                   # grafikler
ml/.venv/bin/python -I ml/export_model.py                   # uygulamanın kullandığı SVM JSON dosyası
```

Eğitilen modeller `ml/out/models/` klasöründe (103 MB, Git dışında). Bu klasör ve `ml/out` Git'e eklenmez;
`ml/results/` yalnızca sayılar ve grafikler içerir (yaklaşık 0,5 MB, yüz görüntüsü veya yüz noktası yok).

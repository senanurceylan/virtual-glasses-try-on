# Canlı Demo Planı (5–7 dakika)

Sunum dosyası: [`sunum.pdf`](sunum.pdf) (16 slayt; kaynak: `sunum-kaynak.html`).
Savunma soruları: [`savunma-hazirlik.md`](savunma-hazirlik.md).
Kamera kontrol listesi: [`asama14-kamera-kontrol.md`](asama14-kamera-kontrol.md).

Öncelik görüntü işleme ve makine öğrenmesidir. Kullanıcı ve yönetici bölümleri destekleyici olarak en sonda,
kısaca gösterilir.

## Demo öncesi hazırlık (sunumdan 10 dk önce)

- [ ] `./scripts/baslat.sh` çalıştırıldı ve tüm satırlar ✓ (PostgreSQL, backend, "SVM servisi: hazır", frontend, proxy).
- [ ] Chrome'da yalnızca http://localhost:5173 açık.
- [ ] Bilgisayar şarjda; kamerayı kullanan uygulamalar (Zoom, FaceTime) kapalı.
- [ ] Kamera izni verildi; bir kez açıp kapatarak denendi.
- [ ] Yüz önden ve eşit aydınlatılmış, arkada pencere yok, kameradan 50–70 cm uzakta. Saç alnı kapatmıyor.
- [ ] Başlangıç ayarları: Algoritma Modu kapalı, mod 2D, gözlük açık, Wayfarer seçili.
- [ ] Bir kullanıcı ve bir yönetici hesabıyla giriş denendi (ilk yönetici komutu: README › İlk yönetici hesabı).
- [ ] Yedek olarak `docs/sunum.pdf` ve `docs/teknik-rapor.pdf` ayrı sekmelerde açık.

## Akış

| Süre | Adım | Ekranda yapılacak | Söylenecek (özet) |
|---|---|---|---|
| 0:00–0:30 | **1. Giriş** | Uygulama açık, kamera çalışıyor. | "Tarayıcıda çalışan, kamera görüntüsünü hiçbir yere göndermeyen gerçek zamanlı sanal gözlük sistemi. Her karede MediaPipe ile 478 yüz noktası çıkarıyoruz." |
| 0:30–1:15 | **2. 2D yerleştirme** | Başı sağa sola yatırın, yaklaşıp uzaklaşın. 30 modellik katalogdan 2–3 çerçeve seçin (ör. **Pilot / sportif** ya da **Çerçevesiz / yarım** filtresiyle). | "Göz köşelerinden göz merkezlerini, aradaki mesafeyi ve açıyı buluyoruz. Gözlük görselini afin dönüşümle öteliyor, döndürüyor ve ölçekliyoruz." |
| 1:15–2:15 | **3. Algoritma Modu** | Araç çubuğunda **Algoritma**'yı açın. Önce **Yalnızca yüz noktaları**, sonra **Varsayılan katmanlar**. Başı yatırın. | "Renkli bölgeler göz, kaş, burun ve dudak. Beyaz halkalar gözlüğün kullandığı dört nokta. d gözler arası mesafe, θ eğim açısı. Panelde canlı afin matris var. Gri halka ham ölçüm, yeşil halka One Euro ile filtrelenmiş değer." |
| 2:15–3:00 | **4. 3D ve örtme** | **3D**'ye geçin, başı yavaşça yana çevirin. **3 · 3D kafa pozu → Occlusion maskelerini göster**'i açıp kapatın. | "MediaPipe'ın dönüşüm matrisinden kafa yönünü alıyoruz (yaw, pitch, roll). Görünmez yüz ağı ve kafa elipsoidi derinlik tamponuna yazılıyor; sap kafanın arkasına geçince gizleniyor." |
| 3:00–4:30 | **5. Yüz şekli: Geometrik → SVM → Karşılaştır** | Algoritma Modu kapalı, mod 2D. Düz bakın, ilerleme dolsun. Yüz analizi panelinde sırayla **Geometrik**, **SVM (ML)** ve **Karşılaştır**'ı açın. Sonra Algoritma Modu'nda adım 7'yi açıp istek sayacını gösterin. | "Geometrik yöntem oranları altı prototiple karşılaştırıyor. SVM'i kendimiz 4846 görüntüyle eğittik. Tarayıcı sunucuya yalnızca 21 sayı gönderiyor. Test kümesinde makro F1 geometrik yöntemde 0.415, SVM'de 0.705. **Bu, veri setindeki etiketlerle uyum; gerçek yüz şekli doğruluğu değil.** Yüzde güven göstermiyoruz, yalnızca ikili oyları gösteriyoruz." |
| 4:30–5:15 | **6. Performans** | Alttaki FPS çubuğunu gösterin. **📷 Ekran görüntüsü** alıp önizlemeyi açın. | "Kameranın sınırı olan 30 FPS'te çalışıyor. Kare işleme süresinin büyük kısmı yüz tespiti. SVM tahmini sunucuda yaklaşık 5 ms ve en fazla iki saniyede bir gönderiliyor. Ölçümler tek cihazda (MacBook Air M2) yapıldı." |
| 5:15–6:15 | **7. Hesap ve yönetici (destekleyici)** | Kullanıcı olarak giriş yapın, bir çerçeveyi favorilere ekleyin ve yorum yazın. Yönetici olarak giriş yapıp **Admin paneli → Kullanıcılar / Yorumlar**'ı gösterin. | "Veriler PostgreSQL'de. Parolalar scrypt ile saklanıyor, oturum HttpOnly çerezde. Yönetici yetkisi her istekte sunucuda denetleniyor." |
| 6:15–7:00 | **8. Kapanış** | Sunumun son slaytı. | "Kod 711 otomatik testle doğrulandı (frontend 511, backend 200). Sınırlamalar: veri seti yalnızca ünlü kadın fotoğrafları, etiketler gürültülü, elmas sınıfı yok, model tek fotoğrafla eğitildi ve canlı akıştaki başarısı ölçülmedi." |

5 dakikaya sığdırmak için 6. ve 7. adımları kısaltın: yalnızca FPS'i ve admin panelinin tek sekmesini gösterin.

## Olası sorular ve kısa cevaplar

Ayrıntılı cevaplar [`savunma-hazirlik.md`](savunma-hazirlik.md) dosyasındadır.

- **"Neden göz bebeği değil göz köşeleri?"** Göz köşeleri bakış yönüyle oynamaz; göz bebeği bakışla kayar.
- **"sx ve sy neden farklı?"** Baş yana dönünce gözler arası 2D mesafe kısalır, 3D mesafe değişmez. Yatay
  ölçek 2D, dikey ölçek 3D mesafeden alınır.
- **"Neden ortografik kamera?"** Gerçek kameranın görüş açısı bilinmiyor. Yüz kameraya göre sığ olduğundan zayıf
  perspektif yeterli ve 3D gözlük 2D ile aynı piksele oturuyor.
- **"One Euro neden düz alçak geçiren değil?"** Kesim frekansı hıza göre artar: durağanken güçlü yumuşatma,
  hareket ederken düşük gecikme. Sentetik testte %90'a ulaşma süresi β = 0 ile 433 ms, One Euro ile 67 ms (30 FPS).
- **"Yüz şekli ne kadar doğru?"** Test kümesinde (969 görüntü) SVM'in makro F1 değeri 0.705, doğruluğu 0.709.
  Bu, veri setinin etiketleriyle uyumdur; etiketler gürültülü olduğundan gerçek doğruluk bilinmiyor. Canlı
  kamerada ayrıca ölçülmedi.
- **"Neden SVM, neden RF değil?"** İç içe çapraz doğrulamada ve testte SVM daha iyiydi (0.705'e karşı 0.672;
  McNemar p ≈ 0.007). Ayrıca model küçük ve tahmini hızlı (sunucuda yaklaşık 5 ms).
- **"30 FPS'ten hızlı olabilir mi?"** Kamera 30 FPS veriyor. Daha hızlı bir kamerada daha yüksek FPS mümkün
  olabilir, ancak bu ölçülmedi.

## Bir şey ters giderse

| Sorun | Çözüm |
|---|---|
| Kamera açılmıyor | Adres çubuğundaki kamera simgesinden izin verip **Tekrar dene**'ye basın. Olmazsa sunum ve raporla anlatın. |
| "Yüz algılanamadı" | Işığa dönün, biraz yaklaşın, yüzün tamamı kadrajda olsun. |
| 3D açılmıyor (WebGL) | Uygulama otomatik 2D'ye düşer. Bunu bir güvenlik özelliği olarak belirtin. |
| Yüz şekli sonuç vermiyor | Paneldeki ilk ✗ koşulu okuyun (baş düz, ağız kapalı, alın açık). Bu da sistemin güvenilirlik kontrolünü gösterir. |
| SVM "sunucu kapalı" / "model yok" diyor | `./scripts/baslat.sh` çıktısındaki "SVM servisi" satırına bakın. Geometrik mod çalışmaya devam eder; bunu tasarımın bir parçası olarak anlatın. |
| Giriş yapılamıyor | Backend çalışıyor mu bakın (http://127.0.0.1:8000/health/db). Yönetici hesabı yoksa README'deki komutla oluşturun. |
| FPS düşük | Diğer uygulamaları kapatın; Algoritma Modu'nda **Varsayılan katmanlar**'a dönün. |

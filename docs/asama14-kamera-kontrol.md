# Aşama 14 — Gerçek kamera kontrol listesi (SVM entegrasyonu)

Otomatik testler ve kamerasız tarayıcı denemesi tamamlandı. Aşağıdakiler gerçek kamera gerektirir.
Chrome, `http://localhost:5173`, backend açık (`uvicorn`), Algoritma Modu açık (adım 7'yi genişletin).

## 1. Temel çalışma
- [ ] Kamera açılıyor; 2D/3D gözlük, One Euro filtresi ve katalog önceki gibi çalışıyor.
- [ ] Katalogdaki yeni 6 model (Oval, Büyük Kare, Panto, İnce Dikdörtgen, Kedi Gözü, Yuvarlak Kemik) hem 2D hem 3D modda
      göz hizasına oturuyor; 3D'de saplar başı çevirince kafanın arkasında gizleniyor.
- [ ] Katalogdaki 30 modelden en az şu tarzlar 2D ve 3D modda denendi: Clubmaster (kaş göz hizasının üstünde), Çerçevesiz
      ve Yarım Çerçeve (cam kenarı/misina kamera görüntüsünde seçilebiliyor), Şeffaf Kristal, Altıgen / Geometrik Asimetrik,
      Kelebek ve Sportif (yüz genişliğini aşmıyor), Pilot Altın ve Çift Köprü Kare (üst köprü çerçeveye bitişik).
- [ ] Katalog filtreleri (şekil grubu, malzeme) kamera açıkken modeli değiştirmeden çalışıyor; seçilen model filtrelenince de deneme sürüyor.
- [ ] Yüz analizi → **Geometrik**: sonuç ve öneriler önceki davranışla aynı.
- [ ] **SVM (ML)**: ~30 geçerli kareden sonra (birkaç saniye) "SVM tahmini (5 sınıf)" ve "x/4" oy çubukları görünüyor;
      **yüzde (%) gösterilmiyor**.
- [ ] Öneri başlığı "Öneriler SVM sonucuna (…) göre" diyor ve öneri kartları SVM sınıfına göre değişiyor.
- [ ] **Karşılaştır**: iki sütun yan yana; aynı/farklı sonuç cümlesi; "Öneriler: geometrik / SVM" seçimi önerileri değiştiriyor.
- [ ] Panelde elmasın desteklenmediği ve gizlilik notu (🔒) görünüyor.

## 2. İstek politikası (Algoritma Modu → 7)
- [ ] Sabit dururken "İstekler" sayacı her karede değil, en fazla ~2 sn'de bir artıyor; yüz değişmiyorsa istek kararı "özellikler değişmedi" oluyor.
- [ ] Başı çevirince / ağzı açınca istek kararı "geometrik ölçüm hazır/kararlı değil" oluyor ve SVM sonucu "son geçerli tahmin" olarak soluklaşıyor.
- [ ] Kadrajdan çıkıp başka biri girince eski SVM sonucu siliniyor (dönem artıyor), yeni ölçüm baştan toplanıyor.

## 3. Ölçümler (sonuçları not edin)
- [ ] **Kamera FPS** — Geometrik modda: ____ · SVM modunda: ____ (fark beklenmiyor; istekler kare döngüsünü beklemez).
- [ ] **API gecikmesi** (son / medyan / p95): ____ / ____ / ____ ms.
- [ ] İstek sayaçları (gönderilen / yanıt / atılan / hata): ____ (hata 0 olmalı).

## 4. Hata senaryoları
- [ ] Backend'i durdurun (uvicorn terminalinde Ctrl+C): SVM "Sunucuya ulaşılamıyor… Geometrik analiz çalışmaya devam ediyor"
      diyor; kamera, gözlük ve geometrik analiz kesilmiyor; Karşılaştır modunda öneriler geometrik ölçüme dönüyor.
- [ ] Backend'i yeniden başlatın: ~15 sn içinde ya da **Tekrar dene** ile SVM yeniden "hazır" oluyor.
- [ ] (İsteğe bağlı) `backend/models/face_shape_svm.json` adını geçici olarak değiştirip backend'i yeniden başlatın:
      SVM "sunucuda kullanılamıyor" diyor, uygulamanın geri kalanı çalışıyor. Sonra adını geri verin.

## 5. Gizlilik
- [ ] Chrome DevTools → Network: `predict` isteğinin gövdesinde yalnızca 21 sayı ve `model_version` var; görüntü ya da nokta yok.

## 6. Nitel gözlem (isteğe bağlı)
- [ ] Birkaç farklı kişiyle SVM ve geometrik sonuçları not edin. Bu gözlemler doğruluk ölçüsü değildir; raporda nitel olarak anılabilir.

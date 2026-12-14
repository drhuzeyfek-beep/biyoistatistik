---
name: tanimlayici
description: Biyoistatistik akışının 3. adımı (analiz). veri-temizle ile üretilen temiz.sav için tanımlayıcı istatistik tablosu (ortalama ± SS, medyan (Ç1–Ç3), min–maks, n (%)) ve normallik tablosu (Shapiro-Wilk ve Kolmogorov-Smirnov) üretir; istenirse bir grup değişkenine göre kolonlara ayırır. Değerler SPSS EXAMINE/FREQUENCIES çıktısından alınır; istenirse (--dogrula) her hücre Python ile bağımsız yeniden hesaplanıp doğrulanır ve tek uyumsuzlukta tablo yazılmaz.
argument-hint: "[veri-adi] [grup-degiskeni]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Tanımlayıcı istatistikler

Argümanlar: $ARGUMENTS (ilk kelime veri adı, ikinci kelime varsa grup değişkeni)

## Kesin kurallar
- Tablodaki sayıları yalnızca `tanimlayici.md` dosyasından aktar. Kendin hesaplama, yuvarlama ya da ondalık değiştirme.
- Tablodaki değerler SPSS çıktısından gelir. Kullanıcı bağımsız Python kontrolü isterse ("doğrula", "Python ile kontrol et") adım 3'teki komutun sonuna `--dogrula` ekle; istenmeden ekleme. Varsayılan kipte betik `Dogrulama: kapali` yazar; bunu doğrulama yapılmış gibi sunma.
- Doğrulama başarısız olursa (çıkış kodu 1, yalnızca `--dogrula` ile) tablo yazılmamıştır. Uyumsuzlukları olduğu gibi göster, "küçük fark" diye geçiştirme, eksik tabloyu elle tamamlamaya çalışma.
- Normallik sonucuna bakıp test seçme ya da "normal dağılıyor / dağılmıyor" hükmü verme. Tabloyu, n'i ve farklı değer sayısını göster. Karar kullanıcının.
- Word ve Excel dosyalarını yalnızca `tablo_hazirla.py` ile üret. Ondalık virgülü ve `%` yerini betik ayarlar; sohbette gösterdiğin tablo `tanimlayici.md`'deki gibi kalır.
- `temiz.sav`, `plan.json` ve betikleri değiştirme.
- Kimlik bilgilerini (ad, TC, telefon) sohbete yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Gerekli dosyalar:
   - `analiz/<ad>/_calisma/temiz/temiz.sav` (SPSS) ya da `temiz.csv` (jamovi motoru): hangisi varsa komutta o yazılır. İkisi de yoksa önce `/biyoistatistik:veri-temizle` çalıştırılmalı. Bunu söyle ve dur.
   - jamovi motorunda değerler jamovi'den alınır; Python'la bağımsız kontrol SPSS'teki gibi yalnız kullanıcı isterse yapılır (`--dogrula`). Çeyreklikler jamovi tanımıyla (R type 7); normallik tablosunda yalnızca Shapiro-Wilk vardır (jamovi Kolmogorov-Smirnov vermez). `temizle.sps` / `tanimlayici.sps` yazılmaz.
   - `analiz/<ad>/_calisma/kontrol/plan.json`: yoksa önce `/biyoistatistik:veri-kontrol` çalıştırılmalı. Bunu söyle ve dur.
2. Grup değişkeni:
   - Verildiyse `plan.json` içinde `tip` alanı `kategorik` olmalı. Değilse betik zaten durur.
   - Verilmediyse `plan.json` içindeki kategorik değişkenleri (`spss_ad` ve `baslik`) listele. Hangisine göre gruplanacağını ya da yalnızca toplam tablo isteyip istemediğini sor. Tahminle grup seçme.
3. Çıktı klasörü: grup varsa `analiz/<ad>/_calisma/tanimlayici/<grup>`, yoksa `analiz/<ad>/_calisma/tanimlayici/toplam`. Çalıştır:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tanimlayici.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" "<cikti klasoru>" [grup]
   ```
4. Çıkış koduna göre:
   - `0`: Başarılı. Adım 5'e geç.
   - `1`: SPSS ile Python arasında uyumsuzluk var, tablo yazılmadı. `dogrulama.txt` içindeki satırları olduğu gibi göster.
   - `2`: Kullanım ya da plan hatası (eksik değişken, grup değişkeni kategorik değil vb.). `DURDURULDU:` mesajını olduğu gibi göster.
   - `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir.
5. Kullanıcıya göster:
   - `tanimlayici.md` içindeki iki tablo ve dipnotlar, değiştirmeden.
   - `UYARI:` ile başlayan satırlar (hesaplanamayan çeyreklikler, grubu eksik olgular).
   - Doğrulama satırı: kaç değerin karşılaştırıldığı.
   - Normallik tablosunda n'i çok küçük ya da farklı değer sayısı n'den belirgin düşük olan satırları ayrıca belirt. Bunu yalnızca dikkat çekmek için yap, hüküm verme.
6. Betiğin ekrana bastığı SPSS frekans tablolarını tekrar etme; aynı bilgi `tanimlayici.md` içinde var.
7. Word ve Excel tablosu: Adım 5'e ulaşıldıysa (doğrulama geçti, `tanimlayici.md` yazıldı) aynı çıktı klasöründe çalıştır. Tablo başlıkları `tanimlayici.md` içinde olduğu için `--baslik` verme.
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<cikti klasoru>/tanimlayici.md" --cikti "<cikti klasoru>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --ad tanimlayici
   ```
   Betik sayı hesaplamaz ve yuvarlamaz. Yalnızca ondalık noktayı virgüle çevirir, `%` işaretini sayının önüne alır, `spss_ad` adlarını `plan.json`'daki başlıklarla değiştirir ve yazdığı dosyaları geri okuyup karşılaştırır.
   - Çıkış `0`: `DOCX:` ve `XLSX:` yollarını ve `UYARI:` satırlarını olduğu gibi bildir.
   - Çıkış `1`: Geri okunan dosya beklenen metinle uyuşmadı, dosyalar silindi. `HATA:` mesajını olduğu gibi göster. `tanimlayici.md` geçerliliğini korur; Word/Excel dosyasını başka yolla üretmeye ya da elle düzeltmeye çalışma.
   - Çıkış `2`: Girdi hatası. `HATA:` mesajını olduğu gibi göster; betiği başka seçeneklerle zorlamaya çalışma.
   - Çıkış `3`: SPSS Python bulunamadı.
8. Dosyaları hatırlat:
   - Adım 7 başarılıysa: `tanimlayici.docx` (Word, Türkçe biçim) ve `tanimlayici.xlsx` (Excel, her tablo ayrı sayfada).
   - `tanimlayici.csv` ve `normallik.csv`: Excel'de açılır, `;` ile ayrılmıştır.
   - `spss_cikti.spv`: SPSS Viewer dosyası. SPSS'te çift tıklanınca açılır; EXAMINE ve FREQUENCIES tabloları, normallik grafikleri ve uyarılar içindedir. Doğrulama başarısız olsa da yazılır, `DURDURULDU` durumunda yazılmaz.
   - `tanimlayici.sps`: Kullanılan SPSS sözdizimi. SPSS'te açılıp aynı çıktıyı üretmek için çalıştırılabilir.
   - `dogrulama.txt`: Doğrulama kaydı.
9. Sonraki adım: Metin için `/biyoistatistik:tablo-yorumla <ad> tanimlayici/<grup|toplam>`. Kullanıcı isterse çalıştır; kendiliğinden başlatma.

## Son adım: sonuç klasörü
Başarılı bir çalıştırmadan sonra kullanıcının açacağı dosyaları projenin tek klasöründe topla:
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. Kullanıcıya dosyaları `analiz/<ad>/sonuc/` içinden açmasını söyle (orijinal Excel, temiz veri, SPSS çıktısı, Word, Excel, yorum); `_calisma/` ara dosyalar içindir.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık). Analiz sonuçları `_calisma/` içinde geçerlidir; kullanıcı dosyayı kapatınca komutu yeniden çalıştır.
- Betik yalnızca kopyalar; tablodan eski Word/Excel ya da yorum dosyalarını almaz ve uyarır. Bunları elle kopyalamaya çalışma.

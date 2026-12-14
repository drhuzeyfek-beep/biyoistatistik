---
name: sagkalim
description: Biyoistatistik akışının analiz adımı (sağkalım / olaya kadar geçen süre). veri-temizle ile üretilen temiz.sav üzerinde Kaplan-Meier sağkalım tahmini yapar; gruplar log-rank testiyle karşılaştırılır; istenirse Cox orantılı hazard regresyonuyla (ENTER, Breslow) hazard oranları ve %95 GA verilir, orantılı hazard varsayımı her parametre için sınanır. Her grupta n, olay sayısı, medyan sağkalım (%95 GA) ve istenen zamanlarda sağkalım oranı (%95 GA) tabloya girer. Süre ve olay değişkenini araştırmacı belirtir. Sayılar SPSS KM ve COXREG çıktısından alınır; istenirse (--dogrula) her sayı Python'da bağımsız hesaplanıp SPSS'le karşılaştırılır ve tek uyumsuzlukta sonuç verilmez.
argument-hint: "[veri-adi]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Sağkalım analizi (Kaplan-Meier, log-rank, Cox)

Argümanlar: $ARGUMENTS (ilk kelime veri adı)

## Kesin kurallar
- Sayıları yalnızca betiğin ürettiği `tablo.md` dosyasından aktar. Kendin hesaplama, yuvarlama ya da ondalık değiştirme.
- Süre, olay ve olay düzeyini tahminle verme. Araştırmacıya sor; cevabı komuta yaz. Varsayılan olay düzeyi büyük kodlu düzeydir (ör. 1 = öldü); araştırmacı başka düzey derse `--olay-kod` ekle.
- Cox modeline değişkenleri araştırmacı seçer. Otomatik değişken seçimi (adımsal) yoktur, önerme. Tek değişkenli analizlerden p'ye bakarak değişken seçme.
- Sağkalım süresi tek bir sayısal sütun olmalı (tanı ya da girişten olay/son izleme kadar geçen süre). Veride tarih sütunları varsa süreyi kendin hesaplama: araştırmacıdan süre sütununu veri dosyasında hazırlamasını iste ve `/biyoistatistik:veri-kontrol` ile yeniden başla.
- Tablodaki sayılar SPSS çıktısından gelir. Kullanıcı bağımsız Python kontrolü isterse komutun sonuna `--dogrula` ekle; istenmeden ekleme. Varsayılan kipte betik `dogrulama: kapali` yazar; bunu doğrulama yapılmış gibi sunma.
- Doğrulama başarısız olursa (çıkış kodu 1) sonuç verilmez. Uyumsuzlukları olduğu gibi göster, tabloyu elle tamamlamaya çalışma.
- HR'yi neden-sonuç diliyle anlatma ("riski artırır" değil, "daha yüksek hazard ile ilişkili"). Klinik hüküm çıkarma.
- Orantılı hazard varsayımı ihlal edilmişse (notta p<0.05) bunu açıkça söyle. Tabakalı model, zamana bağlı etki, yarışan riskler, landmark analizi eklentide yoktur; bunları uygulamaya çalışma, istatistikçiye yönlendir.
- Word ve Excel dosyalarını yalnızca `tablo_hazirla.py` ile üret.
- KM ve COXREG komutları SPSS Advanced Statistics modülünü gerektirir; lisansta yoksa betik çıkış 2 ile durur.
- `temiz.sav`, `plan.json` ve betikleri değiştirme. Kimlik bilgilerini sohbete yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Gerekli dosyalar:
   - `analiz/<ad>/_calisma/temiz/temiz.sav` (SPSS) ya da `temiz.csv` (jamovi motoru): hangisi varsa komutta o yazılır. İkisi de yoksa önce `/biyoistatistik:veri-temizle`. Bunu söyle ve dur.
   - jamovi motorunda değerler jamovi'deki R'dan (survival paketi; Cox'ta Breslow) alınır; Python'la bağımsız kontrol SPSS'teki gibi yalnız kullanıcı isterse yapılır (`--dogrula`). Medyan sağkalım R kuralıyla, %95 GA'sı güven bantlarından (Brookmeyer-Crowley) verilir; SPSS'in medyan ± 1.96 × SH aralığından farklıdır, üst sınır "ulaşılmadı" olabilir. Tablo notunda yazar, kullanıcıya söyle.
   - `analiz/<ad>/_calisma/kontrol/plan.json`: yoksa önce `/biyoistatistik:veri-kontrol`. Bunu söyle ve dur.
2. Araştırmacıyla netleştir (`plan.json` içindeki `spss_ad`, `baslik`, `tip` alanlarına bakarak):
   - Süre değişkeni (sayısal) ve birimi (gün, ay, yıl). Birim sütun başlığında yoksa söyle; şekil ekseni başlıktan yazılır.
   - Olay değişkeni: iki düzeyli kategorik (ör. 0 = sağ/sansürlü, 1 = öldü). Hangi düzey olay? Varsayılan büyük kodlu düzeydir.
   - Grup değişkeni (isteğe bağlı, kategorik, en çok 8 düzey): KM eğrileri bu gruplara göre çizilir ve log-rank testiyle karşılaştırılır. Üç ve daha çok grupta log-rank genel testtir; ikili karşılaştırma yoktur.
   - Cox modeli (isteğe bağlı): açıklayıcı değişkenler (sayısal ya da kategorik). Kategorik değişkende en küçük kod referanstır.
   - Belirli zamanlarda sağkalım (isteğe bağlı): ör. 12 ve 24. ay için `--zamanlar "12,24"`.
3. Çıktı klasörü: `analiz/<ad>/_calisma/sagkalim/<klasör>`. Klasör adı kısa olsun (ör. grup değişkeninin adı, `tedavi`); aynı klasör varsa üzerine yazılacağını söyle.
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sagkalim.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" "<cikti klasoru>" --sure <sure> --olay <olay> [--olay-kod <kod ya da etiket>] [--grup <grup>] [--cox "<x1>,<x2>"] [--zamanlar "12,24"]
   ```
   - Çıkış `0`: Adım 4.
   - Çıkış `1`: Uyumsuzluk var, `tablo.md` yazılmadı. `OK` dışındaki satırları ve `dogrulama:` satırını olduğu gibi göster, dur.
   - Çıkış `2`: `DURDURULDU:` mesajını olduğu gibi göster ve dur. Olası nedenler: süre sayısal değil ya da negatif değer var; olay değişkeni tam iki düzeyli değil (mesaj düzeyleri listeler); `--olay-kod` düzeylerden biri değil; hiç olay yok; bir Cox değişkeninin bir düzeyinde hiç olay yok (tam ayrışma); Cox modeli kestirilemedi; SPSS Advanced Statistics modülü yok.
   - Çıkış `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir. Dur.
4. Sonucu göster:
   - `tablo.md` içindeki tablolar ve dipnotlar, değiştirmeden (Cox varsa ikinci tablo Cox regresyonudur).
   - Araştırmacı notundaki uyarılar: olay tanımının "varsayılan" mı "araştırmacı belirtti" mi olduğu (varsayılansa doğru olup olmadığını sor), eksik veri, küçük grup, medyana ulaşılmaması, risk altında hasta kalmayan zaman, parametre başına olay sayısı (EPV) uyarısı, orantılı hazard sınaması.
   - Cox'ta Holm düzeltmesi uygulanmaz (regresyon ve lojistikle aynı kural).
5. Word ve Excel tablosu: `tablo.md` yazıldıysa aynı klasörde çalıştır (Cox varsa iki `--baslik`).
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<cikti klasoru>/tablo.md" --cikti "<cikti klasoru>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --ad tablo --baslik "Sağkalım analizi" [--baslik "Cox regresyonu"]
   ```
   Çıkış kodlarını `karsilastirma` becerisindeki gibi ele al (0: `DOCX:`/`XLSX:` yollarını bildir; 1: `HATA:` göster, dosyalar silindi; 2: girdi hatası; 3: SPSS Python yok).
6. Dosyaları hatırlat: `spss_cikti.spv` (SPSS Viewer), `tablo.md`, `sagkalim.json` (KM eğrileri, risk altındaki hasta sayıları için ham süreler ve doğrulama kaydı; hasta verisi içerir, paylaşma), `cox.json` (Cox varsa), `km.xml`, `cox.xml`, `ph_*.xml` (SPSS ham çıktısı), adım 5 başarılıysa `tablo.docx` ve `tablo.xlsx`.
7. Şekil: Kaplan-Meier eğrileri (sansür çentikleri ve risk altındaki hasta tablosuyla) için `/biyoistatistik:grafik <ad> km sagkalim/<klasör>`; Cox varsa HR orman grafiği için `/biyoistatistik:grafik <ad> orman sagkalim/<klasör>`. Kullanıcı isterse çalıştır.
8. Sonraki adım: Bulgular metni için `/biyoistatistik:tablo-yorumla <ad> sagkalim/<klasör>`. Kullanıcı isterse çalıştır; kendiliğinden başlatma.

## Son adım: sonuç klasörü
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. Sağkalım tabloları ve şekilleri `12_sagkalim_<klasör>` adıyla gelir.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık); kullanıcı dosyayı kapatınca yeniden çalıştır.

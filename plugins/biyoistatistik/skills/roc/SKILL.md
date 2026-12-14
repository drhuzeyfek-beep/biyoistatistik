---
name: roc
description: Biyoistatistik akışının analiz adımı (tanı testi). veri-temizle ile üretilen temiz.sav üzerinde bir ya da daha fazla sayısal belirtecin ikili bir durumu (hastalık var/yok) ayırt etme gücünü ROC analiziyle değerlendirir. Her belirteç için AUC, %95 GA (DeLong) ve AUC=0.5 için p; Youden indeksine göre kesim noktası, duyarlılık, özgüllük, PPV ve NPV verilir. İki ya da daha fazla belirteçte AUC'ler aynı hastalarda DeLong testiyle karşılaştırılır. Yönü (büyük ya da küçük değer pozitif) ve pozitif durumu araştırmacı belirtir. Sayılar SPSS ROC ANALYSIS çıktısından alınır; istenirse (--dogrula) her sayı Python'da bağımsız hesaplanıp SPSS'le karşılaştırılır ve tek uyumsuzlukta sonuç verilmez.
argument-hint: "[veri-adi]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# ROC analizi

Argümanlar: $ARGUMENTS (ilk kelime veri adı)

## Kesin kurallar
- Sayıları yalnızca betiğin ürettiği `tablo.md` dosyasından aktar. Kendin hesaplama, yuvarlama ya da ondalık değiştirme.
- Yönü ve pozitif durumu tahminle verme. Araştırmacıya sor; cevabı komuta yaz. AUC 0.5'in altında çıkarsa yönü kendin çevirip yeniden çalıştırma: notu araştırmacıya göster ve yönü ona sor.
- Kesim noktası yalnızca Youden indeksiyle seçilir. Başka bir kesim noktası (ör. hedef duyarlılık) önerme ya da hesaplama.
- Tablodaki sayılar SPSS çıktısından gelir. Kullanıcı bağımsız Python kontrolü isterse komutun sonuna `--dogrula` ekle; istenmeden ekleme. Varsayılan kipte betik `dogrulama: kapali` yazar; bunu doğrulama yapılmış gibi sunma.
- Doğrulama başarısız olursa (çıkış kodu 1) sonuç verilmez. Uyumsuzlukları olduğu gibi göster, tabloyu elle tamamlamaya çalışma.
- AUC'den klinik hüküm çıkarma ("mükemmel tanı testi" gibi). İstenirse yalnızca hangi satırlarda p<0.05 olduğunu belirt.
- Word ve Excel dosyalarını yalnızca `tablo_hazirla.py` ile üret.
- ROC ANALYSIS komutu SPSS 26 ve üstünü gerektirir; daha eski sürümde betik çıkış 2 ile durur.
- `temiz.sav`, `plan.json` ve betikleri değiştirme. Kimlik bilgilerini sohbete yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Gerekli dosyalar:
   - `analiz/<ad>/_calisma/temiz/temiz.sav` (SPSS) ya da `temiz.csv` (jamovi motoru): hangisi varsa komutta o yazılır. İkisi de yoksa önce `/biyoistatistik:veri-temizle`. Bunu söyle ve dur.
   - jamovi motorunda AUC, ROC eğrisi, Youden kesim noktası, duyarlılık ve özgüllük jamovi'deki R'dan (ROCR paketi) alınır; Python'la bağımsız kontrol SPSS'teki gibi yalnız kullanıcı isterse yapılır (`--dogrula`). jamovi'de DeLong yöntemi olmadığı için AUC'nin standart hatası, %95 GA'sı, p değeri ve AUC karşılaştırmaları yalnız Python ile hesaplanır (ikinci bir hesapla doğrulanmaz); tablo notunda yazar, kullanıcıya söyle.
   - `analiz/<ad>/_calisma/kontrol/plan.json`: yoksa önce `/biyoistatistik:veri-kontrol`. Bunu söyle ve dur.
2. Araştırmacıyla netleştir (`plan.json` içindeki `spss_ad`, `baslik`, `tip` alanlarına bakarak):
   - Durum değişkeni: iki düzeyli kategorik (ör. hastalık var/yok, tanı altın standardı). Hangisi olduğunu sor.
   - Pozitif durum: hangi düzey hastalık/olay? Varsayılan büyük kodlu düzeydir; araştırmacı başka düzey derse `--pozitif <etiket>` ekle.
   - Belirteçler: sayısal değişkenler. Her biri için yönü sor: büyük değer mi pozitif (`buyuk`), küçük değer mi (`kucuk`; ör. albümin, ejeksiyon fraksiyonu). Yön sorulmadan verilmezse betik büyük kabul eder ve bunu notta "varsayılan" diye yazar.
3. Çıktı klasörü: `analiz/<ad>/_calisma/roc/<klasör>`. Klasör adı kısa olsun (ör. durum değişkeninin adı, `sepsis`); aynı klasör varsa üzerine yazılacağını söyle.
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/roc.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" "<cikti klasoru>" --durum <durum> --belirtecler "<b1>,<b2>:kucuk" [--pozitif <etiket>]
   ```
   - Çıkış `0`: Adım 4.
   - Çıkış `1`: Uyumsuzluk var, `tablo.md` yazılmadı. `OK` dışındaki satırları ve `dogrulama:` satırını olduğu gibi göster, dur.
   - Çıkış `2`: `DURDURULDU:` mesajını olduğu gibi göster ve dur. Olası nedenler: durum değişkeni kategorik değil ya da veride tam iki düzeyli değil (mesaj düzeyleri listeler); belirteç sayısal değil; yön `buyuk`/`kucuk` dışında; `--pozitif` durum düzeylerinden biri değil; değişken metin olarak kayıtlı.
   - Çıkış `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir. Dur.
4. Sonucu göster:
   - `tablo.md` içindeki tablolar ve dipnotlar, değiştirmeden (birden çok belirteçte ikinci tablo AUC karşılaştırmasıdır).
   - Araştırmacı notundaki uyarılar: eksik veri, AUC<0.5 (yön), küçük grup, tam ayırma, GA'nın 1'de kesilmesi, karşılaştırmanın ortak hastalarda yapıldığı. Yön ve pozitif durumun "varsayılan" mı "araştırmacı belirtti" mi olduğunu söyle; varsayılansa doğru olup olmadığını sor.
   - Holm sonucu araştırmacı notundadır; tablodaki p değerleri düzeltilmemiştir.
5. Word ve Excel tablosu: `tablo.md` yazıldıysa aynı klasörde çalıştır (iki tablo varsa iki `--baslik`).
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<cikti klasoru>/tablo.md" --cikti "<cikti klasoru>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --ad tablo --baslik "ROC analizi" [--baslik "AUC karşılaştırması"]
   ```
   Çıkış kodlarını `karsilastirma` becerisindeki gibi ele al (0: `DOCX:`/`XLSX:` yollarını bildir; 1: `HATA:` göster, dosyalar silindi; 2: girdi hatası; 3: SPSS Python yok).
6. Dosyaları hatırlat: `spss_cikti.spv` (SPSS Viewer; "belirteç – KOPYA_n" satırları DeLong standart hatası için kullanılan teknik adımdır), `tablo.md`, `roc.json` (ham GA, Holm düzeltmeli p ve doğrulama kaydı), `r_*.xml` (SPSS ham çıktısı), adım 5 başarılıysa `tablo.docx` ve `tablo.xlsx`.
7. Şekil: ROC eğrisi için `/biyoistatistik:grafik <ad> roc/<klasör>` (her belirteç kendi tam verisiyle, Youden noktası işaretli). Kullanıcı isterse çalıştır.
8. Sonraki adım: Bulgular metni için `/biyoistatistik:tablo-yorumla <ad> roc/<klasör>`. Kullanıcı isterse çalıştır; kendiliğinden başlatma.

## Son adım: sonuç klasörü
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. ROC tabloları `10_roc_<klasör>` adıyla gelir.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık); kullanıcı dosyayı kapatınca yeniden çalıştır.

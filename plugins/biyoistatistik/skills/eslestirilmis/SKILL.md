---
name: eslestirilmis
description: Biyoistatistik akışının analiz adımı (tekrarlı ölçüm). veri-temizle ile üretilen temiz.sav üzerinde aynı hastalarda iki ya da daha fazla zaman noktasını karşılaştırır. İki zamanda sayısal değişkenlerde eşleştirilmiş t ya da Wilcoxon işaretli sıralar testi (tam veri n<10 ise doğrudan Wilcoxon, aksi halde farkların Shapiro-Wilk sonucuna göre), kategoriklerde McNemar (2×2, kesin binom) ya da McNemar-Bowker; üç ve daha fazla zamanda tekrarlı ölçümler ANOVA (Mauchly, ihlalde Greenhouse-Geisser; ikili karşılaştırma Bonferroni) ya da Friedman (Dunn-Bonferroni), ikili kategoriklerde Cochran Q uygular. Veri geniş (her zaman ayrı sütun) ya da uzun (her hasta-zaman bir satır) biçimde olabilir. Sayılar SPSS çıktısından alınır; istenirse (--dogrula) her sayı Python'da bağımsız hesaplanıp SPSS'le karşılaştırılır ve tek uyumsuzlukta sonuç verilmez.
argument-hint: "[veri-adi]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Eşleştirilmiş (tekrarlı ölçüm) karşılaştırma

Argümanlar: $ARGUMENTS (ilk kelime veri adı)

## Kesin kurallar
- Sayıları yalnızca betiğin ürettiği `tablo.md` dosyasından aktar. Kendin hesaplama, yuvarlama ya da ondalık değiştirme.
- Test seçimini betik sabit kuralla yapar ve araştırmacı notunda gerekçesini yazar. Başka bir test önerme, seçilen testi değiştirme.
- Hangi sütunların aynı ölçümün farklı zamanları olduğunu tahminle belirleme. Adlara bakıp öneri yapabilirsin (ör. `HbA1c_0` ve `HbA1c_6`), ama araştırmacı onaylamadan betiği çalıştırma.
- Tablodaki sayılar SPSS çıktısından gelir. Kullanıcı bağımsız Python kontrolü isterse komutun sonuna `--dogrula` ekle; istenmeden ekleme. Varsayılan kipte betik `dogrulama: kapali` yazar; bunu doğrulama yapılmış gibi sunma.
- Doğrulama başarısız olursa (çıkış kodu 1) sonuç verilmez. Uyumsuzlukları olduğu gibi göster, tabloyu elle tamamlamaya çalışma.
- p değerlerinden klinik hüküm çıkarma. İstenirse yalnızca hangi satırlarda p<0.05 olduğunu belirt.
- Word ve Excel dosyalarını yalnızca `tablo_hazirla.py` ile üret.
- `temiz.sav`, `plan.json` ve betikleri değiştirme. Kimlik bilgilerini sohbete yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Gerekli dosyalar:
   - `analiz/<ad>/_calisma/temiz/temiz.sav` (SPSS) ya da `temiz.csv` (jamovi motoru): hangisi varsa komutta o yazılır. İkisi de yoksa önce `/biyoistatistik:veri-temizle` çalıştırılmalı. Bunu söyle ve dur.
   - jamovi motorunda değerler jamovi'den (jmv ttestPS, anovaRM, anovaRMNP; kategorikte R) alınır; Python'la bağımsız kontrol SPSS'teki gibi yalnız kullanıcı isterse yapılır (`--dogrula`). Test seçimi aynıdır. Farklar (tablo notunda yazar): çeyreklik R type 7; Wilcoxon p jamovi kuralıyla (sıfır ya da eşit fark yoksa ve n<50 ise kesin); Wilcoxon etkisi r_rb (sıra-çift serisel korelasyon), Hedges g yok; Friedman sonrası ikili karşılaştırma Durbin-Conover (Bonferroni düzeltmeli; Dunn'dan daha çok çifti anlamlı bulabilir); Cochran Q sonrası ikili karşılaştırma kesin McNemar (Bonferroni).
   - `analiz/<ad>/_calisma/kontrol/plan.json`: yoksa önce `/biyoistatistik:veri-kontrol`. Bunu söyle ve dur.
2. Veri biçimini belirle:
   - `plan.json` içinde `zaman_sutunu` doluysa veri uzun biçimdedir (her hasta-zaman bir satır). Zaman değişkeni odur.
   - Değilse geniş biçimdir (her zaman ayrı sütun). Yine de kimlik tekrar ediyorsa (veri-kontrol'de tekrar eden hasta numaraları) araştırmacıya verinin uzun biçimde olup olmadığını sor; uzunsa önce veri-kontrol `--zaman` ile yeniden yapılmalı. Bunu söyle ve dur.
3. Ölçümleri araştırmacıyla netleştir:
   - Geniş biçim: `plan.json` içindeki sayısal ve kategorik değişkenleri (`spss_ad`, `baslik`) listele. Aynı ölçümün zamanlarını araştırmacıya sor ya da adlardan bir eşleştirme öner ve onaylat. Her ölçüm `once:sonra` (üç zaman için `z1:z2:z3`) biçiminde, sıra zaman sırasıdır. Bir çalıştırmadaki tüm ölçümlerin zaman sayısı aynı olmalı; farklıysa ayrı çalıştır (ayrı klasör).
   - Uzun biçim: hangi değişkenlerin karşılaştırılacağını sor (`spss_ad`, virgülle). Zaman sırasını araştırmacıya sor: zaman değişkeninin düzeylerini (veri-kontrol çıktısındaki etiketler) listele ve hangisinin önce geldiğini onaylat. Kod sırası zaman sırası değildir (metin zaman sütunu temizlikte ilk görülme sırasıyla kodlanır). `--zamanlar` uzun biçimde zorunludur ve etiketlerin kendisini kronolojik sırayla içerir; düzeyleri bilmiyorsan betiği `--zamanlar` olmadan çalıştır, çıkış 2 mesajı düzeyleri (kod=etiket) listeler. Sırayı tahminle verme.
   - Geniş biçimde zaman adlarını araştırmacıya sor (ör. `Başlangıç,6. ay`); tablo başlığına bunlar yazılır. Sorulmazsa betik sütun başlıklarından türetir.
4. Çıktı klasörü: `analiz/<ad>/_calisma/eslestirilmis/<klasör>`. Klasör adı kısa ve açıklayıcı olsun (ör. `bas_6ay`, `uc_vizit`); aynı klasör varsa üzerine yazılacağını söyle.
   - Geniş biçim:
     ```bash
     "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/eslestirilmis.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" "<cikti klasoru>" --olcumler "<a_0:a_6,b_0:b_6>" --zamanlar "<Zaman 1,Zaman 2>"
     ```
   - Uzun biçim:
     ```bash
     "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/eslestirilmis.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" "<cikti klasoru>" --uzun <zaman_degiskeni> --degiskenler <a,b> --zamanlar "<etiket 1,etiket 2,...>"
     ```
     Betik `zaman sirasi (arastirmaci): ...` satırını yazar; bunu araştırmacıya göster.
   - Çıkış `0`: Adım 5.
   - Çıkış `1`: Uyumsuzluk var, `tablo.md` yazılmadı. `OK` dışındaki satırları ve `dogrulama:` satırını olduğu gibi göster, dur.
   - Çıkış `2`: `DURDURULDU:` mesajını olduğu gibi göster ve dur. Olası nedenler: ölçümlerin zaman sayısı farklı; bir ölçümde sayısal ve kategorik karışık; zamanlardaki kategori etiketleri uyuşmuyor (kodlama `veri-temizle` ile düzeltilmeli); uzun biçimde aynı hasta-zaman için birden fazla satır (veri-kontrol ile düzeltilmeli); uzun biçimde `--zamanlar` yok ya da etiketlerle uyuşmuyor (mesajdaki düzeyleri göster, sırayı araştırmacıya sor); değişken metin olarak kayıtlı.
   - Çıkış `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir. Dur.
5. Sonucu göster:
   - `tablo.md` içindeki tablo ve dipnotlar, değiştirmeden.
   - Araştırmacı notundaki eksik veri satırları (her ölçümde tüm zamanlarda verisi tam olan hastalar analiz edilir; dışlanan sayısı yazılıdır) ve atlanan ölçümler.
   - Test adı p hücresindeki dipnot harfinin açıklamasında, seçim gerekçesi ve Holm sonucu araştırmacı notunda yazılıdır. Tablodaki p değerleri düzeltilmemiştir; Holm sonrasında anlamlılığını yitirenleri nottan olduğu gibi aktar.
   - İki zamanda fark yönü sonraki − önceki zamandır (tablo altındaki `Fark:` satırı).
6. Word ve Excel tablosu: `tablo.md` yazıldıysa aynı klasörde çalıştır.
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<cikti klasoru>/tablo.md" --cikti "<cikti klasoru>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --ad tablo --baslik "Eşleştirilmiş karşılaştırma"
   ```
   Çıkış kodlarını `karsilastirma` becerisindeki gibi ele al (0: `DOCX:`/`XLSX:` yollarını bildir; 1: `HATA:` göster, dosyalar silindi; 2: girdi hatası; 3: SPSS Python yok).
7. Dosyaları hatırlat: `spss_cikti.spv` (SPSS Viewer), `tablo.md`, `eslestirilmis.json` (tüm ara sonuçlar, Holm düzeltmeli p ve doğrulama kaydı), `e_*.xml` (SPSS ham çıktısı), adım 6 başarılıysa `tablo.docx` ve `tablo.xlsx`.
8. Sonraki adım: Bulgular metni için `/biyoistatistik:tablo-yorumla <ad> eslestirilmis/<klasör>`. Kullanıcı isterse çalıştır; kendiliğinden başlatma.
9. Şekil seçeneğini bir cümleyle hatırlat: sayısal ölçümler için önce-sonra grafiği (`/biyoistatistik:grafik <ad> profil eslestirilmis/<klasör>`), kategorik ölçümler için yüzde çubuk grafiği (`/biyoistatistik:grafik <ad> cubuk eslestirilmis/<klasör>`). Hangi ölçümün çizileceğini araştırmacı seçer.

## Son adım: sonuç klasörü
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. Eşleştirilmiş tablolar `09_eslestirilmis_<klasör>` adıyla gelir.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık); kullanıcı dosyayı kapatınca yeniden çalıştır.

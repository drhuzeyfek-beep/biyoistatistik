---
name: grafik
description: Biyoistatistik akışının şekil adımı. Doğrulanmış analiz kayıtlarından makaleye konabilecek şekil üretir - ROC eğrisi (roc analizinden), kutu grafiği (sayısal değişkenlerin gruplara göre dağılımı), Kaplan-Meier sağkalım eğrileri (sansür çentikleri ve risk altındaki hasta tablosuyla; sagkalim analizinden), OR ya da HR orman grafiği (lojistik regresyon ya da Cox modelinden), saçılım grafiği (korelasyon çiftleri), yüzde çubuk grafiği (karşılaştırma ya da eşleştirilmiş analizdeki kategorik değişkenler), önce-sonra grafiği (eşleştirilmiş analizdeki sayısal ölçümlerin zamana göre değişimi). Her şekil 600 dpi PNG ve TIFF, SVG ve başlığıyla açıklaması yazılmış Word dosyası olarak verilir. Şekildeki sayılar kaynak tabloyla denetlenir; şekil hiçbir istatistik hesaplamaz. Kutu grafiğindeki medyan ve çeyreklikler SPSS EXAMINE ile alınır.
argument-hint: "[veri-adi] [roc/<klasör> | kutu | km sagkalim/<klasör> | orman lojistik/<klasör> | orman sagkalim/<klasör> | sacilim korelasyon/<klasör> | cubuk karsilastirma/<grup> | cubuk eslestirilmis/<klasör> | profil eslestirilmis/<klasör>]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Şekiller

Argümanlar: $ARGUMENTS (ilk kelime veri adı, ikinci kelime şekil türü ya da kaynak klasör)

## Kesin kurallar
- Şekli yalnızca `sekil.py` (ROC, Kaplan-Meier, orman, saçılım, çubuk, önce-sonra) ya da `kutu.py` (kutu grafiği) üretir. Kendi çizim kodunu yazma, matplotlib gibi paket kurmaya çalışma.
- Şekildeki sayıları (AUC, medyan, HR, p) sohbette yeniden hesaplama ya da yuvarlama. Lejant ve açıklama betiğin yazdığı gibi kalır.
- `sekil.py` lejanttaki her sayıyı kaynak `tablo.md` içinde arar. Bulamazsa (çıkış 1) şekil yazılmaz: tablo ile kayıt farklıdır, analiz yeniden çalıştırılmalıdır. Şekli elle düzeltmeye çalışma.
- Kutu grafiği ortalamayı değil medyanı ve çeyreklikleri gösterir. Ortalama ± SS çubuk grafiği (dinamit grafik) önerme; dergilerin çoğu bunu istemez.
- Şekle p değeri, yıldız ya da "anlamlı" işareti ekleme. İki istisna betiğin kendisinin tablodan aldığı değerlerdir: Kaplan-Meier şeklindeki log-rank p değeri ve saçılım grafiğindeki korelasyon katsayısı ile p değeri.
- Saçılım grafiğine regresyon doğrusu ekleme önerme: eğim doğrulanmış hiçbir tabloda yoktur ve Spearman çiftinde yanıltıcıdır.
- Renk varsayılan olarak renk körlüğüne uygun palettir ve her seri ayrıca farklı çizgi deseniyle ayrılır. Dergi gri isterse `--gri` ekle.
- `temiz.sav`, `plan.json`, kayıt dosyaları (`roc.json`, `kutu.json`, `lojistik.json`, `sagkalim.json`, `cox.json`) ve betikleri değiştirme. Kimlik bilgilerini sohbete yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Şekil türü verilmemişse seçenekleri say ve sor:
   - **ROC eğrisi**: `analiz/<ad>/_calisma/roc/<klasör>/roc.json` gerekir (yoksa önce `/biyoistatistik:roc`).
   - **Kutu grafiği**: `temiz.sav` (SPSS) ya da `temiz.csv` (jamovi motoru; çeyreklikler R type 7, açıklamada yazar) ve `plan.json` gerekir; çizilecek sayısal değişkenler ve (isteğe bağlı) grup değişkeni araştırmacıdan alınır.
   - **Kaplan-Meier eğrileri**: `analiz/<ad>/_calisma/sagkalim/<klasör>/sagkalim.json` gerekir (yoksa önce `/biyoistatistik:sagkalim`).
   - **Saçılım grafiği**: `analiz/<ad>/_calisma/korelasyon/<klasör>/korelasyon.json` gerekir. Bu sürümden önce üretilmiş kayıtta hasta değerleri yoktur (çıkış 2, "yeniden calistirilmali"): önce `/biyoistatistik:korelasyon` yeniden çalıştırılmalı. Çizilecek çiftleri araştırmacı seçer.
   - **Yüzde çubuk grafiği**: `karsilastirma/<grup>` (iki ya da daha çok grup) ya da `eslestirilmis/<klasör>` klasöründeki `tablo.md` yeterlidir; n (%) değerleri tablodan olduğu gibi alınır.
   - **Önce-sonra grafiği**: `analiz/<ad>/_calisma/eslestirilmis/<klasör>/eslestirilmis.json` gerekir (yalnız sayısal ölçümler). Tek tek hastaların çizgileri (`--bireysel`) istenirse kayıt bu sürümle üretilmiş olmalı.
   - **Orman grafiği**: lojistik için `analiz/<ad>/_calisma/lojistik/<klasör>/lojistik.json` (OR), Cox için `analiz/<ad>/_calisma/sagkalim/<klasör>/cox.json` (HR) gerekir.
2. Ortak seçenekler (araştırmacıya sor, varsayılanı söyle):
   - Dil: Türkçe (varsayılan) ya da İngilizce makale için `--dil en` (eksen adları, lejant, açıklama ve ondalık nokta).
   - Ondalık: Türkçede varsayılan virgül; dergi nokta isterse `--ondalik nokta`.
   - Gri tonlu baskı: `--gri`. Word'deki şekil numarası: `--no <N>` (varsayılan 1; aynı makaledeki sırayı araştırmacı verir).
3. Komut:
   - ROC:
     ```bash
     "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sekil.py" roc "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/roc/<klasör>" [--dil en] [--ondalik nokta] [--gri] [--no N]
     ```
     Her eğri tablo 1'deki gibi o belirtecin tüm verisi olan hastalarla çizilir; dolu nokta Youden kesim noktasıdır. `roc.json` eski bir sürümle üretilmişse (çıkış 2, "yeniden calistirilmali") önce `/biyoistatistik:roc` yeniden çalıştırılmalı.
   - Kutu grafiği (çıktı klasörü kısa bir ad, ör. grup değişkeninin adı ya da `genel`):
     ```bash
     "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/kutu.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kutu/<klasör>" --degiskenler "<v1>,<v2>" [--grup <grup>] [--noktalar] [--dil en] [--ondalik nokta] [--gri]
     ```
     `--noktalar`: tek tek gözlemler de gri nokta olarak çizilir (küçük örneklemlerde dergilerin tercih ettiği görünüm). Bağımsız Python kontrolü istenirse `--dogrula` ekle; istenmeden ekleme.
   - Kaplan-Meier:
     ```bash
     "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sekil.py" km "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/sagkalim/<klasör>" [--zamanlar "0,12,24,36"] [--dil en] [--ondalik nokta] [--gri] [--no N]
     ```
     `--zamanlar`: x ekseninin işaretleri ve risk altındaki hasta tablosunun sütunları (verilmezse eksen kendiliğinden bölünür). Eğri, sağkalım tablosuyla aynı (SPSS ya da jamovi ile doğrulanmış) basamaklardır; dikey çentikler sansürlenmiş hastalardır. Gruplu analizde log-rank p değeri tablodan alınıp eğrinin sol altına yazılır.
   - Orman grafiği (lojistik: OR, sagkalim: Cox HR):
     ```bash
     "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sekil.py" orman "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/<lojistik|sagkalim>/<klasör>" [--dil en] [--gri] [--no N]
     ```
   - Saçılım (`--ciftler` verilmezse en çok 6 çiftin hepsi; ilk yazılan değişken x eksenine gider):
     ```bash
     "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sekil.py" sacilim "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/korelasyon/<klasör>" [--ciftler "yas-crp,yas-skor"] [--dil en] [--ondalik nokta] [--no N]
     ```
     Her nokta bir hastadır; yalnız iki değişkenin de dolu olduğu hastalar çizilir ve sayıları tablodaki n ile denetlenir. Katsayı (r ya da ρ) ve p tablodan alınıp şeklin üstüne yazılır.
   - Yüzde çubuk grafiği (`--degiskenler` verilmezse tablodaki tüm kategorik değişkenler; adlar tablodaki gibi yazılır):
     ```bash
     "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sekil.py" cubuk "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/<karsilastirma/<grup>|eslestirilmis/<klasör>>" [--degiskenler "cinsiyet,evre"] [--dil en] [--ondalik nokta] [--gri] [--no N]
     ```
     Her düzey için grupların (ya da zamanların) yüzdesi yan yana çubuktur; lejantta her grubun paydası (o değişkende verisi olan hasta sayısı) yazar. Yüzdeler tablodaki sayılarla tutarlı değilse şekil yazılmaz (çıkış 1).
   - Önce-sonra grafiği (`--degiskenler` verilmezse tüm sayısal ölçümler; adlar tablodaki gibi):
     ```bash
     "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sekil.py" profil "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/eslestirilmis/<klasör>" [--degiskenler "HbA1c"] [--bireysel] [--dil en] [--ondalik nokta] [--no N]
     ```
     Tabloda ortalama ± SS veren ölçümde (eşleştirilmiş t, tekrarlı ANOVA) dolu daire ortalama, dikey çizgi ± SS; medyan (Ç1–Ç3) veren ölçümde (Wilcoxon, Friedman) içi boş daire medyan, dikey çizgi Ç1–Ç3'tür. Değerler tablo satırıyla denetlenir. `--bireysel`: tek tek hastaların ölçümlerini birleştiren ince gri çizgiler (az sayıda hastada, örneğin 50'ye kadar, okunaklıdır; araştırmacıya sor).
4. Çıkış kodları:
   - `0`: `PNG:`, `TIFF:`, `SVG:`, `DOCX:` yollarını bildir ve `sekil_*.md` içindeki başlık ve açıklamayı olduğu gibi göster.
   - `1`: `UYUMSUZ:` satırını olduğu gibi göster ve dur (kutu grafiğinde `--dogrula` uyumsuzluğu, lejant ya da şekil sayısı tabloda yok, çizilen hasta sayısı tablodaki n ile uyuşmuyor).
   - `2`: `HATA:` ya da `DURDURULDU:` mesajını olduğu gibi göster (ör. kategorik değişken kutu grafiğine verildi, kayıt dosyası yok).
   - `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeni ayarlanmalı.
   - `4`: PNG çizilemedi (PowerShell/System.Drawing çalışmadı). `UYARI:` satırını göster; SVG yazılmıştır ve Word 2016 ve sonrasına doğrudan eklenebilir.
5. Dosyaları anlat: `.png` (600 dpi, Word ve sunum için), `.tif` (600 dpi LZW, dergi sistemine yüklemek için), `.svg` (vektör), `.docx` (Şekil N. başlık + şekil + açıklama; makaleye kopyalanabilir). Açıklama kısaltmaları ve şeklin nasıl okunacağını içerir; klinik yorum içermez.
6. Tablo belgesine ekleme: araştırmacıya "Şekli ilgili analizin tablo Word dosyasına (`tablo.docx`) da ekleyeyim mi? Tablo ve şekli tek dosyada bulursunuz." diye sor. Evet derse o analizin skill'inde kullanılan `tablo_hazirla.py` komutunu aynı `--baslik` ile yeniden çalıştır ve sonuna ekle:
   - Şekil tablonun klasöründeyse (çubuk, saçılım, önce-sonra, ROC, Kaplan-Meier, orman): `--sekiller` (klasördeki tüm şekiller, şekil numarası sırasıyla).
   - Kutu grafiği başka klasörde olduğundan: `--sekil "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kutu/<klasör>/sekil_kutu_<değişken>.png"` (her şekil için bir kez; araştırmacının istediği sırayla).
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<analiz klasörü>/tablo.md" --cikti "<analiz klasörü>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --ad tablo --baslik "<analiz skill'indeki başlık>" --sekiller [--sekil <png> ...]
   ```
   Şekiller tablolardan sonra, başlık ve açıklamasıyla gelir; Excel dosyasına eklenmez. Tablodan eski bir şekil (tablo şekilden sonra yeniden üretilmişse) eklenmez, çıkış 2 ile `HATA:` verir: önce şekli yeniden çiz. Tanımlayıcı istatistikler (`tanimlayici.md`) için bu adım yoktur.

## Son adım: sonuç klasörü
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
Şekiller ilgili analizin numarasıyla gelir (`04_karsilastirma_<grup>_sekil_cubuk_<değişken>.png`, `05_korelasyon_<klasör>_sekil_sacilim_<x>_<y>.png`, `09_eslestirilmis_<klasör>_sekil_profil_<ölçüm>.png`, `10_roc_<klasör>_sekil.png`, `11_kutu_<klasör>_sekil_<değişken>.png`, `12_sagkalim_<klasör>_sekil_km.png`). Kaynak tablodan eski şekiller alınmaz ve `UYARI:` ile bildirilir; şekli yeniden çiz.

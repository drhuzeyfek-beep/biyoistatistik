---
name: lojistik
description: Biyoistatistik akışının 3. adımı (analiz). veri-temizle ile üretilen temiz.sav üzerinde ikili lojistik regresyon (ENTER yöntemi) kurar. Bağımlı değişken tam olgularda tam olarak iki düzeyli olmalı; büyük kodlu düzey olay kabul edilir. Açıklayıcı değişkenleri araştırmacı seçer, betik otomatik değişken seçimi yapmaz. Kategorik açıklayıcılar en küçük kodlu düzey referans alınarak kukla değişkenlere çevrilir. Eksik veri liste bazında dışlanır. B, SH, Wald, p, OR (%95 GA), omnibus χ², −2LL, Cox & Snell ve Nagelkerke R², Hosmer-Lemeshow ve doğru sınıflama yüzdesi SPSS LOGISTIC REGRESSION çıktısından alınır; istenirse (--dogrula) her sayı Python'da (IRLS) bağımsız hesaplanıp SPSS'le karşılaştırılır ve tek uyumsuzlukta tablo yazılmaz.
argument-hint: "[veri-adi] [bagimli] [bagimsiz1,bagimsiz2,...]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Lojistik regresyon

Argümanlar: $ARGUMENTS (ilk kelime veri adı, ikinci kelime bağımlı değişken, üçüncü kelime virgülle ayrılmış açıklayıcı değişkenler)

## Kesin kurallar
- Sayıları yalnızca betiğin ürettiği `tablo.md` dosyasından aktar. Kendin hesaplama, yuvarlama ya da ondalık değiştirme.
- Model seçimini araştırma sorusu belirler. Değişken ekleme/çıkarma, adımsal seçim ya da etkileşim terimi önerme; kullanıcı istemedikçe modeli değiştirme.
- Tablodaki sayılar SPSS çıktısından gelir. Kullanıcı bağımsız Python kontrolü isterse ("doğrula", "Python ile kontrol et") komutun sonuna `--dogrula` ekle; istenmeden ekleme. Varsayılan kipte betik `dogrulama: kapali` yazar; bunu doğrulama yapılmış gibi sunma.
- Doğrulama başarısız olursa (çıkış 1) `tablo.md` yazılmamıştır. Uyumsuzlukları olduğu gibi göster, tabloyu elle tamamlamaya çalışma.
- Lojistik regresyondan neden-sonuç ya da klinik hüküm çıkarma. OR'yi "risk" olarak yorumlama; "güçlü/zayıf etki" gibi nitelendirme ekleme.
- Varsayım uyarılarını (değişken başına olay sayısı EPV<10, anlamlı Hosmer-Lemeshow, VIF>5) araştırmacı notundan olduğu gibi aktar; kendin yorum ekleme.
- Değişkenleri tahminle seçme. `hipotezler.md` varsa oradaki lojistik regresyon hipotezinin değişkenlerini öner, kullanıcıya onaylat.
- Word ve Excel dosyalarını yalnızca `tablo_hazirla.py` ile üret.
- `temiz.sav`, `plan.json` ve betikleri değiştirme. Kimlik bilgilerini sohbete yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Gerekli dosyalar:
   - `analiz/<ad>/_calisma/temiz/temiz.sav` (SPSS) ya da `temiz.csv` (jamovi motoru): hangisi varsa komutta o yazılır. İkisi de yoksa önce `/biyoistatistik:veri-temizle` çalıştırılmalı. Bunu söyle ve dur.
   - jamovi motorunda değerler jamovi'den (jmv logRegBin) alınır; Python'la bağımsız kontrol SPSS'teki gibi yalnız kullanıcı isterse yapılır (`--dogrula`). jamovi'de Hosmer-Lemeshow testi olmadığı için bu kipte verilmez; tablo notunda yazar, kullanıcıya söyle.
   - `analiz/<ad>/_calisma/kontrol/plan.json`: yoksa önce `/biyoistatistik:veri-kontrol` çalıştırılmalı. Bunu söyle ve dur.
2. Değişkenler:
   - Bağımlı değişken iki düzeyli olmalı (ör. var/yok). Sayısal sürekli bir sonuç için `/biyoistatistik:regresyon` kullanılır; bunu söyle ve sor.
   - Olay düzeyi büyük kodlu düzeydir, referans küçük kodlu düzeydir; kullanıcıya bildir.
   - Açıklayıcılar verilmediyse `plan.json` içindeki değişkenleri (`spss_ad`, `baslik`, `tip`) listele ve hangilerinin modele gireceğini sor. Otomatik seçim yapma.
   - Kategorik açıklayıcıların referans düzeyi en küçük koddur; kullanıcıya bunu bildir.
3. Çıktı klasörü: `analiz/<ad>/_calisma/lojistik/<bagimli>__<x1_x2_...>` (değişken adları alt çizgiyle). Çalıştır:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/lojistik.py" --veri "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --cikti "<cikti klasoru>" --bagimli <Y> --bagimsiz <x1,x2,...>
   ```
   Kullanıcı doğrulama istediyse komutun sonuna `--dogrula` ekle.
   - Çıkış `0`: Adım 4'e geç.
   - Çıkış `1` (yalnız `--dogrula` ile): Uyumsuzluk var, `tablo.md` yazılmadı. `UYUMSUZ` / `SPSS_YOK` / `PY_YOK` satırlarını ve `dogrulama:` satırını olduğu gibi göster, dur.
   - Çıkış `2`: `DURDURULDU:` mesajını olduğu gibi göster ve dur (veride olmayan ya da tekrarlanan değişken, iki düzeyli olmayan bağımlı, metin olarak kayıtlı değişken, tek düzeyli kategorik, sabit sütun, tam çoklu doğrusallık, tam/yarım ayrışma ya da yakınsamama, yetersiz olgu sayısı). Metin değişkende `veri-temizle` yeniden çalıştırılmalı; diğerlerinde modeli değiştirmek kullanıcının kararıdır.
   - Çıkış `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir.
4. Sonucu göster:
   - `tablo.md` içindeki tablo, model satırı, dipnotlar ve araştırmacı notu, değiştirmeden.
   - `dogrulama:` satırı (ve varsa `python_yedek:` satırı).
   - Dışlanan olgu sayısını ve varsayım uyarılarını ayrıca belirt; hüküm verme.
5. Word ve Excel tablosu (aynı çıktı klasöründe):
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<cikti klasoru>/tablo.md" --cikti "<cikti klasoru>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --ad tablo --baslik "İkili lojistik regresyon"
   ```
   - Çıkış `0`: `DOCX:` ve `XLSX:` yollarını bildir.
   - Çıkış `1`: Geri okuma uyuşmadı, dosyalar silindi. `HATA:` mesajını göster; `tablo.md` geçerlidir.
   - Çıkış `2`: Girdi hatası. `HATA:` mesajını olduğu gibi göster.
6. Dosyaları hatırlat: `tablo.md` (yayın tablosu), `lojistik.json` (katsayılar, model özeti, olay/referans düzeyleri ve doğrulama kaydı), `lojistik.xml` (SPSS ham çıktısı), adım 5 başarılıysa `tablo.docx` ve `tablo.xlsx`.
7. Bulgular metni için sonraki adım: `/biyoistatistik:tablo-yorumla <ad> lojistik/<klasör>`. Metni burada kendin yazma.

## Son adım: sonuç klasörü
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. Lojistik regresyon dosyaları `sonuc/` içinde `07_lojistik_<klasör>` adıyla yer alır.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık); kullanıcı dosyayı kapatınca yeniden çalıştır.

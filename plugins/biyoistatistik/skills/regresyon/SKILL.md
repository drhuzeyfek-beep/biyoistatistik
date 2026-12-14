---
name: regresyon
description: Biyoistatistik akışının 3. adımı (analiz). veri-temizle ile üretilen temiz.sav üzerinde çoklu doğrusal regresyon (OLS, ENTER yöntemi) kurar. Bağımlı değişken sayısal olmalı; açıklayıcı değişkenleri araştırmacı seçer, betik otomatik değişken seçimi yapmaz. Kategorik açıklayıcılar en küçük kodlu düzey referans alınarak kukla değişkenlere çevrilir. Eksik veri liste bazında dışlanır. Sayılar SPSS REGRESSION çıktısından alınır; istenirse (--dogrula) her sayı Python'da bağımsız hesaplanıp SPSS'le karşılaştırılır ve tek uyumsuzlukta tablo yazılmaz.
argument-hint: "[veri-adi] [bagimli] [bagimsiz1,bagimsiz2,...]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Regresyon

Argümanlar: $ARGUMENTS (ilk kelime veri adı, ikinci kelime bağımlı değişken, üçüncü kelime virgülle ayrılmış açıklayıcı değişkenler)

## Kesin kurallar
- Sayıları yalnızca betiğin ürettiği `tablo.md` dosyasından aktar. Kendin hesaplama, yuvarlama ya da ondalık değiştirme.
- Model seçimini araştırma sorusu belirler. Değişken ekleme/çıkarma, adımsal seçim ya da etkileşim terimi önerme; kullanıcı istemedikçe modeli değiştirme.
- Tablodaki sayılar SPSS çıktısından gelir. Kullanıcı bağımsız Python kontrolü isterse ("doğrula", "Python ile kontrol et") komutun sonuna `--dogrula` ekle; istenmeden ekleme. Varsayılan kipte betik `dogrulama: kapali` yazar; bunu doğrulama yapılmış gibi sunma.
- Doğrulama başarısız olursa (çıkış 1) `tablo.md` yazılmamıştır. Uyumsuzlukları olduğu gibi göster, tabloyu elle tamamlamaya çalışma.
- Regresyondan neden-sonuç ya da klinik hüküm çıkarma. "Güçlü/zayıf etki" gibi nitelendirme ekleme; istenirse yalnızca hangi katsayılarda p<0,05 olduğunu belirt.
- Varsayım uyarılarını (artıkların normalliği, Durbin-Watson, VIF>5, parametre başına 10'dan az olgu) araştırmacı notundan olduğu gibi aktar; kendin yorum ekleme.
- Değişkenleri tahminle seçme. `hipotezler.md` varsa oradaki regresyon hipotezinin değişkenlerini öner, kullanıcıya onaylat.
- Word ve Excel dosyalarını yalnızca `tablo_hazirla.py` ile üret.
- `temiz.sav`, `plan.json` ve betikleri değiştirme. Kimlik bilgilerini sohbete yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Gerekli dosyalar:
   - `analiz/<ad>/_calisma/temiz/temiz.sav` (SPSS) ya da `temiz.csv` (jamovi motoru): hangisi varsa komutta o yazılır. İkisi de yoksa önce `/biyoistatistik:veri-temizle` çalıştırılmalı. Bunu söyle ve dur.
   - jamovi motorunda değerler jamovi'den (jmv linReg) alınır; Python'la bağımsız kontrol SPSS'teki gibi yalnız kullanıcı isterse yapılır (`--dogrula`); tablo SPSS kipiyle aynıdır.
   - `analiz/<ad>/_calisma/kontrol/plan.json`: yoksa önce `/biyoistatistik:veri-kontrol` çalıştırılmalı. Bunu söyle ve dur.
2. Değişkenler:
   - Bağımlı değişken `plan.json` içinde `tip: sayisal` olmalı; değilse bunu söyle ve sor (ikili sonuç için doğrusal regresyon uygun değildir; `/biyoistatistik:lojistik` kullanılır).
   - Açıklayıcılar verilmediyse `plan.json` içindeki değişkenleri (`spss_ad`, `baslik`, `tip`) listele ve hangilerinin modele gireceğini sor. Otomatik seçim yapma.
   - Kategorik açıklayıcıların referans düzeyi en küçük koddur; kullanıcıya bunu bildir.
3. Çıktı klasörü: `analiz/<ad>/_calisma/regresyon/<bagimli>__<x1_x2_...>` (değişken adları alt çizgiyle). Çalıştır:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/regresyon.py" --veri "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --cikti "<cikti klasoru>" --bagimli <Y> --bagimsiz <x1,x2,...>
   ```
   Kullanıcı doğrulama istediyse komutun sonuna `--dogrula` ekle.
   - Çıkış `0`: Adım 4'e geç.
   - Çıkış `1` (yalnız `--dogrula` ile): Uyumsuzluk var, `tablo.md` yazılmadı. `UYUMSUZ` / `SPSS_YOK` / `PY_YOK` satırlarını ve `dogrulama:` satırını olduğu gibi göster, dur.
   - Çıkış `2`: `DURDURULDU:` mesajını olduğu gibi göster ve dur (veride olmayan ya da tekrarlanan değişken, sayısal olmayan bağımlı, metin olarak kayıtlı değişken, tek düzeyli kategorik, sabit sütun, tam/aşırı çoklu doğrusallık, yetersiz olgu sayısı). Metin değişkende `veri-temizle` yeniden çalıştırılmalı; diğerlerinde modeli değiştirmek kullanıcının kararıdır.
   - Çıkış `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir.
4. Sonucu göster:
   - `tablo.md` içindeki tablo, model satırı, dipnotlar ve araştırmacı notu, değiştirmeden.
   - `dogrulama:` satırı (ve varsa `python_yedek:` satırı).
   - Dışlanan olgu sayısını ve varsayım uyarılarını ayrıca belirt; hüküm verme.
5. Word ve Excel tablosu (aynı çıktı klasöründe):
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<cikti klasoru>/tablo.md" --cikti "<cikti klasoru>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --ad tablo --baslik "Çoklu doğrusal regresyon"
   ```
   - Çıkış `0`: `DOCX:` ve `XLSX:` yollarını bildir.
   - Çıkış `1`: Geri okuma uyuşmadı, dosyalar silindi. `HATA:` mesajını göster; `tablo.md` geçerlidir.
   - Çıkış `2`: Girdi hatası. `HATA:` mesajını olduğu gibi göster.
6. Dosyaları hatırlat: `tablo.md` (yayın tablosu), `regresyon.json` (katsayılar, model özeti, referans düzeyler ve doğrulama kaydı), `regresyon.xml` / `artik_normallik.xml` (SPSS ham çıktısı), `spss_cikti.spv` (SPSS Viewer), adım 5 başarılıysa `tablo.docx` ve `tablo.xlsx`.
7. Bulgular metni için sonraki adım: `/biyoistatistik:tablo-yorumla <ad> regresyon/<klasör>`. Metni burada kendin yazma.

## Son adım: sonuç klasörü
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. Regresyon dosyaları `sonuc/` içinde `06_regresyon_<klasör>` adıyla yer alır.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık); kullanıcı dosyayı kapatınca yeniden çalıştır.

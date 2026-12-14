---
name: korelasyon
description: Biyoistatistik akışının 3. adımı (analiz). veri-temizle ile üretilen temiz.sav üzerinde sayısal değişken çiftleri arasındaki korelasyonu hesaplar. Her çift için sabit kural — çiftte en az 10 olgu varsa ve iki değişken de Shapiro-Wilk p≥0,05 ise Pearson, aksi halde Spearman. Eksik veri çift bazında dışlanır; çoklu karşılaştırma için Holm sonucu araştırmacı notunda verilir. Sayılar SPSS CORRELATIONS / NONPAR CORR çıktısından alınır; istenirse (--dogrula) her sayı Python'da bağımsız hesaplanıp SPSS'le karşılaştırılır ve tek uyumsuzlukta tablo yazılmaz.
argument-hint: "[veri-adi] [degisken1,degisken2,...]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Korelasyon

Argümanlar: $ARGUMENTS (ilk kelime veri adı, ikinci kelime varsa virgülle ayrılmış değişken listesi)

## Kesin kurallar
- Sayıları yalnızca betiğin ürettiği `tablo.md` dosyasından aktar. Kendin hesaplama, yuvarlama ya da ondalık değiştirme.
- Pearson/Spearman seçimini betik sabit kuralla yapar ve gerekçesini araştırmacı notuna yazar. Başka bir katsayı önerme, seçimi değiştirme.
- Tablodaki sayılar SPSS çıktısından gelir. Kullanıcı bağımsız Python kontrolü isterse ("doğrula", "Python ile kontrol et") komutun sonuna `--dogrula` ekle; istenmeden ekleme. Varsayılan kipte betik `dogrulama: kapali` yazar; bunu doğrulama yapılmış gibi sunma.
- Doğrulama başarısız olursa (çıkış 1) tablo yazılmamıştır. Uyumsuzlukları olduğu gibi göster, tabloyu elle tamamlamaya çalışma.
- Korelasyondan neden-sonuç ya da klinik hüküm çıkarma. "Güçlü/zayıf ilişki" gibi nitelendirme ekleme; istenirse yalnızca hangi çiftlerde p<0,05 olduğunu belirt.
- Değişkenleri tahminle seçme. `hipotezler.md` varsa oradaki korelasyon hipotezinin değişkenlerini öner, kullanıcıya onaylat.
- Word ve Excel dosyalarını yalnızca `tablo_hazirla.py` ile üret.
- `temiz.sav`, `plan.json` ve betikleri değiştirme. Kimlik bilgilerini sohbete yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Gerekli dosyalar:
   - `analiz/<ad>/_calisma/temiz/temiz.sav` (SPSS) ya da `temiz.csv` (jamovi motoru): hangisi varsa komutta o yazılır. İkisi de yoksa önce `/biyoistatistik:veri-temizle` çalıştırılmalı. Bunu söyle ve dur.
   - jamovi motorunda değerler jamovi'den alınır; Python'la bağımsız kontrol SPSS'teki gibi yalnız kullanıcı isterse yapılır (`--dogrula`). Test seçimi aynıdır; Spearman p jamovi kuralıyladır (bağlı değer yoksa kesin dağılım, varsa t yaklaşımı), küçük örneklemde SPSS'ten farklı olabilir; tablo notunda yazar.
   - `analiz/<ad>/_calisma/kontrol/plan.json`: yoksa önce `/biyoistatistik:veri-kontrol` çalıştırılmalı. Bunu söyle ve dur.
2. Değişkenler:
   - Liste verildiyse `plan.json` içinde her birinin `tip` alanı `sayisal` olmalı; değilse bunu söyle ve sor.
   - Verilmediyse `plan.json` içindeki sayısal değişkenleri (`spss_ad` ve `baslik`) listele; hepsinin mi, yoksa bir alt kümenin mi kullanılacağını sor.
3. Çıktı klasörü: tüm sayısal değişkenler kullanılıyorsa `analiz/<ad>/_calisma/korelasyon/tum`, liste verildiyse `analiz/<ad>/_calisma/korelasyon/<v1_v2_...>` (değişken adları alt çizgiyle). Çalıştır (liste yoksa `--degiskenler` verme):
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/korelasyon.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" "<cikti klasoru>" [--degiskenler v1,v2,v3]
   ```
   - Çıkış `0`: Adım 4'e geç.
   - Çıkış `1`: Uyumsuzluk var, `tablo.md` yazılmadı. `UYUMSUZ` / `SPSS_YOK` / `PY_YOK` satırlarını ve `dogrulama:` satırını olduğu gibi göster, dur.
   - Çıkış `2`: `DURDURULDU:` mesajını olduğu gibi göster ve dur (veride olmayan değişken, ikiden az sayısal değişken, metin olarak kayıtlı değişken; sonuncusunda `veri-temizle` yeniden çalıştırılmalı).
   - Çıkış `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir.
4. Sonucu göster:
   - `tablo.md` içindeki araştırmacı notu, tablo ve dipnotlar, değiştirmeden.
   - `Not:` satırları (planda kategorik olarak işaretli değişkenler).
   - Doğrulama satırı.
   - "–" ile gösterilen (hesaplanamayan) çiftleri ve n<10 olduğu için Spearman kullanılan çiftleri ayrıca belirt; hüküm verme.
5. Word ve Excel tablosu (aynı çıktı klasöründe):
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<cikti klasoru>/tablo.md" --cikti "<cikti klasoru>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --ad tablo --baslik "Korelasyon"
   ```
   - Çıkış `0`: `DOCX:` ve `XLSX:` yollarını bildir.
   - Çıkış `1`: Geri okuma uyuşmadı, dosyalar silindi. `HATA:` mesajını göster; `tablo.md` geçerlidir.
   - Çıkış `2`: Girdi hatası. `HATA:` mesajını olduğu gibi göster.
6. Dosyaları hatırlat: `tablo.md` (yayın tablosu), `korelasyon.json` (her çiftin testi, r, p, Holm p ve doğrulama kaydı), `normallik.xml` / `pearson.xml` / `spearman.xml` (SPSS ham çıktısı), `spss_cikti.spv` (SPSS Viewer), adım 5 başarılıysa `tablo.docx` ve `tablo.xlsx`.
7. Sonraki adım: Bulgular metni için `/biyoistatistik:tablo-yorumla <ad> korelasyon/<klasör>`. Kullanıcı isterse çalıştır; kendiliğinden başlatma.
8. Şekil seçeneğini bir cümleyle hatırlat: saçılım grafiği (`/biyoistatistik:grafik <ad> sacilim korelasyon/<klasör>`). Hangi çiftin çizileceğini araştırmacı seçer; "anlamlı çıkanları çizelim" gibi bir öneri yapma.

## Son adım: sonuç klasörü
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. Korelasyon dosyaları `sonuc/` içinde `05_korelasyon_<klasör>` adıyla yer alır.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık); kullanıcı dosyayı kapatınca yeniden çalıştır.

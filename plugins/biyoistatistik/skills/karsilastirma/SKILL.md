---
name: karsilastirma
description: Biyoistatistik akışının 3. adımı (analiz). veri-temizle ile üretilen temiz.sav üzerinde bir grup değişkenine göre karşılaştırma yapar. İki grup için sayısal değişkenlerde Student/Welch t ya da Mann-Whitney U (grup başına n<10 ise doğrudan Mann-Whitney U, aksi halde Shapiro-Wilk ve Levene'e göre sabit kuralla; üç ve daha fazla grupta n<10 ise doğrudan Kruskal-Wallis), kategoriklerde Pearson ki-kare, Fisher ya da Fisher-Freeman-Halton uygular; etki büyüklükleri ve %95 GA ile yayın tablosu üretir. Üç ve daha fazla grup için ANOVA, Welch, Brown-Forsythe, Levene, Tukey HSD, Games-Howell, Kruskal-Wallis, Dunn-Bonferroni ve R×C ki-kare uygular. Sayılar SPSS çıktısından alınır; istenirse (--dogrula) her sayı Python'da bağımsız hesaplanıp SPSS'le karşılaştırılır ve tek uyumsuzlukta sonuç verilmez.
argument-hint: "[veri-adi] [grup-degiskeni]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Grup karşılaştırması

Argümanlar: $ARGUMENTS (ilk kelime veri adı, ikinci kelime grup değişkeni)

## Kesin kurallar
- Sayıları yalnızca betiğin ürettiği `tablo.md` dosyasından aktar (iki grup ve çok grup için aynı). Kendin hesaplama, yuvarlama ya da ondalık değiştirme.
- Test seçimini betik sabit kuralla yapar ve dipnotta gerekçesini yazar. Başka bir test önerme, seçilen testi değiştirme, "aslında şu test daha uygun" deme.
- Tablodaki sayılar SPSS çıktısından gelir. Kullanıcı bağımsız Python kontrolü isterse ("doğrula", "Python ile kontrol et") adım 3 ve 4'teki analiz komutlarının sonuna `--dogrula` ekle; istenmeden ekleme. Varsayılan kipte betik `dogrulama: kapali` yazar; bunu doğrulama yapılmış gibi sunma.
- Doğrulama başarısız olursa (çıkış kodu 1, yalnızca `--dogrula` ile) sonuç verilmez. Uyumsuzlukları olduğu gibi göster, "küçük fark" diye geçiştirme, tabloyu elle tamamlamaya çalışma.
- p değerlerinden klinik hüküm çıkarma, "anlamlı fark var, demek ki ..." gibi yorum ekleme. İstenirse yalnızca hangi satırlarda p<0.05 olduğunu belirt.
- Grup değişkenini tahminle seçme. Grup verilmediyse sor.
- Word ve Excel dosyalarını yalnızca `tablo_hazirla.py` ile üret. Ondalık virgülü ve `%` yerini betik ayarlar; sohbette gösterdiğin tablo `tablo.md`'deki gibi kalır.
- `temiz.sav`, `plan.json` ve betikleri değiştirme.
- Kimlik bilgilerini (ad, TC, telefon) sohbete yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Gerekli dosyalar:
   - `analiz/<ad>/_calisma/temiz/temiz.sav` (SPSS) ya da `temiz.csv` (jamovi motoru): hangisi varsa aşağıdaki komutlarda o yazılır. İkisi de yoksa önce `/biyoistatistik:veri-temizle` çalıştırılmalı. Bunu söyle ve dur.
   - jamovi motorunda (`temiz.csv`) iki grup ve çok grup karşılaştırması var. Değerler jamovi'den alınır; Python'la bağımsız kontrol SPSS'teki gibi yalnız kullanıcı isterse yapılır (`--dogrula`); çeyreklik tanımı (R type 7), iki grupta Mann-Whitney p ve etki büyüklüğü (r_rb) jamovi kuralıyladır, tablo notunda yazar. Çok grupta test seçimi ve ikili karşılaştırmalar (Tukey HSD, Games-Howell, Dunn-Bonferroni) SPSS kipiyle aynıdır; jamovi'de Brown-Forsythe yoktur (tabloda zaten kullanılmaz).
   - `analiz/<ad>/_calisma/kontrol/plan.json`: yoksa önce `/biyoistatistik:veri-kontrol` çalıştırılmalı. Bunu söyle ve dur.
2. Grup değişkeni:
   - Verildiyse `plan.json` içinde `tip` alanı `kategorik` olmalı. Değilse bunu söyle ve dur.
   - Verilmediyse `plan.json` içindeki kategorik değişkenleri (`spss_ad` ve `baslik`) listele ve hangisine göre karşılaştırılacağını sor.
3. Çıktı klasörü: `analiz/<ad>/_calisma/karsilastirma/<grup>`. Önce iki grup betiğini çalıştır:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/karsilastirma.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" "<cikti klasoru>" <grup>
   ```
   - Çıkış `0`: İki grup. Adım 5'e geç.
   - Çıkış `1`: Uyumsuzluk var, `tablo.md` yazılmadı. `OK` dışındaki satırları ve `dogrulama:` satırını olduğu gibi göster, dur.
   - Çıkış `4` ve mesaj `YONLENDIR: ...`: Grup üç ya da daha fazla düzeyli. Betik düzey sayısına analizden önce bakar ve hiçbir dosya yazmaz. Adım 4'e geç.
   - Çıkış `2`: `DURDURULDU:` mesajını olduğu gibi göster ve dur (grup tek düzeyli, `plan.json`'da kategorik değil, veride yok ya da değişkenler metin olarak kayıtlı; sonuncusunda `veri-temizle` yeniden çalıştırılmalı; jamovi motoru kurulu değil ya da çalışmadı). Bu durumda çok grup betiğine geçme.
   - Çıkış `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir. Dur.
4. Çok grup betiğini aynı çıktı klasörüyle çalıştır. `--say` için `plan.json`'daki `tip: sayisal`, `--kat` için `tip: kategorik` değişkenlerin `spss_ad` değerlerini virgülle (boşluksuz) yaz; grup değişkenini ve `kimlik` tipli değişkenleri listeye koyma. Liste boşsa seçeneği boş değerle ver (`--say ""` ya da `--kat ""`). Seçeneği hiç vermezsen betik değişkenleri ölçüm düzeyine göre kendisi seçer ve sonuç `plan.json` ile uyuşmaz.
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/cok_grup.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/temiz/temiz.sav|temiz.csv" "<cikti klasoru>" <grup> --say <v1,v2> --kat <v3,v4>
   ```
   - Çıkış `0`: Adım 6'ya geç. Ancak tüm değişkenler `## NOT ... atlandi` ile atlandıysa ve tablo yoksa grubun üçten az düzeyi vardır. Bunu söyle ve dur.
   - Çıkış `1`: `## FARK`, `## EKSIK`, `## PY_YOK` satırlarını ve `## OZET` satırını olduğu gibi göster. Tabloları gösterme, dur.
   - Çıkış `2`: `DURDURULDU:` mesajını olduğu gibi göster, dur.
   - Çıkış `3`: Adım 3'teki gibi.
5. İki grup sonucunu göster:
   - `tablo.md` içindeki tablo ve dipnotlar, değiştirmeden.
   - Betiğin bastığı `... atlandi` satırları (grup başına 2'den az gözlem olan değişkenler).
   - Doğrulama satırı: kaç değerin karşılaştırıldığı.
6. Çok grup sonucunu göster:
   - `tablo.md` içindeki tablo ve dipnotlar, değiştirmeden. Betiğin ayrıca bastığı doğrulama tablolarını (`SPSS kontrol` sütunlu) tekrar etme.
   - `## NOT` satırları (atlanan değişkenler, n<2 olan gruplar, SPSS hataları).
   - `## OZET` satırı.
   - Test adı, değer türü ve ikili karşılaştırma yöntemi (Tukey HSD / Games-Howell / Dunn-Bonferroni) p hücresindeki dipnot harfinin (ᵃ, ᵇ, …) tablo altındaki açıklamasında; test seçim gerekçesi ve Holm düzeltmesinin sonucu araştırmacı notunda yazılıdır. Açıklarken yeni kural ekleme; tablodaki p değerleri düzeltilmemiştir — Holm sonrasında anlamlılığını yitiren değişkenleri nottan olduğu gibi aktar.
7. Word ve Excel tablosu: Adım 5 ya da 6'ya ulaşıldıysa (doğrulama geçti, `tablo.md` yazıldı) aynı çıktı klasöründe çalıştır. `<grup başlığı>`, `plan.json` içinde grup değişkeninin `baslik` değeridir.
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<cikti klasoru>/tablo.md" --cikti "<cikti klasoru>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --ad tablo --baslik "Karşılaştırma: <grup başlığı>"
   ```
   Betik sayı hesaplamaz ve yuvarlamaz. Yalnızca ondalık noktayı virgüle çevirir, `%` işaretini sayının önüne alır, `spss_ad` adlarını `plan.json`'daki başlıklarla değiştirir ve yazdığı dosyaları geri okuyup karşılaştırır.
   - Çıkış `0`: `DOCX:` ve `XLSX:` yollarını ve `UYARI:` satırlarını (etiketi bulunamayan adlar) olduğu gibi bildir.
   - Çıkış `1`: Geri okunan dosya beklenen metinle uyuşmadı, dosyalar silindi. `HATA:` mesajını olduğu gibi göster. `tablo.md` geçerliliğini korur; Word/Excel dosyasını başka yolla üretmeye ya da elle düzeltmeye çalışma.
   - Çıkış `2`: Girdi hatası (örn. kaynakta zaten virgüllü sayı var, tablo bulunamadı). `HATA:` mesajını olduğu gibi göster; betiği başka seçeneklerle zorlamaya çalışma.
   - Çıkış `3`: SPSS Python bulunamadı.
8. Dosyaları hatırlat:
   - `spss_cikti.spv`: SPSS Viewer dosyası. SPSS'te çift tıklanınca açılır; analizdeki tüm SPSS tabloları, uyarıları ve komut kaydı içindedir. Doğrulama başarısız olsa da yazılır, `DURDURULDU` durumunda yazılmaz.
   - İki grup: `tablo.md` (yayın tablosu), `karsilastirma.json` (tüm ara sonuçlar ve doğrulama kaydı), `k_*.xml` (SPSS ham çıktısı).
   - Çok grup: `tablo.md` (yayın tablosu), `sonuc.json` (tüm kontroller ve tablolar), `*.xml` (SPSS ham çıktısı).
   - Adım 7 başarılıysa: `tablo.docx` (Word, Türkçe biçim, geniş tabloda yatay sayfa) ve `tablo.xlsx` (Excel).
9. Sonraki adım: Bulgular metni için `/biyoistatistik:tablo-yorumla <ad> karsilastirma/<grup>`. Kullanıcı isterse çalıştır; kendiliğinden başlatma.
10. Şekil seçeneğini bir cümleyle hatırlat: sayısal değişkenler için kutu grafiği (`/biyoistatistik:grafik <ad> kutu`), kategorik değişkenler için yüzde çubuk grafiği (`/biyoistatistik:grafik <ad> cubuk karsilastirma/<grup>`). Hangi değişkenin çizileceğini araştırmacı seçer; "anlamlı çıkanları çizelim" gibi bir öneri yapma.

## Son adım: sonuç klasörü
Başarılı bir çalıştırmadan sonra kullanıcının açacağı dosyaları projenin tek klasöründe topla:
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. Kullanıcıya dosyaları `analiz/<ad>/sonuc/` içinden açmasını söyle (orijinal Excel, temiz veri, SPSS çıktısı, Word, Excel, yorum); `_calisma/` ara dosyalar içindir.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık). Analiz sonuçları `_calisma/` içinde geçerlidir; kullanıcı dosyayı kapatınca komutu yeniden çalıştır.
- Betik yalnızca kopyalar; tablodan eski Word/Excel ya da yorum dosyalarını almaz ve uyarır. Bunları elle kopyalamaya çalışma.

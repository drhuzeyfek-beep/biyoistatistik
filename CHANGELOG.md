# Değişiklik kaydı

## Yayımlanmamış

### Düzeltilen
- README: regresyon ve lojistik komut tablosuna ve klasör düzenine eklendi; "Planlanan" satırından çıkarıldı. `plugin.json` açıklaması ve anahtar kelimeleri güncellendi.

## 0.4.0 — 2026-12-10

### Yeni
- **Regresyon** (`/biyoistatistik:regresyon`): çoklu doğrusal regresyon (OLS, ENTER). Bağımlı değişken sayısal olmalı. Açıklayıcıları araştırmacı seçer, otomatik değişken seçimi yapılmaz. Kategorik açıklayıcılar en küçük kodlu düzey referans alınarak kukla değişkenlere çevrilir. Eksik veri liste bazında dışlanır. `--dogrula` ile her sayı Python'da bağımsız hesaplanıp SPSS'le karşılaştırılır.
- **Lojistik regresyon** (`/biyoistatistik:lojistik`): ikili lojistik regresyon (ENTER). Bağımlı değişken tam olgularda iki düzeyli olmalı ve büyük kodlu düzey olay kabul edilir. B, SH, Wald, p, OR (%95 GA), omnibus χ², −2LL, Cox & Snell ve Nagelkerke R², Hosmer-Lemeshow ve doğru sınıflama yüzdesi SPSS'ten alınır. `--dogrula` ile bu değerler Python'da (IRLS) bağımsız hesaplanır.
- **Regresyon ve lojistik için Bulgular metni**: `tablo-yorumla` önce modeli yazar (regresyonda F ve R²; lojistikte omnibus χ², Nagelkerke R² ve Hosmer-Lemeshow). Ardından katsayıları "diğer değişkenler sabit tutulduğunda … ilişki" diliyle verir. Kategorik düzeyler referansa göre yazılır; OR'ler için "olay olma odds'unun daha yüksek/düşük olmasıyla ilişkili" ifadesi kullanılır. Holm düzeltmesi uygulanmaz. Varsayım uyarıları (artık normalliği, Durbin-Watson, VIF>5, parametre başına 10'dan az olgu, EPV<10, anlamlı Hosmer-Lemeshow) araştırmacı notunda olduğu gibi kalır.
- **Sonuç klasörü**: regresyon dosyaları `06_regresyon_<klasör>`, lojistik dosyaları `07_lojistik_<klasör>` adıyla `sonuc/` içinde toplanır.

### Değişen
- `veri-kontrol`: hipotez adımındaki öneri tablosu regresyon ve lojistik için artık "yok" demiyor, ilgili beceriyi gösteriyor.
- `basla`: akış özetindeki analiz adımına regresyon ve lojistik eklendi.

## 0.3.1 — 2026-12-10

### Düzeltilen
- Akışı başlatan bir giriş noktası yoktu. Asistan becerileri atlayıp kendi betiğini yazabiliyor, hipotez sorusu da gelmiyordu.
- `korelasyon` açıklamasında YAML'ı bozabilecek iki nokta üst üste kaldırıldı.

### Yeni
- **Giriş becerisi** (`/biyoistatistik:basla`): işleyişi kısaca anlatır, veri dosyasını belirler, önceki çalışmayı kontrol eder ve onayla `veri-kontrol` adımına geçer. Yalnızca komutla ya da beceri kullanımı açıkça istendiğinde ("skill kullanarak istatistik yapalım") çalışır; genel istatistik isteklerinde devreye girmez.

### Değişen
- Beceri açıklamaları akıştaki sıralarıyla başlıyor ("Biyoistatistik akışının 1. adımı" gibi).
- `veri-kontrol`: kendi betiğini yazma ve paket kurma yasağı kesin kurallara eklendi.

## 0.3.0 — 2026-12-09

### Yeni
- **Korelasyon** (`/biyoistatistik:korelasyon`): sayısal değişken çiftleri için Pearson ya da Spearman. Sabit kural: çiftte n≥10 ve iki değişken de Shapiro-Wilk p≥0,05 ise Pearson, aksi halde Spearman. Eksik veri çift bazında dışlanır; Holm sonucu araştırmacı notunda. `--dogrula` ile r, p, n ve Shapiro-Wilk değerleri Python'da bağımsız hesaplanıp SPSS'le karşılaştırılır.
- **Hipotez adımı**: `veri-kontrol` veriye dokunmadan önce ana ve yan hipotezleri sorar, her biri için analiz önerir (eklentide olmayanları "yok" diye belirtir) ve onaylanan planı `analiz/<ad>/hipotezler.md` dosyasına yazar.
- **Yorum Word'ünde tablo**: `tablo_hazirla.py --metin --tablo <kaynak>` ilgili tabloyu dipnotlarıyla yorumun altına ekler ve geri okuyarak doğrular.
- **Sonuç klasörü**: korelasyon dosyaları `sonuc/` içinde `05_korelasyon_<klasör>` adıyla toplanır.

### Değişen
- Tanımlayıcı tablo karşılaştırma tablosuyla aynı düzende: yöntem notları ve kaynak/doğrulama satırı tablonun üstündeki araştırmacı notunda (Word/Excel'e aktarılmaz), tablonun altında yalnızca makaleye girecek kısa dipnotlar. Alt satır girintisi `&nbsp;` ile.
- Normallik tablosu yalnızca p değerlerini verir: `Shapiro-Wilk p` ve `Kolmogorov-Smirnov p` (Lilliefors düzeltmeli; açıklaması araştırmacı notunda). W ve D sütunları kaldırıldı, `--dogrula` kipinde yine SPSS ile karşılaştırılır.
- README ve beceri açıklamaları güncellendi: anlamlılık düzeltilmemiş p<0,05 ile değerlendirilir; Holm sonucu araştırmacı notunda ve JSON'da (`p_holm`) yer alır.

## 0.2.0
- Veri kontrolü, veri temizleme, tanımlayıcı istatistik, iki ve çok grup karşılaştırması, tablo hazırlama, tablo yorumlama ve sonuç klasörü.

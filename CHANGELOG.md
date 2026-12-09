# Değişiklik kaydı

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

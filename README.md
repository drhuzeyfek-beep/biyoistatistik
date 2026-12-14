# Biyoistatistik eklentisi (Claude Code)

Tıbbi araştırma verisinin analizine yardım eden beceri paketi: Excel'deki ham veriden veri temizliğine, yayın tablolarına, şekillere ve makale metnine. Hesaplar SPSS ya da ücretsiz jamovi ile yapılır; asistan veri için kendi kodunu yazmaz, yalnızca eklentinin betikleri çalışır. İstenirse (`--dogrula`) her sayı Python'da ayrıca yeniden hesaplanır ve tek bir uyumsuzlukta yayın tablosu yazılmaz.

**Kullanım için [KULLANIM_KILAVUZU.txt](KULLANIM_KILAVUZU.txt) dosyasını okuyun:** veri hazırlığı, adım adım akış, testlerin nasıl seçildiği, çıktılar, SPSS/jamovi farkları ve sık karşılaşılan durumlar.

## Gereksinimler
Windows, Claude Code ve aşağıdakilerden biri:

- **IBM SPSS Statistics 25+** (Python eklentisiyle). ROC için 26+, sağkalım için Advanced Statistics modülü. SPSS farklı bir yerdeyse `SPSS_PYTHON` ortam değişkenine `...\Statistics\<sürüm>\Python3\python.exe` yolunu yazın.
- **[jamovi](https://www.jamovi.org)** (deneysel, ücretsiz, 2.7 ile denendi). İlk temizlemede Claude onayınızı alıp jamovi'nin içindeki R ve Python'u kullanıcı klasörünüze kopyalar (yaklaşık 300 MB; paket kurulumu ve internet gerekmez).

## Kurulum
Claude Code oturumunda:

```
/plugin marketplace add drhuzeyfek-beep/biyoistatistik
/plugin install biyoistatistik@biyoistatistik-araclari
```

## Komutlar
`/biyoistatistik:basla` ile başlayın; sıradaki adımı o önerir. Akış yalnızca bu komutla ya da beceri kullanımı açıkça istendiğinde başlar.

| Komut (`/biyoistatistik:` ile) | Ne yapar |
|---|---|
| `basla` | Veri dosyasını belirler, kaldığınız yerden devam ettirir |
| `hipotez` | Hipotez ve analiz planı önerir (sonuçlara bakmadan) |
| `veri-kontrol` | Sorunlu hücreleri bulur, her biri için kararı size sorar |
| `veri-temizle` | Kararlarınızı uygular; SPSS ya da jamovi burada seçilir |
| `tanimlayici` | Tanımlayıcı istatistikler ve normallik |
| `karsilastirma` | İki ya da daha çok grup karşılaştırması |
| `korelasyon` | Pearson / Spearman |
| `regresyon` | Çoklu doğrusal regresyon |
| `lojistik` | İkili lojistik regresyon |
| `eslestirilmis` | Aynı hastada önce-sonra ve tekrarlı ölçümler |
| `roc` | Tanı testi: AUC, kesim noktası, DeLong |
| `sagkalim` | Kaplan-Meier, log-rank, Cox |
| `grafik` | ROC, kutu, Kaplan-Meier, orman, saçılım, çubuk, önce-sonra şekilleri |
| `tablo-yorumla` | Tek tablodan Bulgular metni |
| `bulgular` | Seçilen analizlerden tek Bulgular belgesi |
| `yontem` | "İstatistiksel analiz" bölümü (Türkçe / İngilizce) |
| `editor` | Yazdığınız makaleyi sayı, yöntem ve dil açısından denetler |

## Çıktılar
Her veri dosyası `analiz/<veri_adı>/` altında kendi klasörünü alır: açacağınız dosyalar `sonuc/` içinde (numaralı, açıklaması `icerik.txt`'de), ara dosyalar `_calisma/` içinde.

## Henüz olmayanlar
ANCOVA, karma modeller (alt grup içinde tekrarlı ölçüm), uyum analizleri (kappa, ICC, Bland-Altman), yarışan riskler, zamana bağlı değişkenli Cox.


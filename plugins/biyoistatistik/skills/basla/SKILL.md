---
name: basla
description: Biyoistatistik akışının giriş noktası. Yalnızca kullanıcı bu eklentiyi ya da becerilerini açıkça kullanmak istediğinde (ör. "skill kullanarak istatistik yapalım", "biyoistatistik eklentisiyle analiz yapalım", "becerilerle bu Excel'i çalışalım") ya da /biyoistatistik:basla yazdığında kullanılır. Eklenti, beceri, skill ya da biyoistatistik akışı anılmayan genel istatistik ve veri analizi isteklerinde kullanılmaz. İşleyişi anlatır, veri dosyasını ve önceki çalışmayı belirler, sonra hipotez sorusuyla başlayan veri-kontrol adımına geçer.
argument-hint: "[veri.xlsx ya da klasör]"
---

# Biyoistatistik: başlangıç

Argüman: $ARGUMENTS

## Kesin kurallar
- Kendi Python, R ya da SPSS betiğini yazma. `pandas`, `openpyxl` gibi paket kurmaya ya da Python'u doğrudan çağırmaya çalışma. Bütün hesaplar eklentinin `ortak/` betikleriyle, becerilerin verdiği komutlarla yapılır.
- Bu adımda veriye dokunma: Excel'i açıp okuma, özet çıkarma, değer yorumlama yok. Veri ilk kez `veri-kontrol` becerisinde, hipotezler sorulduktan sonra taranır.
- Kimlik bilgilerini (ad, soyad, TC, telefon) sohbete yazma.
- Bir sonraki beceriyi kullanıcı onaylamadan başlatma.

## Adımlar
1. **İşleyişi kısaca anlat** (en çok 8 satır, bu sırayla):
   1. `veri-kontrol`: önce ana ve yan hipotezleri sorar, her biri için uygun analizi önerir. Sonra Excel'i tarar ve sorunlu her hücre için kararı kullanıcıya sorar.
   2. `veri-temizle`: kararları SPSS'e uygular, `temiz.sav` üretir ve her hücreyi bağımsız olarak doğrular.
   3. Analiz: `tanimlayici` (örneklemin tanımı, normallik), `karsilastirma` (iki ya da çok grup), `korelasyon`, `regresyon` (sayısal sonuç), `lojistik` (iki düzeyli sonuç; açıklayıcıları her iki modelde de araştırmacı seçer).
   4. `tablo-yorumla`: tablodan Bulgular metni ve Word dosyası.
   - Testi betik sabit kuralla seçer. Sayılar SPSS çıktısından gelir, istenirse Python'la bağımsız doğrulanır. Veriyle ilgili hiçbir kararı asistan kendisi vermez.
   - Sonuçlar `analiz/<ad>/sonuc/` klasöründe toplanır.
2. **Veri dosyasını belirle.**
   - Argüman bir `.xlsx` dosyasıysa onu kullan.
   - Argüman bir klasörse ya da hiç yoksa o klasördeki `.xlsx` dosyalarını yalnızca adlarıyla listele. Tek dosya varsa onunla devam edilip edilmeyeceğini, birden çoksa hangisinin kullanılacağını sor. Hiç yoksa dosya yolunu sor.
   - CSV ya da `.sav` verilirse: akış Excel (.xlsx) dosyasıyla başlar. Kullanıcıdan dosyayı Excel'de .xlsx olarak kaydetmesini iste.
3. **Önceki çalışmayı kontrol et.** `<ad>` = Excel dosyasının uzantısız adı. `${CLAUDE_PROJECT_DIR}/analiz/<ad>/` varsa yalnızca hangi dosyaların bulunduğuna bak, içeriklerini okuma:
   - `hipotezler.md` yok → `veri-kontrol` baştan.
   - `_calisma/kontrol/kararlar.csv` var, `temiz.sav` yok → kararlar sürüyor. `veri-kontrol` becerisinin 6. adımından (`--listele`) devam etmeyi öner.
   - `analiz/<ad>/` altında `temiz.sav` var → temizleme bitmiş. `hipotezler.md` dosyasındaki plana göre sıradaki analizi öner.
   Hangi yoldan gidileceğini kullanıcıya sor.
4. **Sıradaki beceriye geç.** Kullanıcı onaylayınca Skill aracıyla ilgili beceriyi çağır, ör. `biyoistatistik:veri-kontrol` (argüman: Excel dosyasının yolu). Hipotez sorusu orada Adım 0'dır; burada hipotez sorma, soru iki kez gelmesin.

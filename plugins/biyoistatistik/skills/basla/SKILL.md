---
name: basla
description: Biyoistatistik akışının giriş noktası. Yalnızca kullanıcı bu eklentiyi ya da becerilerini açıkça kullanmak istediğinde (ör. "skill kullanarak istatistik yapalım", "biyoistatistik eklentisiyle analiz yapalım", "becerilerle bu Excel'i çalışalım") ya da /biyoistatistik:basla yazdığında kullanılır. Eklenti, beceri, skill ya da biyoistatistik akışı anılmayan genel istatistik ve veri analizi isteklerinde kullanılmaz. İşleyişi anlatır, veri dosyasını ve önceki çalışmayı belirler, sonra hipotezi net değilse hipotez, hazırsa veri-kontrol adımına geçer.
argument-hint: "[veri.xlsx ya da klasör]"
---

# Biyoistatistik: başlangıç

Argüman: $ARGUMENTS

## Kesin kurallar
- Veriye dokunan her iş (okuma, sayma, temizleme, analiz) yalnızca eklentinin `ortak/` betikleriyle, becerilerin verdiği komutlarla yapılır. Veri için kendi Python, R ya da SPSS betiğini yazma; `pandas`, `openpyxl` gibi paket kurmaya ya da Python'u doğrudan çağırmaya çalışma. Veriye dokunmayan işlerde (açıklama, yöntem metni, soru cevaplama) serbestsin.
- Bu adımda veriye dokunma: Excel'i açıp okuma, özet çıkarma, değer yorumlama yok. Veri ilk kez `hipotez` ya da `veri-kontrol` becerisinde, eklentinin betiğiyle okunur.
- Kimlik bilgilerini (ad, soyad, TC, telefon) sohbete yazma.
- Bir sonraki beceriyi kullanıcı onaylamadan başlatma.

## Adımlar
1. **İşleyişi kısaca anlat** (en çok 10 satır, bu sırayla):
   0. `hipotez` (hipotezi henüz net değilse): çalışmanın amacını sorar, değişkenlerin yapısına bakarak hipotez ve analiz önerir, onaylanan planı kaydeder. Test çalıştırmaz.
   1. `veri-kontrol`: hipotezler hazırsa planı gösterir, değilse sorar. Sonra Excel'i tarar ve sorunlu her hücre için kararı kullanıcıya sorar.
   2. `veri-temizle`: kararları uygular ve her hücreyi bağımsız olarak doğrular. Motor burada seçilir: SPSS (`temiz.sav`) ya da ücretsiz jamovi (deneysel, `temiz.csv`; akışın tamamı var). Bilgisayarda ikisi de varsa hangisinin kullanılacağı sorulur (ayrıntı `veri-temizle` adım 3).
   3. Analiz: `tanimlayici` (örneklemin tanımı, normallik), `karsilastirma` (iki ya da çok grup), `korelasyon`, `regresyon` (sayısal sonuç), `lojistik` (iki düzeyli sonuç; açıklayıcıları her iki modelde de araştırmacı seçer), `eslestirilmis` (aynı hastada iki ya da daha fazla zaman; geniş ya da uzun biçimli veri), `roc` (tanı testi: AUC, kesim noktası, AUC karşılaştırması), `sagkalim` (olaya kadar geçen süre: Kaplan-Meier, log-rank, Cox).
   3b. `grafik`: makale şekilleri (ROC eğrisi, kutu grafiği, Kaplan-Meier eğrileri, orman grafiği); 600 dpi PNG/TIFF ve Word.
   4. `tablo-yorumla`: tek tablodan Bulgular metni ve Word dosyası. `bulgular`: araştırmacının seçtiği analizleri tek Bulgular belgesinde, sırayla tablo numarası vererek akademik dille birleştirir.
   5. `yontem`: yapılan analizlerin kayıtlarından makalenin "İstatistiksel analiz" bölümü (Türkçe ve/veya İngilizce).
   6. `editor`: araştırmacının yazdığı makalenin tamamını editör / istatistik hakemi gözüyle değerlendirir; sayılar doğrulanmış tablolarla karşılaştırılır.
   - Testi betik sabit kuralla seçer. Sayılar SPSS ya da jamovi çıktısından gelir ; kullanıcı isterse Python'la bağımsız doğrulanır (iki motorda da `--dogrula` ile). Veriyle ilgili hiçbir kararı asistan kendisi vermez.
   - Sonuçlar `analiz/<ad>/sonuc/` klasöründe toplanır.
2. **Veri dosyasını belirle.**
   - Argüman bir `.xlsx` dosyasıysa onu kullan.
   - Argüman bir klasörse ya da hiç yoksa o klasördeki `.xlsx` dosyalarını yalnızca adlarıyla listele. Tek dosya varsa onunla devam edilip edilmeyeceğini, birden çoksa hangisinin kullanılacağını sor. Hiç yoksa dosya yolunu sor.
   - CSV ya da `.sav` verilirse: akış Excel (.xlsx) dosyasıyla başlar. Kullanıcıdan dosyayı Excel'de .xlsx olarak kaydetmesini iste.
3. **Önceki çalışmayı kontrol et.** `<ad>` = Excel dosyasının uzantısız adı. `${CLAUDE_PROJECT_DIR}/analiz/<ad>/` varsa yalnızca hangi dosyaların bulunduğuna bak, içeriklerini okuma:
   - `hipotezler.md` yok → araştırmacıya "Hipotezleriniz ve analiz planınız hazır mı?" diye sor. Hazır değilse ya da emin değilse `hipotez` becerisini, hazırsa `veri-kontrol`'ü baştan öner.
   - `hipotezler.md` var, `_calisma/kontrol/kararlar.csv` yok → plan hazır. `veri-kontrol` ile veri taramasına geçmeyi öner (hipotezler yeniden sorulmaz).
   - `_calisma/kontrol/kararlar.csv` var, `temiz.sav` / `temiz.csv` yok → kararlar sürüyor. `veri-kontrol` becerisinin 6. adımından (`--listele`) devam etmeyi öner.
   - `analiz/<ad>/` altında `temiz.sav` ya da `temiz.csv` (jamovi motoru) var → temizleme bitmiş. `hipotezler.md` dosyasındaki plana göre sıradaki analizi öner.
   Hangi yoldan gidileceğini kullanıcıya sor.
4. **Sıradaki beceriye geç.** Kullanıcı onaylayınca Skill aracıyla ilgili beceriyi çağır, ör. `biyoistatistik:hipotez` ya da `biyoistatistik:veri-kontrol` (argüman: Excel dosyasının yolu). Hipotezlerin içeriğini burada sorma; yalnızca hazır olup olmadıklarını sor, soru iki kez gelmesin.

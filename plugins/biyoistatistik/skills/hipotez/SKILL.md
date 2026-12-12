---
name: hipotez
description: Biyoistatistik akışında veri temizlemeden önce, verisi hazır ama hipotezi net olmayan araştırmacıya çalışmanın amacı ve Excel'deki değişkenlerin yapısına (tip, düzeyler, grup başına n, eksik hücre) bakarak ana ve yan hipotez adayları ile uygun analiz türlerini önerir; onaylanan planı tarihiyle analiz/<ad>/hipotezler.md dosyasına yazar. Hiçbir test çalıştırmaz, ortalama ya da dağılım görmez. Yalnızca /biyoistatistik:hipotez yazıldığında, basla becerisi yönlendirdiğinde ya da kullanıcı bu eklentiyi açıkça kullanmak istediğinde kullanılır; eklenti, beceri, skill ya da biyoistatistik akışı anılmayan genel hipotez ve istatistik sorularında kullanılmaz.
argument-hint: "[veri.xlsx]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Hipotez ve analiz planı

Excel dosyası: $ARGUMENTS

## Kesin kurallar
- Veriye dokunan her iş (okuma, sayma, temizleme, analiz) yalnızca eklentinin `ortak/` betikleriyle yapılır. Veriyi okumak için kendi Python, R ya da SPSS betiğini yazma; `pandas`, `openpyxl` gibi paket kurma. Veriye dokunmayan işlerde (hipotez cümlesini düzeltmek, yöntem ya da gerekçe metni yazmak, bir analizi açıklamak) serbestsin.
- Hipotezi veriye bakarak değil, çalışmanın amacına ve değişkenlerin yapısına bakarak öner. Bu adımda hiçbir test çalıştırma; ortalama, medyan, dağılım ya da iki değişken arasındaki ilişkiyi gösteren hiçbir bilgi isteme ve üretme. Sonucu görüp hipotezi ona göre kurmak (HARKing) bilimsel olarak geçersizdir; araştırmacı isterse bunu açıkça söyle.
- `degisken_ozet.py` çıktısındaki sayılar ham veriye (temizlik öncesi) aittir. Bunu araştırmacıya söyle; analizdeki n farklı olabilir.
- Kesin testi sen seçme (ör. "t testi yapılacak" deme). Yalnızca analiz türünü öner; test, analiz becerilerinin sabit kuralıyla seçilir.
- Hipotez sayısını şişirme: bir ana hipotez ve en çok beş yan hipotez öner. "Bütün değişkenleri birbiriyle karşılaştıralım" gibi gerekçesiz taramalar önerme. Her yan hipotezin çalışmanın amacıyla bir bağlantısı olmalı.
- Kimlik, kişisel veri (ad, soyad, TC, telefon) ve serbest metin sütunlarını hipoteze koyma ve değerlerini sohbete yazma.
- Var olan `hipotezler.md` dosyasını silme ve üzerine yazma; değişiklik yalnızca tarihli revizyon olarak eklenir.
- Bir sonraki beceriyi kullanıcı onaylamadan başlatma.

## Adımlar
1. **Dosya ve klasör.** Excel yolu verilmemişse sor. `<ad>` = Excel dosyasının uzantısız adı. Plan dosyası: `${CLAUDE_PROJECT_DIR}/analiz/<ad>/hipotezler.md`.
2. **Önceki plan.** Plan dosyası varsa oku ve kısaca göster. Araştırmacıya planı olduğu gibi kullanmak mı yoksa revize etmek mi istediğini sor.
   - Olduğu gibi kullanacaksa bu beceri biter; Adım 8'e geç.
   - Revize edecekse ve `analiz/<ad>/_calisma/` altında `tanimlayici`, `karsilastirma`, `korelasyon`, `regresyon`, `lojistik`, `eslestirilmis`, `roc` ya da `sagkalim` klasörlerinden biri varsa açıkça uyar: analizler yapılmış, sonuç görüldükten sonra hipotez değiştirmek yayında belirtilmesi gereken bir durumdur. Revizyon gerekçesini araştırmacıdan iste ve Adım 7'deki gibi revizyon olarak ekle.
3. **Çalışmayı sor** (tek mesajda, kısa):
   - Çalışmanın konusu ya da başlığı.
   - Tasarım: kesitsel, vaka-kontrol, retrospektif/prospektif kohort, önce-sonra (aynı hastada tekrarlı ölçüm), tanı testi çalışması ya da emin değil.
   - Birincil amaç: çalışma en çok neyi göstermek istiyor? Aklında bir birincil sonuç değişkeni ya da karşılaştırma grubu varsa hangisi?
   Araştırmacı amacı net söyleyemiyorsa zorlama; Adım 4'ten sonra değişkenlere bakıp birlikte netleştirin.
4. **Değişken özeti.** Çalıştır (grup değişkeni biliniyorsa `--grup` ekle; başlık, SPSS adı ya da sütun harfi verilebilir):
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/degisken_ozet.py" "<excel yolu>" [--grup <grup degiskeni>]
   ```
   - Çıkış `0`: Çıktıyı kısa özetle: değişkenler ve tipleri, kategoriklerin düzeyleri ve n'leri, boş ve "eksik kodu olabilir" sayıları, tekrar eden kimlikli satır sayısı (veri kontrolünde sorulacağını söyle). "Ham veri, temizlik öncesi" uyarısını aktar. Sayıları değiştirme, toplama ya da yüzdeye çevirme; çıktıda olduğu gibi aktar.
   - Çıkış `2`: `HATA:` mesajını olduğu gibi göster ve dur (ör. grup değişkeni sayısal ya da bulunamadı: doğru değişkeni sor ve yeniden çalıştır).
   - Çıkış `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir.
   Grup değişkeni bu adımda belli olduysa ve çıktıda grup bölümü yoksa komutu `--grup` ile bir kez daha çalıştır.
5. **Hipotez adaylarını öner.** Amaç, tasarım ve değişken yapısından yola çıkarak bir ana ve en çok beş yan hipotez adayı öner. Her aday için tabloda şunlar olsun:

   | No | Ana/yan | Hipotez adayı | Sonuç değişkeni | Grup / açıklayıcılar | Analiz türü | Eklentide | Uygulanabilirlik |
   |---|---|---|---|---|---|---|---|

   - Tabloya 0 numarayla "Örneklemin tanımı (Tablo 1)" satırını her zaman koy; grup karşılaştırması varsa grupların başlangıç özelliklerinin karşılaştırılmasını da bu satıra ekle. Bu satır hipotez sayılmaz, beş yan hipotez sınırına girmez.
   - Hipotez cümlesini yönsüz kur ("... arasında fark vardır", "... ile ilişkilidir"); araştırmacının önceden bir yön gerekçesi varsa onun ifadesini kullan.
   - Analiz türü ve eklentideki karşılığı:

     | Hipotez türü | Analiz türü | Bu eklentide |
     |---|---|---|
     | Örneklemin tanımı (her çalışmada, Tablo 1) | ortalama ± SS, medyan (Ç1–Ç3), n (%) | `/biyoistatistik:tanimlayici` |
     | İki grup arasında fark | Student/Welch t, Mann-Whitney U, ki-kare, Fisher | `/biyoistatistik:karsilastirma` |
     | Üç ve daha fazla grup arasında fark | ANOVA, Welch ANOVA, Kruskal-Wallis, R×C ki-kare | `/biyoistatistik:karsilastirma` |
     | İki sürekli değişken arasında ilişki | Pearson / Spearman korelasyon | `/biyoistatistik:korelasyon` |
     | Birden çok değişkenin sürekli bir sonuçla ilişkisi | çoklu doğrusal regresyon | `/biyoistatistik:regresyon` |
     | İkili sonucun (var/yok) belirleyicileri | ikili lojistik regresyon | `/biyoistatistik:lojistik` |
     | Bir ölçümün tanı değeri | ROC analizi, eğri altı alan (DeLong GA), Youden kesim noktası, AUC karşılaştırması | `/biyoistatistik:roc` |
     | Aynı hastada iki zaman (önce/sonra) | eşleştirilmiş t, Wilcoxon işaretli sıralar, McNemar, McNemar-Bowker | `/biyoistatistik:eslestirilmis` |
     | Aynı hastada üç ve daha fazla zaman | tekrarlı ölçümler ANOVA, Friedman, Cochran Q | `/biyoistatistik:eslestirilmis` |
     | Olaya kadar geçen süre (sağkalım), grupların sağkalımı, sağkalımla ilişkili etkenler | Kaplan-Meier, log-rank, Cox orantılı hazard regresyonu | `/biyoistatistik:sagkalim` |

     "yok" olanları açıkça söyle: eklentinin doğrulamalı akışında henüz yoktur; SPSS'te ayrıca yapılabilir ama bu eklentinin doğrulamasından geçmez.
   - Uygulanabilirlik sütununu yalnızca `degisken_ozet.py` sayımlarından doldur, kendin sayı uydurma:
     - Karşılaştırmada her grubun n'i; bir grupta 10'dan az olgu varsa "küçük grup, güç düşük olabilir" de.
     - Grup bölümünde sonuç değişkeninin bir grupta çok az dolu olduğu görülüyorsa belirt.
     - Lojistikte olay sayısı = sonuç değişkeninin az olan düzeyinin n'i. Olay sayısı / açıklayıcı parametre sayısı 10'un altındaysa (EPV<10) açıklayıcı sayısını azaltmayı öner.
     - Regresyonda parametre başına 10'dan az olgu varsa açıklayıcı sayısını azaltmayı öner.
     - Parametre sayısını açıkça yaz: sayısal açıklayıcı 1, k düzeyli kategorik açıklayıcı k−1 parametredir (ör. üç evre = 2). Olgu sayısı için sonuç ve açıklayıcıların hepsinin dolu olabileceği en küçük sayıyı yaklaşık olarak kullan ve "yaklaşık" de.
     - Grup değişkeni varsa sonuç değişkeninin her grupta kaç olguda dolu olduğunu çıktının grup bölümünden yaz.
     - Boş + eksik kodu toplamı bir değişkende olguların %20'sinden fazlaysa "eksik veri fazla" de.
     - Tekrarlı ölçümde (eşleştirilmiş) analize her zamanda dolu olan hastalar girer; olgu sayısını en az dolu zamanın n'i ile yaklaşık ver ve "yaklaşık" de. Hangi sütunların aynı ölçümün farklı zamanları olduğunu adlardan tahmin etme, araştırmacıya sor. Özette `kimlik tekrar ediyor` notu varsa verinin uzun biçimde (her hasta-zaman bir satır) olup olmadığını sor; uzunsa veri kontrolünde zaman sütunu belirtilecek.
     - ROC'ta pozitif ve negatif grubun n'ini (durum değişkeninin düzeyleri) yaz; birinde 10'dan az olgu varsa "GA güvenilir olmayabilir" de. Belirtecin yönünü (büyük mü küçük mü hastalığı gösterir) araştırmacıya sor; tahmin etme.
     - Sağkalımda süre tek bir sayısal sütun olmalı (tanı/girişten olay ya da son izleme kadar); yalnız tarihler varsa süreyi araştırmacı hazırlar. Olay sayısını (olay değişkeninin düzeyleri) yaz; Cox için parametre başına 10'dan az olay varsa "model aşırı uyum gösterebilir" de. Yarışan riskler, zamana bağlı değişken ve landmark analizi eklentide yoktur; "yok" de.
     - Alt grup içinde tekrarlı ölçüm (ör. tedavi grubuna göre önce/sonra değişim, karma model) eklentide yoktur; "yok" de.
     - Tarih değişkenleri doğrudan analize girmez (ör. doğum tarihinden yaş türetmek gerekir; eklentide türetme adımı yoktur).
     - Yalnızca bir alt grupta anlamı olan değişkenleri (ör. sigara içmeyenlerde 0 olan "sigara yılı") tek başına sonuç ya da açıklayıcı olarak önerme; nedenini bir notla söyle.
     - Çok merkezli çalışmada merkezin regresyona açıklayıcı olarak eklenebileceğini (parametre sayısıyla birlikte) ve merkez etkisini ayrıca modelleyen karma modellerin eklentide olmadığını belirt.
   - Değişkenin klinikte bilinen özelliklerine dayanan notlar verebilirsin (ör. "CRP çoğunlukla sağa çarpıktır, artık normalliği uyarısı gelebilir"); bunları "genel bilgi, veriden değil" diye işaretle. Verideki dağılım hakkında tahmin yürütme.
   - Tasarım "önce-sonra" (aynı hastada tekrarlı ölçüm) ise ana analiz `/biyoistatistik:eslestirilmis`, "tanı testi" ise `/biyoistatistik:roc`, "izlem / olaya kadar geçen süre" ise `/biyoistatistik:sagkalim` ile yapılır; ROC için SPSS 26 ve üstü, sağkalım için SPSS Advanced Statistics modülü gerekir, bunu baştan söyle.
6. **Araştırmacıyla netleştir.** Hangi adayları seçtiğini, nasıl değiştirmek istediğini ve hangisinin ana hipotez olduğunu sor. Cümleleri onun ifadesiyle düzelt. Araştırmacı kendi hipotezini eklerse onu da tabloya koy, aynı uygulanabilirlik notlarıyla. Onay alınmadan yazma.
7. **Planı yaz.** Onaydan sonra `${CLAUDE_PROJECT_DIR}/analiz/<ad>/hipotezler.md` dosyasını (klasör yoksa oluşturarak) şu biçimde yaz; bugünün tarihini kullan. Yazmadan önce `analiz/<ad>/_calisma/` altında `tanimlayici`, `karsilastirma`, `korelasyon`, `regresyon`, `lojistik`, `eslestirilmis`, `roc` ya da `sagkalim` klasörlerinden biri var mı bak. Varsa araştırmacıya analizlerin zaten yapıldığını söyle ve tarih satırına `(analizlerden önce)` yerine `(bazı analizler yapıldıktan sonra)` yaz; bu durumda yöntem metni planın önceden belirlendiğini iddia etmez.

   ```markdown
   # Hipotezler ve analiz planı: <ad>

   Plan tarihi: <YYYY-AA-GG> (analizlerden önce)
   Kaynak: /biyoistatistik:hipotez; değişken sayımları ham veriden (temizlik öncesi)

   ## Çalışma
   - Konu: ...
   - Tasarım: ...
   - Birincil amaç: ...

   ## Hipotezler
   | No | Ana/yan | Hipotez | Sonuç değişkeni | Grup / açıklayıcılar | Analiz | Eklentide |
   |---|---|---|---|---|---|---|

   ## Uygulanabilirlik notları
   - ...

   ## Revizyonlar
   - yok
   ```

   Dosya zaten varsa üzerine yazma: sonuna `### Revizyon <YYYY-AA-GG>` başlığıyla gerekçeyi, değişen hipotezleri ve analizlerin daha önce yapılıp yapılmadığını ekle; `## Revizyonlar` altındaki "yok" satırını değiştirme dışında eski metne dokunma.
8. **Sonraki adım.** Planın kaydedildiğini söyle. Sıradaki adımın `/biyoistatistik:veri-kontrol <excel yolu>` olduğunu, orada hipotezlerin yeniden sorulmayacağını, doğrudan veri taramasına geçileceğini belirt ve başlatmak için onay iste.

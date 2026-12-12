---
name: veri-kontrol
description: Biyoistatistik akışının 1. adımı (akışa yeni başlanıyorsa önce biyoistatistik:basla; kullanıcı eklentiyi ya da becerileri açıkça istemediyse genel veri temizleme ve istatistik isteklerinde kullanılmaz). Ham Excel veri setini SPSS analizinden önce tarar, karar listesini (kararlar.csv) üretir ve her sorunlu hücre için kararı kullanıcıya sorarak listeye yazar. Eksik veri kodlarını (999, "-"), sayı olmayan hücreleri, ölçüm sınırı altı değerleri (<0,5), aykırı ve imkansız değerleri, tekrar eden hasta numaralarını bulur. Veri temizlemenin ilk adımı; betiği çalıştırmadan önce hipotezler.md varsa planı gösterip onaylatır, yoksa ana ve yan hipotezleri sorup bunlara uygun analizleri önerir.
argument-hint: "[veri.xlsx]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Veri kontrolü

Excel dosyası: $ARGUMENTS

## Kesin kurallar
- Excel dosyasını değiştirme, veriyi kendin düzeltme, karar uydurma. Kararları yalnızca kullanıcı verir. Her kararı ona sor ve yalnızca onun cevabını `karar_yaz.py` ile yaz.
- `kararlar.csv` dosyasını elle düzenleme (dosya düzenleme ya da yazma aracıyla). Tek yazma yolu `karar_yaz.py`'dir.
- `oneri` sütunu yalnızca bilgi içindir. Kullanıcı cevap vermeden hiçbir öneriyi yazma.
- Hiçbir değer için "muhtemelen şudur" diye tahmin yürütme; bulguyu satır ve hasta numarasıyla göster.
- Ad, soyad, TC, telefon gibi kimlik bilgilerini sohbete yazma.
- Dosya yolu verilmemişse sor.
- Adım 0 (hipotezler ve analiz önerisi) bitmeden hiçbir betik çalıştırma, veriye dokunma.
- Veriye dokunan her iş (okuma, sayma, temizleme, analiz) yalnızca bu becerideki komutlarla yapılır. Veri için kendi Python ya da SPSS betiğini yazma, pandas gibi paket kurmaya çalışma. Veriye dokunmayan işlerde (açıklama, soru cevaplama) serbestsin.

## Adımlar
0. **Hipotezler ve analiz önerisi (veri düzenlemeden önce).**
   - `${CLAUDE_PROJECT_DIR}/analiz/<ad>/hipotezler.md` (`<ad>` Adım 1'deki gibi) zaten varsa (ör. `/biyoistatistik:hipotez` ile yazılmış): hipotezleri yeniden sorma. Planı kısaca göster, onaylanırsa Adım 1'e geç. Araştırmacı planı değiştirmek isterse `/biyoistatistik:hipotez` becerisini öner; değişiklik orada tarihli revizyon olarak eklenir. Dosyanın üzerine yazma.
   - Araştırmacı hipotezini kuramıyorsa ya da "ne yapabilirim?" diye soruyorsa `/biyoistatistik:hipotez` becerisini öner (çalışmanın amacına ve değişkenlerin yapısına göre hipotez önerir).

   Dosya yoksa önce kullanıcıya sor:
   - Ana hipotez: hangi sonuç, hangi grup ya da maruziyete göre? (ör. "Tedavi grubunda sistolik KB kontrol grubundan farklıdır")
   - Yan hipotezler (varsa).
   - Birincil sonuç değişkeni ve grup değişkeni (Excel'deki sütun adlarıyla).

   Cevaplara göre her hipotez için önerilen analizi kısa bir tabloyla ver:

   | Hipotez türü | Önerilen analiz | Bu eklentide |
   |---|---|---|
   | Örneklemin tanımı | ortalama ± SS, medyan (Ç1–Ç3), n (%) | `/biyoistatistik:tanimlayici` |
   | İki grup arasında fark | Student/Welch t, Mann-Whitney U, ki-kare, Fisher | `/biyoistatistik:karsilastirma` |
   | Üç ve daha fazla grup arasında fark | ANOVA, Welch ANOVA, Kruskal-Wallis, R×C ki-kare | `/biyoistatistik:karsilastirma` |
   | İki sürekli değişken arasında ilişki | Pearson / Spearman korelasyon | `/biyoistatistik:korelasyon` |
   | Birden çok değişkenin sürekli bir sonuca etkisi | çoklu doğrusal regresyon | `/biyoistatistik:regresyon` |
   | İkili sonucun (var/yok) belirleyicileri | ikili lojistik regresyon | `/biyoistatistik:lojistik` |
   | Bir ölçümün tanı değeri | ROC analizi, eğri altı alan (DeLong GA), Youden kesim noktası, AUC karşılaştırması | `/biyoistatistik:roc` |
   | Aynı hastada iki zaman (önce/sonra) | eşleştirilmiş t, Wilcoxon işaretli sıralar, McNemar, McNemar-Bowker | `/biyoistatistik:eslestirilmis` |
   | Aynı hastada üç ve daha fazla zaman | tekrarlı ölçümler ANOVA, Friedman, Cochran Q | `/biyoistatistik:eslestirilmis` |
   | Olaya kadar geçen süre (sağkalım), grupların sağkalımı, sağkalımla ilişkili etkenler | Kaplan-Meier, log-rank, Cox orantılı hazard regresyonu | `/biyoistatistik:sagkalim` |

   - "yok" olanları açıkça söyle: eklentinin doğrulamalı akışında henüz yoktur; SPSS'te ayrıca yapılabilir ama bu eklentinin doğrulamasından geçmez.
   - Kesin testi sen seçme. İki/çok grup testleri karşılaştırma betiğinin sabit kuralıyla seçilir; burada yalnızca analiz türünü öner.
   - Hipotez verilmezse yalnızca tanımlayıcı istatistiği öner, uydurma hipotez kurma.
   - Kullanıcı planı onaylayınca hipotezleri (kullanıcının kendi ifadeleriyle) ve onaylanan planı `${CLAUDE_PROJECT_DIR}/analiz/<ad>/hipotezler.md` dosyasına yaz (`<ad>` Adım 1'deki gibi), sonra Adım 1'e geç. Biçim `hipotez` becerisiyle aynı olsun: `# Hipotezler ve analiz planı: <ad>`, `Plan tarihi: <YYYY-AA-GG> (analizlerden önce)`, `## Hipotezler` tablosu (No, Ana/yan, Hipotez, Sonuç değişkeni, Grup / açıklayıcılar, Analiz, Eklentide) ve `## Revizyonlar` (ilk yazımda "yok").
1. Veri adı `<ad>` = Excel dosyasının uzantısız adı. Çıktı klasörü: `${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol`.
2. Bu klasörde `kararlar.csv` zaten varsa ve karar sütunu doluysa, üzerine yazmadan önce kullanıcıya sor. Yeniden üretmek yazılmış kararları siler.
   - Veri uzun biçimde mi (her hasta-zaman ayrı satır, aynı hasta numarası her zamanda tekrar eder)? Plan tekrarlı ölçüm içeriyorsa ya da hipotez adımındaki değişken özetinde `kimlik tekrar ediyor` notu çıktıysa araştırmacıya sor; tahminle karar verme. Uzunsa zaman sütununu da sor (başlık ya da sütun harfi) ve 3. adımdaki komutun sonuna `--zaman "<zaman sütunu>"` ekle. Bu durumda yalnızca aynı hastanın AYNI zamandaki tekrarları sorun sayılır.
3. Çalıştır:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/karar_uret.py" "<excel yolu>" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol"
   ```
4. Çıkış kodu 0 değilse çıktıyı olduğu gibi bildir ve dur. Betikleri değiştirmeye çalışma. Kod 3 ise SPSS Python bulunamamıştır: `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir.
5. Kullanıcıya kısa özet ver:
   - Değişkenler ve tipleri (kimlik / sayısal / tarih / kategorik)
   - `minmax_raporu.txt` içindeki imkansız/tutarsız değerler ve aykırı değerler, satır ve hasta numarasıyla
   - Karar bekleyen satır sayısı
6. Kararları sor. Kullanıcıdan tabloyu Excel'de doldurmasını isteme.
   1. Bekleyen kararları listele:
      ```bash
      "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/karar_yaz.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol" --listele
      ```
   2. `karar: BOS` olan her satır için soru sor. Soruda satır, hasta no, değişken, değer ve sorun yer alsın. Seçenek olarak yalnızca o satırın `secenekler` sütunundakileri, aşağıdaki tablodaki anlamlarıyla ver. `dogru sayi` ya da `GG.AA.YYYY` seçilirse değeri kullanıcı kendisi yazar, sen önerme.
   3. Aynı hasta numarasının tekrar satırlarını (kimlik sütunu) tek soruda sor: hangi satır kalsın, ikisi de kalsın ya da ikisi de silinsin. Cevabı satır başına `TUT` / `SATIR_SIL` olarak çevir.
   4. Aynı sorun aynı sütunda birden çok satırda varsa (ör. `Sigara_yil` içinde hep `999`) önce "hepsine aynı karar mı?" diye sorabilirsin. Kullanıcı evet derse seçtiği kararı o satırların hepsine yaz, hayır derse tek tek sor.
   5. `oneri` sütunu `?` değilse seçeneğin yanına "(önerilen)" yazabilirsin. Kullanıcı açıkça "önerilenleri uygula" derse, önce hangi satıra ne yazılacağını listele. Sonra yalnızca `oneri` sütunu dolu olan satırlara yaz, `?` olanları ayrıca sor.
   6. Bir seferde en çok 4 soru sor. Kalanlar için devam et.
   7. Cevapları yaz (birden çok `--karar` verilebilir):
      ```bash
      "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/karar_yaz.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol" --karar <no>=<karar> --karar <no>=<karar>
      ```
      - Çıkış `0`: `YAZILDI` / `DEGISTI` satırlarını ve `BEKLEYEN` sayısını bildir. `BEKLEYEN` 0 değilse kalan satırları sormaya devam et.
      - Çıkış `2`: `KARAR YAZILMADI` altındaki sorunları olduğu gibi göster. Dosya hiç değişmemiştir. O satırları izinli seçeneklerle yeniden sor. Dosya kilitliyse (`Excel'de acik olabilir`) kullanıcıdan Excel'i kapatmasını iste. Betiği zorlamaya ya da dosyayı elle düzeltmeye çalışma.
      - Çıkış `1`: Yazılan dosya geri okunduğunda uyuşmadı. `HATA:` mesajını göster ve dur.
   8. Kullanıcı kararları Excel'de kendisi doldurmak isterse buna engel olma. Dosya yolunu ver, bitirince söylemesini iste, sonra `--listele` ile kontrol et.

| Karar | Anlamı |
|---|---|
| `TUT` | Değer olduğu gibi kalır |
| `HARIC` | Yalnızca bu değer eksik sayılır, satırın geri kalanı analizde kalır |
| `SATIR_SIL` | Hastanın tüm satırı analizden çıkarılır |
| doğru sayı (ör. `50`) | Değer bununla değiştirilir (sayısal değişkenler) |
| `GG.AA.YYYY` | Doğru tarih (tarih değişkenleri) |
| `SINIR` / `YARI` | `<0,5` gibi değerlerde sınırın kendisi / yarısı |

7. `BEKLEYEN: 0` olunca sonraki adımın veri temizleme olduğunu söyle ("kararları uygula" demesi ya da `/biyoistatistik:veri-temizle <ad>` yeterli) ve kullanıcıya sor. Kendiliğinden başlatma.

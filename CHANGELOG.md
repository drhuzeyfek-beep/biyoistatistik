# Değişiklik kaydı

## 0.12.0 — 2026-12-12

### Yeni
- **Editör değerlendirmesi** (`/biyoistatistik:editor <ad> <makale.docx>`): araştırmacının yazdığı makalenin tamamı editör / istatistik hakemi gözüyle değerlendirilir. İki katman:
  - `makale_denetle.py` (mekanik): Word (.docx; üst simge atıflar tanınır) ya da .md makaleyi bölümlere ayırır (Özet ve yapılandırılmış özet alt başlıkları, Giriş, Yöntem, Bulgular, Tartışma, Sonuç, Kaynaklar). **KESİN**: Bulgular, makale tabloları ve Özet'in Bulgular kısmında doğrulanmış tabloların hiçbirinde olmayan sayı; Yöntem'de bu projede kullanılmamış yöntem adı. **SOR**: yuvarlanmış değer, Özet / Sonuç'ta Bulgular'da olmayan sayı, Tartışma'da atıfsız ve tablolarda olmayan sayı, "(Tablo N)" atfıyla başka analizin sayısı, kesin p yerine eşik, bölüme özgü dil kalıpları (Bulgular: bulgular_yaz kuralları; Özet, Tartışma, Sonuç: neden-sonuç, eğilim, "fark yok", NS, GA-test; atıflı Tartışma cümleleri hariç), Yöntem'de anlatılmamış kullanılan test, makalede hiçbir sonucu geçmeyen analiz, tablo / şekil atıf düzeni. Giriş ve Yöntem sayıları, tarih bağlamındaki yıllar ve atıflar denetlenmez; rapor "Denetlenmeyenler"i açıkça yazar. Çıkış 1 yalnız KESİN bulguda.
  - Skill (asistan okuması): amaç → bulgu → sonuç zinciri, verinin ötesine geçen iddia (tasarıma göre), Tartışma'nın bulgulara dayanması, özet-gövde uyumu, kısıtlılıklar, raporlama kılavuzu (STROBE / CONSORT / STARD; yalnız açıkça eksik görünen temel maddeler). Her madde paragraf kimliği ve alıntıyla, Majör / Minör. Betik listeleri değiştirilmeden aktarılır; değerlendirme "model değerlendirmesi" diye etiketlenir. Makale yeniden yazılmaz, bulgulara bakarak yeni analiz önerilmez, kaynak önerilmez.

### Düzeltme
- `yontem_topla` yöntem denetimi: "kovaryans analizi" (ANCOVA) ayrıca "tek yönlü ANOVA" sayılıyordu ("varyans analizi" alt dizesi).

## 0.11.0 — 2026-12-12

### Yeni
- **Saçılım grafiği** (`sekil.py sacilim <korelasyon klasörü> [--ciftler "a-b"]`): korelasyon çifti başına; her nokta bir hasta, yalnız iki değişkenin de dolu olduğu hastalar. Çizilen hasta sayısı tablodaki n ile denetlenir; katsayı (r ya da ρ) ve p tablodan alınıp şeklin üstüne yazılır. Araştırmacının yazdığı sıra eksenleri belirler. Regresyon doğrusu bilerek çizilmez (eğim doğrulanmış hiçbir tabloda yok; Spearman çiftinde yanıltıcı).
- **Yüzde çubuk grafiği** (`sekil.py cubuk <klasör> [--degiskenler]`): karşılaştırma (iki grup ya da `cok_grup` ile 3+ grup) ve eşleştirilmiş analizdeki kategorik değişkenler için; her düzeyde grupların (ya da zamanların) yüzdesi yan yana çubuk. n (%) değerleri doğrulanmış `tablo.md`'den olduğu gibi alınır; lejantta her grubun paydası (eksik veride değişkene özgü n) yazar. Bir yüzde kendi sütunundaki sayılarla tutarlı değilse şekil yazılmaz.
- **Önce-sonra grafiği** (`sekil.py profil <eslestirilmis klasörü> [--bireysel]`): sayısal ölçüm başına zamana göre ortalama ± SS (eşleştirilmiş t, tekrarlı ANOVA) ya da medyan (Ç1–Ç3) (Wilcoxon, Friedman); değerler tablo satırıyla denetlenir. `--bireysel`: tek tek hastaların ölçümlerini birleştiren ince gri çizgiler (hasta sayısı tablodaki n ile denetlenir). Uzun biçimde sütunlar `--zamanlar` sırasındadır.
- Karşılaştırma, korelasyon ve eşleştirilmiş skill'leri analizden sonra uygun şekli (kutu, çubuk, saçılım, önce-sonra) bir cümleyle hatırlatır; hangi değişkenin çizileceğini araştırmacı seçer.
- **Şekiller tablo belgesinde** (`tablo_hazirla.py --sekiller` / `--sekil YOL.png`): şekil çizildikten sonra araştırmacı isterse şekil, ilgili analizin `tablo.docx` dosyasına tablolardan sonra başlığı ve açıklamasıyla eklenir (kutu grafiği başka klasörden `--sekil` ile). Gömülü görsel kaynak PNG ile birebir denetlenir; tablodan eski şekil eklenmez (çıkış 2). Excel dosyası değişmez.
- **Bulgular adımında şekli olmayan analizler** (`SEKLI OLMAYAN ANALIZLER`): seçilen analizlerden eklentinin çizebildiği ama henüz çizilmemiş şekiller listelenir (karşılaştırmada kutu ve çubuk, korelasyonda saçılım, lojistikte orman, eşleştirilmişte önce-sonra ve çubuk, ROC eğrisi, Kaplan-Meier ve HR orman); skill araştırmacıya "çizilsin mi?" diye sorar.

### Değişen
- `korelasyon.json` ve `eslestirilmis.json` analiz edilen hasta değerlerini taşır (`veri_surum: 1`). Bu dosyalar `_calisma/` içinde kalır, `sonuc/` klasörüne kopyalanmaz. Eski kayıtla saçılım ya da `--bireysel` istenirse betik "yeniden çalıştırılmalı" diyerek durur (çıkış 2).
- `sonuc_topla`: yeni şekiller kendi analizlerinin numarasıyla gelir (`04_karsilastirma_<g>_sekil_cubuk_*`, `05_korelasyon_<k>_sekil_sacilim_*`, `09_eslestirilmis_<k>_sekil_profil_*` / `_sekil_cubuk_*`).

## 0.10.0 — 2026-12-12

### Yeni
- **Bulgular belgesi** (`/biyoistatistik:bulgular <ad> "tür/klasör,..."`, `bulgular_yaz.py`): araştırmacının seçtiği analizler (tanımlayıcı, karşılaştırma, korelasyon, regresyon, lojistik, eşleştirilmiş, ROC, sağkalım) tek bir Bulgular bölümünde, verilen sırayla ve "(Tablo N)" atıflarıyla yazılır (`bulgular.md`, `bulgular.docx`, `secim.json`). ROC karşılaştırması ve Cox modeli ikinci tablo numarasını alır; `--ilk-tablo` ile numaralandırma kaydırılır.
  - Dil kuralları yayın kılavuzlarından alınmıştır ve betiğin başında kaynaklarıyla listelenmiştir:
    ICMJE Recommendations, "Preparing a Manuscript for Submission" — d.iii Statistics, e Results, f Discussion, h Tables (https://www.icmje.org/recommendations/browse/manuscript-preparation/preparing-for-submission.html);
    Assel M, Sjoberg D, Elders A, ve ark. Guidelines for reporting of statistics for clinical research in urology. J Urol 2019;201(3):595-604 (European Urology, J Urol, Urology ve BJUI istatistik editörlerinin ortak kılavuzu; https://pmc.ncbi.nlm.nih.gov/articles/PMC6600813/).
  - Her bulgu için etki tahmini ve %95 GA p ile birlikte; yüzde mutlak sayıyla; anlamsız sonuçlar tek cümlede tahmin ve p ile, "istatistiksel olarak anlamlı fark saptanmadı" kalıbıyla; regresyon, lojistik ve Cox'ta "ile ilişkiliydi" (neden-sonuç dili yok); sağkalımda olay sayısı ve Kaplan-Meier tahminleri ("12. ayda"); Holm sonucu kayıttaysa çoklu karşılaştırma cümlesi; iç içe parantez yerine köşeli parantez; sayıya ek yok (eksiz kalıplar), geçmiş zaman.
  - Denetim: her paragrafın sayıları yalnızca kendi kaynak tablosunda aranır; metnin tamamı yasak ifade listesine karşı denetlenir (neden-sonuç, "eğilim / anlamlılığa yaklaştı", "fark yoktu / benzerdi", "NS", p=0,000, güven aralığının test gibi kullanımı, değerlendirici sıfatlar, kalıp geçişler, sayıya ek, "istatistiksel olarak" olmadan "anlamlı"). Tablodan gelen değişken ve düzey adları denetimden önce maskelenir ("Anlamlı darlık", "Eğilim skoru" gibi etiketler belgeyi durdurmaz). Bir denetim kalırsa belge yazılmaz (çıkış 1).
  - `--denetle düzeltilmiş.md`: araştırmacının Word'de ya da elle düzelttiği metin aynı kurallarla denetlenir (ondalık virgül noktaya çevrilerek).
  - Seçilmeyen tamamlanmış analizler listelenir (hipotez planındaki bir analiz dışarıda kalırsa görünür olsun).
- `sonuc_topla`: `13_bulgular.docx`; kaynak tablolardan biri belgeden sonra yeniden üretildiyse belge alınmaz, uyarı verilir.

### Düzeltme
- `tablo_yorumla`: Cox'ta B tabloda 0,000 görünürken anlamlı katsayıya "daha düşük hazard" yazılıyordu; artık yön yazılmaz (regresyon ve lojistikteki davranışla aynı).

## 0.9.0 — 2026-12-12

### Yeni
- **Sağkalım analizi** (`/biyoistatistik:sagkalim`): olaya kadar geçen süre.
  - Kaplan-Meier: her grupta n, olay n (%), medyan sağkalım (%95 GA: SPSS KM'nin standart hatasıyla medyan ± 1,96 × SH) ve istenen zamanlarda (`--zamanlar`) sağkalım (%95 GA, log(−log) dönüşümü). Gruplar log-rank (Mantel-Cox) testiyle karşılaştırılır; üç ve daha çok grupta genel test olduğu notta yazılır.
  - Cox orantılı hazard regresyonu (`--cox`): değişkenler birlikte (ENTER), bağlarda Breslow (SPSS COXREG); kategorik değişkende en küçük kod referans (kukla değişkenleri betik kurar); liste bazında silme. HR (%95 GA), olabilirlik oranı ve skor testi. Orantılı hazard varsayımı her parametre için zamana bağlı x × ln(t) terimiyle (SPSS TIME PROGRAM) sınanır; sonuç araştırmacı notunda. EPV<10 uyarısı. Bir kategoride hiç olay yoksa (tam ayrışma) analiz anlamlı mesajla durur.
  - Olay: büyük kodlu düzey varsayılan, `--olay-kod` ile kod ya da etiketle değişir; notta "varsayılan" ya da "araştırmacı belirtti" yazılır.
  - Sayılar SPSS KM ve COXREG çıktısından alınır; `--dogrula` ile her değer (yaşam tablosunun tüm basamakları, medyan ve SE, log-rank, Cox katsayıları, PH testi dahil) Python'da (`sagkalim_istat.py`) bağımsız hesaplanır. Freireich (1963) 6-MP verisinde yayımlanmış değerler birebir elde edilir (log-rank χ² 16,79; medyan 23 ve 8 hafta; HR 4,52).
  - Olayı olmayan grupta SPSS ortalama/medyan tablosunu yazmaz; medyan ve SE Percentiles tablosundan alınır, tabloda "Ulaşılmadı" yazar.
  - Süresi 0 olan hasta varsa ln(t) tanımsız olduğundan orantılı hazard sınaması yapılmaz ve notta yazılır (SPSS bu durumda sessizce bir değer üretiyordu).
- **Kaplan-Meier şekli** (`sekil.py km`): basamak eğrileri, sansür çentikleri, risk altındaki hasta tablosu, lejantta grup n'i, tablodaki log-rank p. Eğri, doğrulanmış yaşam tablosundan çizilir; lejanttaki sayılar `tablo.md` ile denetlenir.
- **HR orman grafiği**: `sekil.py orman` Cox tablosunu da (sagkalim klasörü, `cox.json`) çizer.

### Değişen
- `tablo-yorumla`: sağkalım tabloları için Bulgular metni (grup başına olay sayısı, medyan ve zamanlarda sağkalım, log-rank; Cox'ta HR'ler ilişki diliyle).
- `yontem_topla`: Kaplan-Meier, log-rank, Cox ve orantılı hazard varsayımı sınaması artık "eklentide yok" değil; yalnızca ilgili analiz yapıldıysa metne girebilir (Cox, yalnızca Cox tablosu varsa).
  Schoenfeld artıkları ve yarışan riskler (Fine-Gray) eklentide olmadığı için metinde geçerse her zaman reddedilir; "Mantel-Cox" ve "Cox & Snell" Cox modeli sayılmaz.
- `sonuc_topla`: sağkalım tabloları ve şekilleri `12_sagkalim_<klasör>` adıyla toplanır.
- `hipotez`, `veri-kontrol`, `basla`, `grafik`, `yontem`: sağkalım eklendi.

## 0.8.0 — 2026-12-12

### Yeni
- **Makale şekilleri** (`/biyoistatistik:grafik`). Şekil hiçbir istatistik hesaplamaz; doğrulanmış kayıtlardan çizer ve lejanttaki her sayıyı kaynak `tablo.md` içinde arar (bulunmazsa şekil yazılmaz, çıkış 1).
  - ROC eğrisi (`sekil.py roc`): her belirteç tablo 1'deki gibi kendi tam verisiyle; Youden kesim noktası dolu nokta; lejantta AUC (%95 GA) tablodaki biçimle. Eğri koordinatları SPSS `Coordinates of the ROC Curve` tablosundan alınır ve `roc.json` içine yazılır; `--dogrula` ile Python'daki aday kesim noktalarıyla nokta nokta karşılaştırılır.
  - Kutu grafiği (`kutu.py`): medyan, Ç1, Ç3, min ve maks SPSS EXAMINE'den (çeyreklikler tablolarla aynı HAVERAGE tanımı; SPSS'in kendi kutu grafiği Tukey menteşelerini kullanır, bu yüzden SPSS grafiği kullanılmaz). Bıyıklar Ç1 − 1,5 × ÇAA ile Ç3 + 1,5 × ÇAA içindeki en uç gözlem; dışındakiler içi boş daire. `--noktalar` ile tek tek gözlemler. Grup değişkeni isteğe bağlı (en çok 8 düzey).
  - Orman grafiği (`sekil.py orman`): lojistik regresyon tablosundaki OR (%95 GA) ve p, log ölçek; kategorik değişkenler referans başlığıyla. Tablodaki her OR ve GA kayıtla karşılaştırılır.
  - Çıktılar: 600 dpi PNG ve TIFF (LZW; Windows'ta hazır gelen PowerShell/System.Drawing ile, kurulum gerekmez), SVG (vektör) ve "Şekil N." başlığı + açıklamalı Word dosyası (geri okunarak denetlenir). Türkçe ya da İngilizce (`--dil en`), ondalık virgül/nokta, renk körlüğüne uygun palet + çizgi desenleri ya da `--gri`.

### Düzeltilen
- `sonuc_topla`: temizlikte yalnızca `0N_` ile başlayan kopyalar siliniyordu; `10_roc_*` gibi iki rakamlı numaralı eski kopyalar `sonuc/` içinde kalıyordu. Artık iki rakam + `_` ile başlayan tüm kopyalar yenilenir.
- `hipotez`: tanı testi ve önce-sonra tasarımı için bayat kalan "eklentide yok" satırı kaldırıldı; analizlerin yapılıp yapılmadığı kontrolüne `eslestirilmis` ve `roc` klasörleri eklendi.

### Değişen
- `sonuc_topla`: şekiller ilgili analizin numarasıyla toplanır (`10_roc_<klasör>_sekil.*`, `11_kutu_<klasör>_sekil_<değişken>.*`); kaynak kayıttan eski şekil alınmaz, uyarılır.
- `roc.json`: belirteç başına `egri` (kesim, duyarlılık, özgüllük) ve `durum_baslik`.

## 0.7.0 — 2026-12-11

### Yeni
- **ROC analizi** (`/biyoistatistik:roc`): bir ya da daha fazla sayısal belirtecin ikili bir durumu (hastalık var/yok) ayırt etme gücü.
  - Her belirteç kendi tam verisiyle analiz edilir: AUC, %95 GA (DeLong), AUC=0.5 için p.
  - Kesim noktası Youden indeksine göre seçilir (eşitlikte duyarlılığı yüksek olan); duyarlılık, özgüllük, PPV, NPV verilir.
  - İki ya da daha fazla belirteçte AUC'ler, tüm belirteçleri olan ortak hastalarda DeLong testiyle ikili karşılaştırılır (ikinci tablo).
  - Yön (büyük ya da küçük değer pozitif) ve pozitif durum araştırmacıdan alınır. Belirtilmezse büyük değer ve büyük kodlu düzey pozitif kabul edilir ve notta "varsayılan" yazılır. AUC<0.5 çıkarsa yön kendiliğinden çevrilmez, notta uyarılır.
  - Sayılar SPSS 27 `ROC ANALYSIS` komutundan alınır. Bu komut tek değişkende DeLong dışı bir standart hata verdiği için her belirteç kendi kopyasıyla eşleştirilmiş tasarımda çalıştırılır; böylece tablo 1 ve tablo 2 aynı (DeLong) yöntemi kullanır. `--dogrula` ile her sayı Python'da (`roc_istat.py`) bağımsız hesaplanır.
  - GA 0–1 dışına taşarsa tabloda sınırda gösterilir ve notta yazılır; tam ayırmada (standart hata 0) GA "–" gösterilir.
  - Holm sonucu (belirteçler ve karşılaştırmalar için ayrı) araştırmacı notunda, `p_holm` JSON'da.
  - Belirteçler farklı hastalarda ölçülmüşse (ortak hasta yok) karşılaştırma atlanır ve notta yazılır. SPSS komutu çalışmazsa (ör. SPSS 25) betik çıkış 2 ile anlamlı mesaj verir.
  - Gereksinim: SPSS 26 ve üstü (`ROC ANALYSIS` 26.0'da geldi). Diğer analizler 25 ile çalışır.

### Değişen
- Eşleştirilmiş ve ROC betikleri, veride kendi çalışma değişkenleriyle aynı adlı bir değişken varsa (ör. `E1_1`, `K1`) sessizce üzerine yazmak yerine durur.
- `tablo-yorumla`: ROC tabloları için Bulgular metni (AUC, kesim noktası ve o noktadaki ölçütler; anlamsız belirteçler toplu cümlede; AUC karşılaştırmaları).
- `yontem_topla`: ROC analizi yapıldıysa ROC analizi, DeLong yöntemi ve Youden indeksi yöntem metnine girebilir; yapılmadıysa metinde geçerse reddedilir.
- `sonuc_topla`: ROC tabloları `10_roc_<klasör>` adıyla toplanır.
- `hipotez`, `veri-kontrol`, `basla`: tanı testi analizi artık "yok" değil.

## 0.6.0 — 2026-12-11

### Yeni
- **Eşleştirilmiş / tekrarlı ölçüm karşılaştırması** (`/biyoistatistik:eslestirilmis`): aynı hastada iki ya da daha fazla zaman. Hangi sütunların aynı ölçümün zamanları olduğunu araştırmacı söyler; adlardan kendiliğinden eşleştirme yapılmaz. Veri geniş (her zaman ayrı sütun) ya da uzun (her hasta-zaman bir satır; SPSS CASESTOVARS ile hasta başına tek satıra çevrilir) olabilir. Uzun biçimde zaman sırası kod sırasından alınmaz; araştırmacı `--zamanlar` ile etiketleri kronolojik sırayla verir.
  - İki zaman, sayısal: tam veri n<10 ise Wilcoxon işaretli sıralar; aksi halde farkların (sonraki − önceki) Shapiro-Wilk p≥0,05 ise eşleştirilmiş t, değilse Wilcoxon. Fark %95 GA (t) ya da medyan (Ç1–Ç3) olarak verilir; etki büyüklüğü d_z ve Hedges g (%95 GA) ya da r=|Z|/√n.
  - İki zaman, kategorik: 2×2'de McNemar (her zaman kesin binom), daha çok düzeyde McNemar-Bowker. Zamanlardaki kategoriler değer etiketiyle eşleştirilir; etiketler uyuşmazsa analiz durur.
  - Üç ve daha fazla zaman: her zamanda Shapiro-Wilk p≥0,05 ve n≥10 ise tekrarlı ölçümler ANOVA (Mauchly p<0,05 ise Greenhouse-Geisser; ikili karşılaştırma Bonferroni düzeltmeli eşleştirilmiş t; η²p), değilse Friedman (Dunn-Bonferroni; Kendall W). İkili kategoriklerde Cochran Q (Bonferroni); çok düzeyli kategorik atlanır ve notta belirtilir.
  - Eksik veri: her ölçümde tüm zamanlarda dolu olan hastalar analiz edilir, dışlanan sayısı araştırmacı notunda. Holm sonucu araştırmacı notunda, `p_holm` JSON'da.
  - `--dogrula` ile her sayı (Mauchly, GG epsilon, ikili karşılaştırmalar dahil) Python'da bağımsız hesaplanır (`eslesik_istat.py`).
- **Uzun biçimli veri kontrolü**: `karar_uret.py --zaman <sütun>` aynı hastanın farklı zamanlardaki satırlarını tekrar saymaz; yalnızca aynı hasta-zaman tekrarı sorun sayılır. Zaman sütunu `plan.json` içine yazılır. `degisken_ozet` kimlik tekrar ediyorsa verinin uzun biçimde olabileceğini not eder.

### Değişen
- `tablo-yorumla`: eşleştirilmiş tablolar için Bulgular metni (iki zamanda yön ve fark; üç ve daha fazla zamanda anlamlı ikili zaman çiftleri).
- `yontem_topla`: eşleştirilmiş testler kullanıldıysa yöntem metnine girebilir (eşleştirilmiş t, Wilcoxon işaretli sıralar, McNemar, McNemar-Bowker, Cochran Q, Friedman, tekrarlı ölçümler ANOVA, Mauchly, Greenhouse-Geisser, Kendall W). "Wilcoxon sıra toplamı" Mann-Whitney sayılır; tekrarlı ölçümler ANOVA tek yönlü ANOVA sayılmaz.
- `sonuc_topla`: eşleştirilmiş tablolar `09_eslestirilmis_<klasör>` adıyla toplanır.
- `hipotez`, `veri-kontrol`, `basla`: tekrarlı ölçüm analizleri artık "yok" değil; veri-kontrol uzun biçimi araştırmacıya sorar.

## 0.5.0 — 2026-12-11

### Yeni
- **Hipotez ve analiz planı** (`/biyoistatistik:hipotez`): verisi hazır ama hipotezi net olmayan araştırmacı için. Çalışmanın konusunu, tasarımını ve amacını sorar; değişkenlerin yapısına bakarak bir ana ve en çok beş yan hipotez adayı, analiz türü ve uygulanabilirlik notu (grup başına n, EPV, eksik veri) önerir. Onaylanan plan tarihiyle `hipotezler.md` dosyasına yazılır; var olan plan değiştirilirse eskisi silinmez, tarihli revizyon eklenir. Test çalıştırmaz; ortalama, dağılım ya da iki değişken arasındaki ilişkiyi göstermez.
- **Değişken özeti** (`degisken_ozet.py`): Excel'i `karar_uret.py` ile aynı kurallarla okur, hiçbir dosya yazmaz. Değişken tipleri, kategorik düzeylerin n'i, boş / eksik kodu / tespit sınırı sayıları ve tekrar eden kimlikli satır sayısı (ham veri, temizlik öncesi). `--grup` ile her grup düzeyinde diğer değişkenlerin kaç olguda dolu olduğu sayılır; düzeyler grupla çaprazlanmaz. Kimlik, kişisel veri ve serbest metin değerleri gösterilmez.

- **Yöntem metni** (`/biyoistatistik:yontem`): yapılmış analizlerin kayıtlarından (tablo dipnotları, araştırmacı notları, hipotez planı, veri temizliği kararları) makalenin "İstatistiksel analiz" alt başlığını Türkçe ve/veya İngilizce yazar; dil araştırmacıya sorulur. Yalnızca fiilen kullanılan testler anlatılır, sonuç sayısı ve doğrulama cümlesi yazılmaz. `yontem_topla.py` kaydı çıkarır (dosya yazmaz) ve `--denetle` ile metinde adı geçen her yöntemi kayıtla karşılaştırır: projede kullanılmamış (ör. hiç seçilmemiş Welch ANOVA) ya da eklentide olmayan (ör. Wilcoxon, adımsal seçim, eksik veri ataması) bir yöntem geçerse metin kabul edilmez. Denetim Word'ün uzun tire ve kıvrık kesme işaretini de tanır (Kruskal–Wallis, Fisher’s). "Hipotezler analizlerden önce belirlendi" cümlesi yalnızca plan tarihi ilk analiz tablosundan önceyse yazılır; `hipotez` analizler yapıldıktan sonra çağrılırsa plana bunu açıkça not eder. Word dosyası `sonuc/` içinde `08_yontem.docx` (İngilizce `08_yontem_en.docx`) olarak toplanır.

### Değişen
- `basla`: hipotezlerin hazır olup olmadığını sorar; hazır değilse `hipotez`, hazırsa `veri-kontrol` adımını önerir.
- `veri-kontrol`: `hipotezler.md` varsa hipotezleri yeniden sormaz, planı gösterip onaylatır. Kendi yazdığı plan da aynı biçimdedir (tarih ve revizyon bölümüyle).
- Betik kuralı netleşti: veriye dokunan her iş yalnızca eklentinin betikleriyle yapılır; veriye dokunmayan işlerde (açıklama, yöntem metni) asistan serbesttir.
- Korelasyon tablosu: p'deki dipnot artık yapılan analizi söylüyor ("Pearson korelasyon analizi (katsayı: r)", "Spearman sıra korelasyon analizi (katsayı: ρ)").

### Düzeltilen
- README 0.4.0 ile uyumlu hale getirildi: regresyon ve lojistik komut tablosunda ve klasör düzeninde; "Planlanan" listesinden çıkarıldı.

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

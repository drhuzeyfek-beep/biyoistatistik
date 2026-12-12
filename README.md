# Biyoistatistik eklentisi (Claude Code)

SPSS ile tıbbi veri analizi için skill paketi. Her adım kayıt bırakır. Tablolardaki sayılar SPSS çıktısından alınır; istenirse (`--dogrula`) her değer Python'da SPSS'ten bağımsız olarak yeniden hesaplanıp karşılaştırılır ve tek bir uyumsuzlukta yayın tablosu yazılmaz.

İlk kez kullanacaksanız önce `KULLANIM_KILAVUZU.txt` dosyasını okuyun (Not Defteri'nde açılır; kurulum, veri hazırlığı, adım adım kullanım, çıktılar, SPSS/jamovi farkları).

Veriye dokunan her iş (okuma, sayma, temizleme, analiz) yalnızca eklentinin betikleriyle yapılır; asistan veri için kendi kodunu yazmaz. Veriye dokunmayan işlerde (açıklama, yöntem metni, hipotez cümlesi) serbesttir.

## Gereksinimler
- Windows, IBM SPSS Statistics 25 veya üstü (Python entegrasyonu ile birlikte); ROC analizi için 26 veya üstü (`ROC ANALYSIS` komutu); sağkalım analizi için SPSS Advanced Statistics modülü (`KM`, `COXREG`)
- Şekiller (PNG/TIFF) Windows'ta hazır gelen PowerShell ve System.Drawing ile çizilir; ek kurulum gerekmez. PowerShell çalışmazsa SVG yine yazılır.
- SPSS farklı bir yerde kuruluysa `SPSS_PYTHON` ortam değişkenine `...\Statistics\<sürüm>\Python3\python.exe` yolunu yazın.

### Deneysel: SPSS olmadan (jamovi motoru)
SPSS'i olmayan kullanıcı için ücretsiz [jamovi](https://www.jamovi.org) (2.7 ile denendi) kurulduktan sonra `plugins/biyoistatistik/ortak/motor_kur.sh` bir kez çalıştırılır: jamovi'nin içindeki R ve Python kullanıcı klasörüne kopyalanır (yaklaşık 300 MB, internet ve paket kurulumu gerekmez). Bu sürümde jamovi motoruyla **veri temizleme, tanımlayıcı istatistikler, iki grup ve çok grup karşılaştırması, korelasyon, regresyon, lojistik regresyon, eşleştirilmiş ölçümler, kutu grafiği, ROC analizi, sağkalım analizi ve şekiller** yapılabilir, yani akışın tamamı SPSS'siz yürür. Bilgisayarda SPSS ve jamovi ikisi de varsa temizleme adımında hangisinin kullanılacağı sorulur; tablodaki her değer jamovi'den alınır ve Python'da bağımsız olarak yeniden hesaplanır. Çeyreklik tanımı, Mann-Whitney ve Wilcoxon p, etki büyüklüğü ve Friedman sonrası ikili karşılaştırma jamovi kuralıyladır; lojistikte Hosmer-Lemeshow verilmez; ROC'ta DeLong değerleri (AUC'nin GA'sı, p, karşılaştırmalar) yalnız Python'la hesaplanır; sağkalımda medyanın GA'sı R yöntemiyle (Brookmeyer-Crowley) verilir. Bunların hepsi tablo notunda yazar.

## Kurulum
Claude Code oturumunda:

```
/plugin marketplace add drhuzeyfek-beep/biyoistatistik
/plugin install biyoistatistik@biyoistatistik-araclari
```

## Komutlar
Sırayla kullanılır: önce hipotezler ve analiz planı (hipotezi net değilse `hipotez`, değilse veri kontrolünün ilk adımı), sonra kontrol, temizleme ve analiz.

Başlamak için `/biyoistatistik:basla` yazın. Bu komut işleyişi kısaca anlatır, çalışılacak Excel dosyasını belirler, önceki çalışma varsa nereden devam edileceğini sorar, hipotezlerin hazır olup olmadığına göre `hipotez` ya da `veri-kontrol` adımını önerir. Akış yalnızca bu komutla ya da beceri kullanımı açıkça istendiğinde başlar (ör. "skill kullanarak istatistik yapalım"). Eklentinin anılmadığı genel istatistik isteklerinde beceriler devreye girmez.

| Komut | Ne yapar |
|---|---|
| `/biyoistatistik:basla [veri.xlsx]` | Giriş noktası. İşleyişi kısaca anlatır, veri dosyasını belirler, `analiz/<ad>/` altında önceki çalışma varsa nereden devam edileceğini sorar ve onayla `hipotez` ya da `veri-kontrol` adımına geçer. Veriye dokunmaz |
| `/biyoistatistik:hipotez veri.xlsx` | Verisi hazır ama hipotezi net olmayan araştırmacı için. Çalışmanın konusunu, tasarımını ve amacını sorar; `degisken_ozet.py` ile değişkenlerin tipini, kategorik düzeylerin n'ini, boş ve eksik kodu sayılarını (ham veri, temizlik öncesi) çıkarır. Buna göre bir ana ve en çok beş yan hipotez adayı, analiz türü ve uygulanabilirlik notu (grup başına n, EPV, eksik veri) önerir; onaylanan planı tarihiyle `analiz/<ad>/hipotezler.md` dosyasına yazar. Test çalıştırmaz; ortalama, dağılım ya da iki değişken arasındaki ilişkiyi göstermez (hipotez sonuca bakılarak kurulmasın diye). Var olan plan değiştirilirse eskisi silinmez, tarihli revizyon eklenir |
| `/biyoistatistik:veri-kontrol veri.xlsx` | `hipotezler.md` varsa planı gösterip onaylatır; yoksa önce ana ve yan hipotezleri sorar, her hipotez için uygun analizi önerir (eklentide olmayanları "yok" diye belirtir) ve onaylanan planı `analiz/<ad>/hipotezler.md` dosyasına yazar. Sonra veriyi tarar, `analiz/<ad>/_calisma/kontrol/kararlar.csv` karar listesini ve `plan.json` dosyasını üretir; her sorunlu hücre için kararı kullanıcıya sorar ve cevabı `karar_yaz.py` ile listeye yazar |
| `/biyoistatistik:veri-temizle <ad>` | Doldurulmuş kararları uygular, `analiz/<ad>/_calisma/temiz/temiz.sav` üretir |
| `/biyoistatistik:tanimlayici <ad> [grup]` | Tanımlayıcı istatistik tablosu (ortalama ± SS, medyan (Ç1–Ç3), min–maks, n (%)) ve normallik tablosu (Shapiro-Wilk ve Kolmogorov-Smirnov); istenirse gruba göre kolonlu. Yöntem notları ve kaynak/doğrulama satırı tablonun üstündeki araştırmacı notunda, makaleye girecek kısa dipnotlar tablonun altındadır |
| `/biyoistatistik:karsilastirma <ad> <grup>` | Grup karşılaştırması ve yayın tablosu (`tablo.md`). İki grup: Student/Welch t, Mann-Whitney U, ki-kare, Fisher, Fisher-Freeman-Halton. Üç ve daha fazla grup: ANOVA, Welch ANOVA, Kruskal-Wallis; ikili karşılaştırma Tukey HSD, Games-Howell ya da Dunn-Bonferroni; R×C ki-kare ya da Fisher-Freeman-Halton |
| `/biyoistatistik:korelasyon <ad> [v1,v2,...]` | Sayısal değişken çiftleri arasında korelasyon tablosu (`tablo.md`). Sabit kural: çiftte n≥10 ve iki değişken de Shapiro-Wilk p≥0,05 ise Pearson, aksi halde Spearman; eksik veri çift bazında dışlanır, Holm sonucu araştırmacı notunda |
| `/biyoistatistik:regresyon <ad> <bağımlı> <x1,x2,...>` | Çoklu doğrusal regresyon (OLS, ENTER) tablosu (`tablo.md`). Bağımlı değişken sayısal olmalı; açıklayıcıları araştırmacı seçer, otomatik değişken seçimi yapılmaz. Kategorik açıklayıcılarda en küçük kodlu düzey referanstır; eksik veri liste bazında dışlanır. Varsayım uyarıları (artık normalliği, Durbin-Watson, VIF>5, parametre başına 10'dan az olgu) araştırmacı notunda |
| `/biyoistatistik:lojistik <ad> <bağımlı> <x1,x2,...>` | İkili lojistik regresyon (ENTER) tablosu (`tablo.md`): B, SH, Wald, p, OR (%95 GA); model satırında omnibus χ², −2LL, Cox & Snell ve Nagelkerke R², Hosmer-Lemeshow, doğru sınıflama yüzdesi. Bağımlı değişken iki düzeyli olmalı, büyük kodlu düzey olay kabul edilir; `--dogrula` Python'da IRLS ile yapılır. Varsayım uyarıları (EPV<10, anlamlı Hosmer-Lemeshow, VIF>5) araştırmacı notunda |
| `/biyoistatistik:eslestirilmis <ad>` | Aynı hastada iki ya da daha fazla zamanın karşılaştırması (`tablo.md`). Hangi sütunların aynı ölçümün zamanları olduğunu araştırmacı söyler; veri geniş (her zaman ayrı sütun) ya da uzun (her hasta-zaman bir satır, `--uzun <zaman>`; zaman sırasını araştırmacı `--zamanlar` ile açıkça verir, kod sırası kullanılmaz) olabilir. İki zaman: eşleştirilmiş t ya da Wilcoxon işaretli sıralar (farkların Shapiro-Wilk sonucuna göre; n<10 ise Wilcoxon), McNemar (kesin binom) ya da McNemar-Bowker; fark (sonraki − önceki) %95 GA ile. Üç ve daha fazla zaman: tekrarlı ölçümler ANOVA (Mauchly, ihlalde Greenhouse-Geisser; ikili karşılaştırma Bonferroni) ya da Friedman (Dunn-Bonferroni), ikili kategoriklerde Cochran Q. Etki büyüklüğü d / g, r, η²p, Kendall W. Eksik veri: her ölçümde tüm zamanlarda dolu olan hastalar |
| `/biyoistatistik:roc <ad>` | Tanı testi: bir ya da daha fazla sayısal belirtecin ikili bir durumu ayırt etme gücü (`tablo.md`). Her belirteç kendi tam verisiyle: AUC, %95 GA (DeLong), AUC=0.5 için p; Youden indeksine göre kesim noktası (eşitlikte duyarlılığı yüksek olan), duyarlılık, özgüllük, PPV, NPV. İki ya da daha fazla belirteçte ikinci tablo: tüm belirteçleri olan ortak hastalarda AUC farkı (%95 GA) ve DeLong testi. Yön (büyük ya da küçük değer pozitif) ve pozitif durum araştırmacıdan alınır; belirtilmezse büyük değer ve büyük kodlu düzey pozitif kabul edilir ve notta "varsayılan" yazılır. AUC<0.5 ise yön kendiliğinden çevrilmez, uyarılır |
| `/biyoistatistik:sagkalim <ad>` | Sağkalım (olaya kadar geçen süre): Kaplan-Meier ile her grupta n, olay n (%), medyan sağkalım (%95 GA) ve istenen zamanlarda sağkalım (%95 GA, log(−log)); gruplar log-rank testiyle karşılaştırılır. İstenirse Cox orantılı hazard regresyonu (ENTER, Breslow; kategorik değişkende en küçük kod referans; liste bazında silme): HR (%95 GA), model olabilirlik oranı testi; orantılı hazard varsayımı her parametre için zamana bağlı x × ln(t) terimiyle sınanır (araştırmacı notunda). Süre, olay ve olay düzeyi araştırmacıdan alınır; belirtilmezse büyük kodlu düzey olay kabul edilir. EPV<10, küçük grup ve medyana ulaşılmaması notta |
| `/biyoistatistik:grafik <ad> <tür>` | Makale şekilleri, doğrulanmış kayıtlardan: ROC eğrisi (`roc.json`; her belirteç kendi tam verisiyle, Youden noktası işaretli, lejantta tablodaki AUC (%95 GA)), kutu grafiği (`kutu.py`: medyan ve Ç1–Ç3 tablolarla aynı HAVERAGE tanımıyla SPSS EXAMINE'den; bıyıklar 1,5 × ÇAA; istenirse tek tek gözlemler), Kaplan-Meier eğrileri (`sagkalim.json`; sansür çentikleri, risk altındaki hasta tablosu, tablodaki log-rank p), OR ya da HR orman grafiği (lojistik ya da Cox tablosundan, log ölçek), saçılım grafiği (korelasyon çifti; nokta sayısı tablodaki n ile denetlenir, katsayı ve p tablodan), yüzde çubuk grafiği (karşılaştırma ya da eşleştirilmiş analizdeki kategorik değişkenler; n (%) tablodan olduğu gibi), önce-sonra grafiği (eşleştirilmiş sayısal ölçümler; ortalama ± SS ya da medyan (Ç1–Ç3) tablodaki gibi, istenirse hasta çizgileri). Her şekil 600 dpi PNG ve TIFF (LZW), SVG ve başlık + açıklamalı Word (`sekil_*.docx`). Lejanttaki her sayı kaynak `tablo.md` içinde aranır; bulunmazsa şekil yazılmaz. Türkçe/İngilizce (`--dil en`), ondalık virgül/nokta, gri tonlu (`--gri`) seçenekleri. İstenirse şekiller ilgili analizin tablo Word dosyasına (`tablo.docx`) tablonun altına, başlık ve açıklamasıyla eklenir (`tablo_hazirla.py --sekiller` / `--sekil`; tablodan eski şekil eklenmez) |
| `/biyoistatistik:bulgular <ad> <tür/klasör,...>` | Seçilen analizlerin doğrulanmış tablolarından makalenin Bulgular bölümü tek belgede (`bulgular.md`, `bulgular.docx`), araştırmacının verdiği sırayla ve "(Tablo N)" atıflarıyla. Dil kuralları ICMJE önerileri ve Assel ve ark. 2019 istatistik raporlama kılavuzundan: etki tahmini + %95 GA + p, yüzde mutlak sayıyla, anlamsız sonuç "istatistiksel olarak anlamlı fark saptanmadı", eğilim / neden-sonuç / abartı dili ve sayıya ek yok. Her paragrafın sayıları kendi tablosuyla denetlenir; elle düzeltilen metin `--denetle` ile yeniden denetlenir. Seçilen analizlerden şekli henüz çizilmemiş olanlar listelenir ve araştırmacıya çizilip çizilmeyeceği sorulur |
| `/biyoistatistik:tablo-yorumla <ad> <klasör>` | Doğrulanmış tablodan (`tablo.md` / `tanimlayici.md`) Bulgular metni (`yorum.md`, `yorum.docx`; Word'de yorumun altında ilgili tablo dipnotlarıyla yer alır ve geri okunarak doğrulanır). Anlamlılık düzeltilmemiş p<0,05 ile değerlendirilir; Holm sonrası anlamlılığını yitirenler araştırmacı notundan okunup ayrıca belirtilir. Metindeki her sayı tabloyla denetlenir, klinik yorum eklenmez |
| `/biyoistatistik:editor <ad> <makale.docx>` | Araştırmacının yazdığı makalenin tamamını (Özet, Giriş, Yöntem, Bulgular, Tartışma, Sonuç) editör / istatistik hakemi gözüyle değerlendirir. Önce `makale_denetle.py` mekanik denetim yapar: Bulgular, makale tabloları ve Özet'in bulgular kısmındaki sayılar doğrulanmış tablolarla, Yöntem'deki test adları kayıtla karşılaştırılır (KESİN); yuvarlama, Özet/Sonuç'ta gövdede olmayan sayı, atıfsız Tartışma sayısı, neden-sonuç / eğilim / "fark yok" dili, raporlanmamış analiz ve tablo atıf düzeni SOR olarak listelenir. Sonra asistan sabit bir kontrol listesiyle (amaç-sonuç zinciri, verinin ötesine geçen iddia, özet-gövde uyumu, kısıtlılıklar, STROBE / CONSORT / STARD) okur ve paragraf kimlikli, alıntılı bir değerlendirme yazar (`_calisma/editor/<makale>/`). Makaleyi yeniden yazmaz, yeni analiz önermez, kaynakları doğrulamaz; İngilizce makalede dil kalıbı denetimi yapılmaz |
| `/biyoistatistik:yontem <ad>` | Yapılmış analizlerin kayıtlarından (tablo dipnotları, araştırmacı notları, hipotez planı, veri temizliği kararları) makalenin "İstatistiksel analiz" alt başlığını Türkçe ve/veya İngilizce yazar (`yontem.md`, `yontem.docx`; İngilizce `yontem_en.*`). Yalnızca fiilen kullanılan testler anlatılır, sonuç sayısı yazılmaz. `yontem_topla.py --denetle` metinde adı geçen her yöntemi kayıtla karşılaştırır; projede kullanılmamış ya da eklentide olmayan bir yöntem (ör. hiç kullanılmamış Welch ANOVA, adımsal seçim) geçerse metin kabul edilmez |

Karşılaştırma tablolarında:
- Test, sabit bir kurala göre seçilir (Shapiro-Wilk, Levene, beklenen değerler). p hücresindeki dipnot harfi testi gösterir ve tablonun altında açıklanır; seçim kuralının gerekçesi tablonun üstündeki araştırmacı notundadır (Word/Excel'e aktarılmaz).
- Etki büyüklüğü verilir (Cohen's d / Hedges' g, r, OR, η², ε², Cramér V).
- Tabloda düzeltilmemiş `p` verilir. Değişkenler arası çoklu karşılaştırma için Holm (1979) sonucu araştırmacı notunda yazılır (anlamlılığını yitiren değişkenler); düzeltilmiş değerler `karsilastirma.json` içinde `p_holm` alanındadır.

Eşleştirilmiş karşılaştırmada da Holm sonucu araştırmacı notunda, düzeltilmiş değerler `eslestirilmis.json` içindedir. Regresyon ve lojistik regresyonda Holm düzeltmesi uygulanmaz.

ROC'ta Holm sonucu (belirteçler ve karşılaştırmalar için ayrı) araştırmacı notunda, düzeltilmiş değerler `roc.json` içindedir. Cox modelinde Holm uygulanmaz.

Eklentide olmayanlar (hipotez adımı bunları "yok" olarak gösterir): alt grup içinde tekrarlı ölçüm (karma model), yarışan riskler ve zamana bağlı değişkenli Cox, ANCOVA, uyum analizleri (kappa, ICC).

## Klasör düzeni (proje içinde)
Her veri dosyası (proje) kendi klasöründedir. Açılacak dosyalar `sonuc/` içinde, ara dosyalar `_calisma/` içindedir.

```
analiz/<veri_adi>/
├── hipotezler.md                   ana/yan hipotezler ve onaylanan analiz planı, tarihli (hipotez ya da veri-kontrol Adım 0)
├── sonuc/                          kullanıcının açacağı dosyaların kopyaları (sonuc_topla.py)
│   ├── 01_orijinal_<veri>.xlsx       orijinal Excel (değiştirilmemiş kopya)
│   ├── 02_temiz_veri.sav             temizlenmiş veri, 02_temizleme_*.txt/.sps
│   ├── 03_tanimlayici_<g>.docx/.xlsx/_spss.spv/_yorum.docx
│   ├── 04_karsilastirma_<g>.docx/.xlsx/_spss.spv/_yorum.docx, 04_karsilastirma_<g>_sekil_cubuk_<değişken>.*
│   ├── 05_korelasyon_<klasör>.docx/.xlsx/_spss.spv/_yorum.docx, 05_korelasyon_<klasör>_sekil_sacilim_<x>_<y>.*
│   ├── 06_regresyon_<klasör>.docx/.xlsx/_spss.spv/_yorum.docx
│   ├── 07_lojistik_<klasör>.docx/.xlsx/_yorum.docx
│   ├── 08_yontem.docx / 08_yontem_en.docx   İstatistiksel analiz (yöntem) metni
│   ├── 09_eslestirilmis_<klasör>.docx/.xlsx/_spss.spv/_yorum.docx, 09_eslestirilmis_<klasör>_sekil_profil_<ölçüm>.*, _sekil_cubuk_<ölçüm>.*
│   ├── 10_roc_<klasör>.docx/.xlsx/_spss.spv/_yorum.docx, 10_roc_<klasör>_sekil.png/.tif/.svg/.docx
│   ├── 11_kutu_<klasör>_sekil_<değişken>.png/.tif/.svg/.docx
│   ├── 12_sagkalim_<klasör>.docx/.xlsx/_spss.spv/_yorum.docx, 12_sagkalim_<klasör>_sekil_km.*, _sekil_orman.*
│   ├── 13_bulgular.docx                     Seçilen analizlerin Bulgular bölümü (tek belge)
│   └── icerik.txt                    her dosyanın açıklaması
└── _calisma/                       betiklerin ara dosyaları
    ├── kontrol/                      kararlar.csv, plan.json, minmax_raporu.txt, bilgi.txt
    ├── temiz/                        temiz.sav, temizle.sps, degisiklikler.txt
    ├── tanimlayici/<grup|toplam>/    tanimlayici.md, *.csv, tanimlayici.sps, dogrulama.txt, spss_cikti.spv, yorum.md/.docx
    ├── karsilastirma/<grup>/         tablo.md, *.json, *.xml, spss_cikti.spv, yorum.md/.docx, sekil_cubuk_*.*
    ├── korelasyon/<tum|v1_v2>/       tablo.md, korelasyon.json (hasta değerleri dahil), *.xml, spss_cikti.spv, yorum.md/.docx, sekil_sacilim_*.*
    ├── regresyon/<y>__<x1_x2>/       tablo.md, regresyon.json, *.xml, spss_cikti.spv, yorum.md/.docx
    ├── lojistik/<y>__<x1_x2>/        tablo.md, lojistik.json, lojistik.xml, yorum.md/.docx
    ├── eslestirilmis/<klasör>/       tablo.md, eslestirilmis.json (hasta değerleri dahil), e_*.xml, spss_cikti.spv, yorum.md/.docx, sekil_profil_*.*, sekil_cubuk_*.*
    ├── roc/<klasör>/                 tablo.md, roc.json (eğri koordinatları dahil), r_*.xml, spss_cikti.spv, yorum.md/.docx, sekil_roc.*
    ├── kutu/<klasör>/                kutu.json, k_*.xml, spss_cikti.spv, sekil_kutu_<değişken>.*
    ├── sagkalim/<klasör>/            tablo.md, sagkalim.json, cox.json, km.xml, cox.xml, ph_*.xml, spss_cikti.spv, yorum.md/.docx, sekil_km.*, sekil_orman.*
    ├── bulgular/                     bulgular.md, bulgular.docx, secim.json (seçilen analizler ve tablo numaraları)
    └── yontem/                       yontem.md/.docx, yontem_en.md/.docx
```

`sonuc/` her toplamada yeniden kurulur; iki rakam ve `_` ile başlayan dosyalar (ör. `04_`, `10_`) ve `icerik.txt` silinip yazılır, başka dosyalara dokunulmaz. Tablodan eski Word/Excel, yorum ya da şekil dosyası kopyalanmaz, uyarı verilir.


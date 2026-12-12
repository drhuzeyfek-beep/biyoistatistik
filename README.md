# Biyoistatistik eklentisi (Claude Code)

SPSS ile tıbbi veri analizi için skill paketi. Her adım kayıt bırakır. Tablolardaki sayılar SPSS çıktısından alınır; istenirse (`--dogrula`) her değer Python'da SPSS'ten bağımsız olarak yeniden hesaplanıp karşılaştırılır ve tek bir uyumsuzlukta yayın tablosu yazılmaz.

## Gereksinimler
- Windows, IBM SPSS Statistics 25 veya üstü (Python entegrasyonu ile birlikte)
- SPSS farklı bir yerde kuruluysa `SPSS_PYTHON` ortam değişkenine `...\Statistics\<sürüm>\Python3\python.exe` yolunu yazın.

## Kurulum
Claude Code oturumunda:

```
/plugin marketplace add drhuzeyfek-beep/biyoistatistik
/plugin install biyoistatistik@biyoistatistik-araclari
```

## Komutlar
Sırayla kullanılır: önce hipotezler ve analiz planı (veri kontrolünün ilk adımı), sonra kontrol, temizleme ve analiz.

Başlamak için `/biyoistatistik:basla` yazın. Bu komut işleyişi kısaca anlatır, çalışılacak Excel dosyasını belirler, önceki çalışma varsa nereden devam edileceğini sorar ve onay alınca veri kontrolüne geçer. Akış yalnızca bu komutla ya da beceri kullanımı açıkça istendiğinde başlar (ör. "skill kullanarak istatistik yapalım"). Eklentinin anılmadığı genel istatistik isteklerinde beceriler devreye girmez.

| Komut | Ne yapar |
|---|---|
| `/biyoistatistik:basla [veri.xlsx]` | Giriş noktası. İşleyişi kısaca anlatır, veri dosyasını belirler, `analiz/<ad>/` altında önceki çalışma varsa nereden devam edileceğini sorar ve onayla `veri-kontrol` adımına geçer. Veriye dokunmaz |
| `/biyoistatistik:veri-kontrol veri.xlsx` | Önce ana ve yan hipotezleri sorar, her hipotez için uygun analizi önerir (eklentide olmayanları "yok" diye belirtir) ve onaylanan planı `analiz/<ad>/hipotezler.md` dosyasına yazar. Sonra veriyi tarar, `analiz/<ad>/_calisma/kontrol/kararlar.csv` karar listesini ve `plan.json` dosyasını üretir; her sorunlu hücre için kararı kullanıcıya sorar ve cevabı `karar_yaz.py` ile listeye yazar |
| `/biyoistatistik:veri-temizle <ad>` | Doldurulmuş kararları uygular, `analiz/<ad>/_calisma/temiz/temiz.sav` üretir |
| `/biyoistatistik:tanimlayici <ad> [grup]` | Tanımlayıcı istatistik tablosu (ortalama ± SS, medyan (Ç1–Ç3), min–maks, n (%)) ve normallik tablosu (Shapiro-Wilk ve Kolmogorov-Smirnov); istenirse gruba göre kolonlu. Yöntem notları ve kaynak/doğrulama satırı tablonun üstündeki araştırmacı notunda, makaleye girecek kısa dipnotlar tablonun altındadır |
| `/biyoistatistik:karsilastirma <ad> <grup>` | Grup karşılaştırması ve yayın tablosu (`tablo.md`). İki grup: Student/Welch t, Mann-Whitney U, ki-kare, Fisher, Fisher-Freeman-Halton. Üç ve daha fazla grup: ANOVA, Welch ANOVA, Kruskal-Wallis; ikili karşılaştırma Tukey HSD, Games-Howell ya da Dunn-Bonferroni; R×C ki-kare ya da Fisher-Freeman-Halton |
| `/biyoistatistik:korelasyon <ad> [v1,v2,...]` | Sayısal değişken çiftleri arasında korelasyon tablosu (`tablo.md`). Sabit kural: çiftte n≥10 ve iki değişken de Shapiro-Wilk p≥0,05 ise Pearson, aksi halde Spearman; eksik veri çift bazında dışlanır, Holm sonucu araştırmacı notunda |
| `/biyoistatistik:regresyon <ad> <bagimli> <x1,x2,...>` | Çoklu doğrusal regresyon (OLS, ENTER). Açıklayıcıları araştırmacı seçer; kategorik açıklayıcılar en küçük kodlu düzey referans alınarak kukla değişkene çevrilir; eksik veri liste bazında dışlanır. Varsayım uyarıları (artık normalliği, Durbin-Watson, VIF>5, parametre başına olgu) araştırmacı notunda |
| `/biyoistatistik:lojistik <ad> <bagimli> <x1,x2,...>` | İkili lojistik regresyon (ENTER). Büyük kodlu düzey olay kabul edilir. B, SH, Wald, p, OR (%95 GA), omnibus χ², −2LL, Cox & Snell ve Nagelkerke R², Hosmer-Lemeshow, doğru sınıflama yüzdesi; `--dogrula` ile Python (IRLS) karşılaştırması |
| `/biyoistatistik:tablo-yorumla <ad> <klasör>` | Doğrulanmış tablodan (`tablo.md` / `tanimlayici.md`) Bulgular metni (`yorum.md`, `yorum.docx`; Word'de yorumun altında ilgili tablo dipnotlarıyla yer alır ve geri okunarak doğrulanır). Anlamlılık düzeltilmemiş p<0,05 ile değerlendirilir; Holm sonrası anlamlılığını yitirenler araştırmacı notundan okunup ayrıca belirtilir. Metindeki her sayı tabloyla denetlenir, klinik yorum eklenmez |

Karşılaştırma tablolarında:
- Test, sabit bir kurala göre seçilir (Shapiro-Wilk, Levene, beklenen değerler). p hücresindeki dipnot harfi testi gösterir ve tablonun altında açıklanır; seçim kuralının gerekçesi tablonun üstündeki araştırmacı notundadır (Word/Excel'e aktarılmaz).
- Etki büyüklüğü verilir (Cohen's d / Hedges' g, r, OR, η², ε², Cramér V).
- Tabloda düzeltilmemiş `p` verilir. Değişkenler arası çoklu karşılaştırma için Holm (1979) sonucu araştırmacı notunda yazılır (anlamlılığını yitiren değişkenler); düzeltilmiş değerler `karsilastirma.json` içinde `p_holm` alanındadır.

Planlanan: ROC analizi, eşleştirilmiş/tekrarlı ölçüm testleri ve bilimsel yazım. Bunlar henüz eklentide yoktur; hipotez adımı bu analizleri "yok" olarak gösterir.

## Klasör düzeni (proje içinde)
Her veri dosyası (proje) kendi klasöründedir. Açılacak dosyalar `sonuc/` içinde, ara dosyalar `_calisma/` içindedir.

```
analiz/<veri_adi>/
├── hipotezler.md                   ana/yan hipotezler ve onaylanan analiz planı (veri-kontrol, Adım 0)
├── sonuc/                          kullanıcının açacağı dosyaların kopyaları (sonuc_topla.py)
│   ├── 01_orijinal_<veri>.xlsx       orijinal Excel (değiştirilmemiş kopya)
│   ├── 02_temiz_veri.sav             temizlenmiş veri, 02_temizleme_*.txt/.sps
│   ├── 03_tanimlayici_<g>.docx/.xlsx/_spss.spv/_yorum.docx
│   ├── 04_karsilastirma_<g>.docx/.xlsx/_spss.spv/_yorum.docx
│   ├── 05_korelasyon_<klasör>.docx/.xlsx/_spss.spv/_yorum.docx
│   ├── 06_regresyon_<klasör>.docx/.xlsx/_spss.spv/_yorum.docx
│   ├── 07_lojistik_<klasör>.docx/.xlsx/_spss.spv/_yorum.docx
│   └── icerik.txt                    her dosyanın açıklaması
└── _calisma/                       betiklerin ara dosyaları
    ├── kontrol/                      kararlar.csv, plan.json, minmax_raporu.txt, bilgi.txt
    ├── temiz/                        temiz.sav, temizle.sps, degisiklikler.txt
    ├── tanimlayici/<grup|toplam>/    tanimlayici.md, *.csv, tanimlayici.sps, dogrulama.txt, spss_cikti.spv, yorum.md/.docx
    ├── karsilastirma/<grup>/         tablo.md, *.json, *.xml, spss_cikti.spv, yorum.md/.docx
    ├── korelasyon/<tum|v1_v2>/       tablo.md, korelasyon.json, *.xml, spss_cikti.spv, yorum.md/.docx
    ├── regresyon/<bagimli>__<x1_x2>/ tablo.md, *.json, *.xml, spss_cikti.spv, yorum.md/.docx
    └── lojistik/<bagimli>__<x1_x2>/  tablo.md, *.json, *.xml, spss_cikti.spv, yorum.md/.docx
```

`sonuc/` her toplamada yeniden kurulur; `0N_` ile başlayan dosyalar ve `icerik.txt` silinip yazılır, başka dosyalara dokunulmaz. Tablodan eski Word/Excel ya da yorum dosyası kopyalanmaz, uyarı verilir.


---
name: tablo-yorumla
description: Biyoistatistik akışının son adımı. karsilastirma, tanimlayici, korelasyon, regresyon, lojistik, eslestirilmis, roc ya da sagkalim becerisinin ürettiği doğrulanmış tablodan (tablo.md / tanimlayici.md) makalenin Bulgular bölümü için Türkçe metin (yorum.md) ve Word dosyası (yorum.docx) üretir. Anlamlılık tablodaki düzeltilmemiş p<0,05 ile değerlendirilir; Holm düzeltmesinin sonucu araştırmacı notundan okunup ayrıca belirtilir; regresyonda önce model (F, R²), sonra katsayılar diğer değişkenler sabitken ilişki olarak yazılır, kategorik düzeyler referansa göre verilir; lojistik regresyonda model (omnibus χ², Nagelkerke R², Hosmer-Lemeshow) ve OR'ler aynı ilişki diliyle yazılır; eşleştirilmiş tabloda zamanlar arası değişim, iki zamanda fark (sonraki − önceki), üç ve daha fazla zamanda anlamlı ikili zaman çiftleri yazılır; ROC'ta AUC (%95 GA), Youden kesim noktası ve o noktadaki duyarlılık, özgüllük, PPV, NPV ile AUC karşılaştırmaları yazılır; sağkalımda her grubun olay sayısı, medyan sağkalımı (%95 GA) ve istenen zamanlardaki sağkalım oranı, log-rank sonucu ve Cox modelinde HR'ler (ilişki diliyle) yazılır. Anlamsız değişkenler toplu cümlede verilir, ardından madde madde özet gelir. Metindeki her sayı kaynak tabloyla denetlenir; klinik yorum eklenmez.
argument-hint: "[veri-adi] [karsilastirma/<grup> | tanimlayici/<grup|toplam> | korelasyon/<klasör> | regresyon/<klasör> | lojistik/<klasör> | eslestirilmis/<klasör> | roc/<klasör> | sagkalim/<klasör>]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Tablo yorumlama

Argümanlar: $ARGUMENTS (ilk kelime veri adı, ikinci kelime tablo klasörü, ör. `karsilastirma/grup` ya da `tanimlayici/toplam`)

## Kesin kurallar
- Metni yalnızca `tablo_yorumla.py` üretir. Sohbette `yorum.md` içeriğini olduğu gibi göster. Sayı ekleme, yuvarlama, cümleyi yeniden yazma.
- Klinik hüküm ya da neden-sonuç cümlesi ekleme ("tedavi etkiliydi", "bu fark klinik olarak önemlidir" gibi). Tartışma bölümü kullanıcının işidir.
- Anlamlılık kuralını değiştirme: betik tablodaki düzeltilmemiş p<0,05'e göre "anlamlı" der; Holm p'yi kendin hesaplama ya da tahmin etme. Holm sonrası anlamlılığını yitiren değişkenler (araştırmacı notundan okunur) için betiğin cümlesini ve notunu aynen aktar; not yoksa betiğin "düzeltme bilgisi yok" uyarısını silme.
- Regresyonda Holm düzeltmesi yoktur. Katsayılar "diğer değişkenler sabit tutulduğunda ... ilişki" olarak yazılır; "etkiledi", "artırdı", "güçlü/zayıf etki" gibi ifadeler ekleme, betiğin neden-sonuç uyarısını silme. Model anlamsızsa betiğin "dikkatle yorumlanmalıdır" cümlesini koru. Varsayım uyarıları (artık normalliği, Durbin-Watson, VIF>5, parametre başına 10'dan az olgu) araştırmacı notlarında olduğu gibi kalır; kendin yorum ekleme.
- Lojistik regresyonda da Holm düzeltmesi yoktur. OR'ler "olay olma odds'unun daha yüksek/düşük olmasıyla ilişkili" olarak yazılır; "risk", "kat artırdı" gibi ifadeler ekleme. EPV<10 ve anlamlı Hosmer-Lemeshow uyarıları araştırmacı notlarında olduğu gibi kalır.
- Sayı denetimi başarısız olursa (çıkış 1) `yorum.md` yazılmamıştır. Metni elle oluşturmaya çalışma.
- Word dosyasını yalnızca `tablo_hazirla.py --metin` ile üret.
- `tablo.md`, `tanimlayici.md`, `plan.json` ve betikleri değiştirme. Kimlik bilgilerini sohbete yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Tablo klasörü verilmemişse `analiz/<ad>/_calisma/karsilastirma/*/tablo.md` ve `analiz/<ad>/_calisma/tanimlayici/*/tanimlayici.md` ve `analiz/<ad>/_calisma/korelasyon/*/tablo.md` ve `analiz/<ad>/_calisma/regresyon/*/tablo.md` ve `analiz/<ad>/_calisma/lojistik/*/tablo.md` ve `analiz/<ad>/_calisma/eslestirilmis/*/tablo.md` ve `analiz/<ad>/_calisma/roc/*/tablo.md` ve `analiz/<ad>/_calisma/sagkalim/*/tablo.md` dosyalarını listele ve hangisinin yorumlanacağını sor. Tahminle seçme.
2. Kaynak dosya:
   - Karşılaştırma: `analiz/<ad>/_calisma/karsilastirma/<grup>/tablo.md`. Yoksa önce `/biyoistatistik:karsilastirma <ad> <grup>` çalıştırılmalı; bunu söyle ve dur.
   - Tanımlayıcı: `analiz/<ad>/_calisma/tanimlayici/<grup|toplam>/tanimlayici.md`. Yoksa önce `/biyoistatistik:tanimlayici` çalıştırılmalı; bunu söyle ve dur.
   - Korelasyon: `analiz/<ad>/_calisma/korelasyon/<klasör>/tablo.md`. Yoksa önce `/biyoistatistik:korelasyon` çalıştırılmalı; bunu söyle ve dur.
   - Regresyon: `analiz/<ad>/_calisma/regresyon/<klasör>/tablo.md`. Yoksa önce `/biyoistatistik:regresyon` çalıştırılmalı; bunu söyle ve dur.
   - Lojistik regresyon: `analiz/<ad>/_calisma/lojistik/<klasör>/tablo.md`. Yoksa önce `/biyoistatistik:lojistik` çalıştırılmalı; bunu söyle ve dur.
   - Eşleştirilmiş: `analiz/<ad>/_calisma/eslestirilmis/<klasör>/tablo.md`. Yoksa önce `/biyoistatistik:eslestirilmis` çalıştırılmalı; bunu söyle ve dur.
   - ROC: `analiz/<ad>/_calisma/roc/<klasör>/tablo.md`. Yoksa önce `/biyoistatistik:roc` çalıştırılmalı; bunu söyle ve dur.
   - Sağkalım: `analiz/<ad>/_calisma/sagkalim/<klasör>/tablo.md`. Yoksa önce `/biyoistatistik:sagkalim` çalıştırılmalı; bunu söyle ve dur.
3. Metni üret (karşılaştırmada `--grup <grup>` ver, tanımlayıcı, korelasyon, regresyon, lojistik, eşleştirilmiş, ROC ve sağkalımda verme):
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_yorumla.py" "<kaynak dosya>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" [--grup <grup>]
   ```
   `yorum.md` kaynakla aynı klasöre yazılır.
   - Çıkış `0`: Adım 4'e geç.
   - Çıkış `1`: `SAYI DENETİMİ BAŞARISIZ` satırını olduğu gibi göster ve dur.
   - Çıkış `2`: `HATA:` mesajını olduğu gibi göster ve dur (ör. eski tablo düzeni — `Test` / `p (Holm)` sütunları var: tablo eski bir sürümle üretilmiş, `karsilastirma` yeniden çalıştırılmalı; p hücresindeki dipnot harfi tablo altında açıklanmamış; Holm notu tabloda olmayan ya da düzeltilmemiş p'si zaten anlamsız bir değişkeni listeliyor; regresyon tablosunda `**Bağımlı değişken: ...**` ya da `Model:` satırı eksik, kategorik değişkende `(ref: ...)` yok — tablo elle değiştirilmiş olabilir, `regresyon` yeniden çalıştırılmalı; lojistik tablosunda `(olay: ...; referans: ...)` ya da `Model: χ²(..)` satırı eksik — `lojistik` yeniden çalıştırılmalı).
   - Çıkış `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir.
4. Word dosyası:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<klasör>/yorum.md" --metin --tablo "<kaynak dosya>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json" --cikti "<klasör>" --ad yorum
   ```
   Ondalık virgülü ve `%` yerini betik ayarlar; sohbetteki metin `yorum.md`'deki gibi kalır. `--tablo` ile kaynaktaki ana tablo (dipnotlarıyla, araştırmacı notu olmadan) Word'de yorumun altına eklenir ve o da geri okunarak doğrulanır.
   - Çıkış `0`: `DOCX:` yolunu bildir.
   - Çıkış `1`: Geri okuma uyuşmadı, dosya silindi. `HATA:` mesajını göster. `yorum.md` geçerlidir.
   - Çıkış `2`: Girdi hatası. `HATA:` mesajını olduğu gibi göster.
5. Kullanıcıya göster:
   - `yorum.md` içeriği, değiştirmeden.
   - Dosyalar: `yorum.md` (metin) ve `yorum.docx` (Word, Türkçe biçim; yorumun altında ilgili tablo). Metin, kullanıcının kendi Word dosyasında düzenlemesi için bir taslaktır.

## Son adım: sonuç klasörü
Başarılı bir çalıştırmadan sonra kullanıcının açacağı dosyaları projenin tek klasöründe topla:
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. Kullanıcıya dosyaları `analiz/<ad>/sonuc/` içinden açmasını söyle (orijinal Excel, temiz veri, SPSS çıktısı, Word, Excel, yorum); `_calisma/` ara dosyalar içindir.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık). Analiz sonuçları `_calisma/` içinde geçerlidir; kullanıcı dosyayı kapatınca komutu yeniden çalıştır.
- Betik yalnızca kopyalar; tablodan eski Word/Excel ya da yorum dosyalarını almaz ve uyarır. Bunları elle kopyalamaya çalışma.

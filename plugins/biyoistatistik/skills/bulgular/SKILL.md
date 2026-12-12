---
name: bulgular
description: Biyoistatistik akışında araştırmacının seçtiği analizleri (tanımlayıcı, karşılaştırma, korelasyon, regresyon, lojistik, eşleştirilmiş, ROC, sağkalım) tek bir Bulgular belgesinde, makaleye girecek akademik dille birleştirir (bulgular.md + bulgular.docx). Analizler araştırmacının verdiği sırayla yazılır ve sırayla "(Tablo N)" numarası alır. Yazım kuralları ICMJE önerileri ve Assel ve ark. 2019 (J Urol 201:595-604) istatistik raporlama kılavuzundan alınmıştır: etki tahmini ve %95 GA p ile birlikte, yüzde mutlak sayıyla, anlamsız sonuç "istatistiksel olarak anlamlı fark saptanmadı" kalıbıyla, eğilim / neden-sonuç / abartı dili yok, "anlamlı" yalnız istatistiksel anlamda. Her paragrafın sayıları kendi kaynak tablosuyla, metnin tamamı yasak ifade listesiyle denetlenir; denetim kalırsa belge yazılmaz. Araştırmacı metni düzeltirse --denetle ile yeniden denetlenir.
argument-hint: "[veri-adi] [tür/klasör,tür/klasör,...]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Bulgular belgesi

Argümanlar: $ARGUMENTS (ilk kelime veri adı, ikincisi virgülle ayrılmış analiz listesi, ör. `tanimlayici/grup,karsilastirma/grup,sagkalim/tedavi`)

## Kesin kurallar
- Metni yalnızca `bulgular_yaz.py` üretir. Sohbette `bulgular.md` içeriğini olduğu gibi göster. Cümleyi "akıcılaştırma", sıfat ekleme, sayı ekleme, yuvarlama, birleştirme yapma: betiğin dil kuralları (aşağıda) bilerek kısıtlayıcıdır ve senin düzeltmen bunları bozabilir.
- Hangi analizlerin belgeye gireceğini ve sırasını araştırmacı seçer. Anlamlı sonucu olanları seçip anlamsızları dışarıda bırakmayı önerme; hipotez planındaki bir analiz dışarıda kalırsa betiğin `SECILMEYEN ANALIZLER` satırını aynen göster.
- Klinik yorum, tartışma ya da sonuç cümlesi ekleme. Bulgular bölümü yalnızca gözlemi yazar.
- Araştırmacı metni kendisi düzeltirse ya da senden bir değişiklik isterse, değişiklikten sonra metni mutlaka `--denetle` ile denetle; denetim kalırsa (çıkış 1) hangi sayının ya da ifadenin neden reddedildiğini betiğin satırlarıyla göster.
- `tablo.md`, `tanimlayici.md`, `plan.json` ve betikleri değiştirme. Kimlik bilgilerini sohbete yazma.

## Betiğin uyguladığı dil kuralları (kullanıcı sorarsa anlat)
1. Her soru için etki tahmini ve %95 GA p ile birlikte verilir; yalnız "anlamlı" demek yetmez (ICMJE d.iii; Assel 4.4, 4.5).
2. Yüzde, hesaplandığı mutlak sayıyla verilir: "7 (%7,8)" (ICMJE e).
3. Tablodaki her değer tekrarlanmaz; anlamsız sonuçlar tek cümlede, tahmin ve p ile toplanır ve tabloya atıf yapılır (ICMJE e).
4. Anlamsız sonuç "fark yoktu", "benzerdi", "etkisizdi" diye değil "istatistiksel olarak anlamlı fark saptanmadı" diye yazılır (Assel 3.1).
5. "Eğilim", "anlamlılığa yaklaştı", "sınırda anlamlı" yazılmaz (Assel 3.2).
6. "NS" ve p=0,000 yazılmaz (Assel 4.1).
7. "Anlamlı" yalnızca "istatistiksel olarak anlamlı" biçiminde geçer (ICMJE e: istatistik terimlerinin gündelik kullanımı).
8. Güven aralığı test gibi kullanılmaz ("GA 1'i içermediği için") (Assel 3.4).
9. Neden-sonuç dili yok: "artırdı, azalttı, etkiledi, risk faktörü" yerine "ile ilişkiliydi" (ICMJE f: veriyle desteklenmeyen sonuç).
10. Sağkalımda olay sayısı ve Kaplan-Meier tahminleri (medyan, belirli zamanda sağkalım) verilir (Assel 4.11).
11. Holm sonucu kayıttaysa çoklu karşılaştırma cümlesi eklenir (Assel 3.5).
12. Değerlendirici sıfat (çarpıcı, dikkat çekici, önemli ölçüde), kalıp geçiş (sonuç olarak, özetle, literatürle uyumlu) ve sayıya ek (58'inde) kullanılmaz; geçmiş zaman kipi kullanılır.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor.
2. Analiz listesi verilmemişse `analiz/<ad>/_calisma/` altındaki tamamlanmış analizleri (`<tür>/<klasör>/tablo.md`, tanımlayıcıda `tanimlayici.md`) listele; varsa `analiz/<ad>/hipotezler.md` içindeki hipotez sırasını da göster ve araştırmacıya hangi analizlerin hangi sırayla gireceğini sor. Tahminle seçme. Desteklenen türler: tanimlayici, karsilastirma, korelasyon, regresyon, lojistik, eslestirilmis, roc, sagkalim (kutu grafiği ve yöntem metni değil).
3. Makalede bu tablolardan önce başka tablo varsa ilk tablo numarasını sor (varsayılan 1).
4. Belgeyi üret:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/bulgular_yaz.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>" --sec "<liste>" [--ilk-tablo N]
   ```
   Çıktı `analiz/<ad>/_calisma/bulgular/` içine yazılır (`bulgular.md`, `bulgular.docx`, `secim.json`).
   - Çıkış `0`: `TABLO NUMARALARI:` satırını göster (makaledeki tablo başlıkları bu numaralarla eşleşmeli) ve `bulgular.md` içeriğini değiştirmeden göster. `SECILMEYEN ANALIZLER` satırı varsa aynen aktar.
   - `SEKLI OLMAYAN ANALIZLER` satırı varsa listeyi göster ve sor: "Şu analizlerin grafiği yok: … Çizilsin mi?" Hangi şeklin çizileceğini araştırmacı seçer (hepsi, bir kısmı ya da hiçbiri); "anlamlı çıkanları çizelim" gibi öneri yapma. Evet derse `/biyoistatistik:grafik` adımlarını izle (şekli tablo belgesine ekleme sorusu dahil). Şekiller Bulgular belgesine eklenmez; belge yeniden üretilmez.
   - Çıkış `1`: `SAYI` ya da `DIL` satırlarını olduğu gibi göster ve dur. Bu bir betik hatasıdır; metni elle yazmaya çalışma.
   - Çıkış `2`: `HATA:` mesajını olduğu gibi göster (desteklenmeyen tür, tablo yok, tablo eski düzende ya da elle değiştirilmiş). Gerekirse ilgili analiz becerisinin yeniden çalıştırılmasını öner.
5. Araştırmacı metni Word'de ya da sohbette düzeltirse, düzeltilmiş metni bir `.md` dosyasına kaydettir ve denetle:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/bulgular_yaz.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>" --sec "<aynı liste>" --denetle "<düzeltilmiş.md>"
   ```
   `DENETIM GECTI` (çıkış 0) ya da `SAYI:` / `DIL:` satırları ve `DENETIM KALDI` (çıkış 1). Denetim yalnızca sayıların seçilen tablolarda bulunduğunu ve yasak ifade olmadığını sınar; sayının doğru cümlede kullanıldığını sınamaz, bunu kullanıcıya söyle.

## Son adım: sonuç klasörü
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
Belge `sonuc/13_bulgular.docx` olarak kopyalanır. Kaynak tablolardan biri belgeden sonra yeniden üretildiyse belge alınmaz ve `UYARI:` verilir; bu durumda adım 4 yeniden çalıştırılmalı.

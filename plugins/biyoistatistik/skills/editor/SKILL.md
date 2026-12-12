---
name: editor
description: Biyoistatistik akışının son adımı. Araştırmacının yazdığı makalenin tamamını (Özet, Giriş, Yöntem, Bulgular, Tartışma, Sonuç; Word .docx ya da .md) bir dergi editörü / istatistik hakemi gözüyle değerlendirir. Önce makale_denetle.py makaledeki sayıları projenin doğrulanmış tablolarıyla, Yöntem'deki test adlarını kayıtlarla karşılaştırır ve bölüme özgü dil kalıplarını listeler (KESİN / SOR). Sonra asistan sabit bir kontrol listesiyle (amaç-sonuç zinciri, bulguların ötesine geçen iddia, özet-gövde uyumu, kısıtlılıklar, raporlama kılavuzu) okur ve gerekçeli bir değerlendirme yazar. Makaleyi yeniden yazmaz, yeni analiz önermez, kaynakları doğrulamaz.
argument-hint: "[veri-adi] [makale.docx]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *), Read, Write
---

# Editör değerlendirmesi (makalenin tamamı)

Argümanlar: $ARGUMENTS (ilk kelime veri adı, ikincisi makale dosyasının yolu)

## Kesin kurallar
- İki ayrı katman vardır ve karıştırılmaz:
  1. **Betik denetimi** (`denetim.md`): KESİN ve SOR listeleri. Kullanıcıya değiştirmeden, kısaltmadan aktarılır. KESİN = kayıtlarla karşılaştırmada kesin tespit; SOR = betiğin karar veremediği durum.
  2. **Editör değerlendirmesi** (senin okuman): ayrı başlık altında, "model değerlendirmesi; araştırmacı doğrulamalı" etiketiyle. Her madde makaleden kısa bir alıntı ve paragraf kimliği (`[B3]`, `[T2]`) içerir; alıntısız genel yorum yazma.
- Sorun bulunmaması onay değildir. Raporun sonunda betiğin "Denetlenmeyenler" listesini aynen ver.
- Makaleyi yeniden yazma, düzeltilmiş paragraf üretme. Her madde için yalnız ne yapılması gerektiğini tek cümleyle söyle. Araştırmacı belirli bir cümle için öneri isterse ver; düzeltilen metin betikle yeniden denetlenir.
- Bulgulara bakarak yeni analiz önerme (HARKing). Geçerlilik için gerekli bir eksik (ör. karıştırıcı değişkenler için düzeltme yapılmamış) yazılabilir, ama analizin artık sonradan, keşif amaçlı olacağını ve bunun makalede belirtilmesi gerektiğini aynı maddede söyle. `hipotezler.md` varsa birincil hipotezi oradan al.
- Literatürü ve kaynakları doğrulayamazsın: kaynak önerme, "şu çalışmayı ekleyin" deme, atıfların doğru olduğunu söyleme.
- Klinik doğruluk hükmü verme (tedavi doğru mu, mekanizma doğru mu). Yalnız istatistik, raporlama ve iddia-veri uyumu. Klinik çıkarım verilerle desteklenmiyorsa bunu söyle.
- Veriye dokunma, sayı hesaplama. Türetilmiş bir sayı (fark, oran) tabloda yoksa "doğrulanamadı" de; kendin hesaplayıp doğrulama.
- Önem sırası: **Majör** (sonucu ya da yayımlanabilirliği etkiler: yanlış sayı, verinin desteklemediği iddia, amaç-sonuç kopukluğu, raporlanmamış birincil analiz) ve **Minör** (dil, biçim, atıf düzeni).

## Adımlar
1. Veri adı yoksa `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor. Makale yolu yoksa sor. Makale `.doc` ya da PDF ise Word'de `.docx` olarak kaydetmesini iste.
2. Betik denetimi:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/makale_denetle.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>" "<makale yolu>" --plan "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol/plan.json"
   ```
   - Çıkış `2`: `HATA:` satırını göster. "Bulgular başlığı bulunamadı" ise araştırmacıdan bölüm başlıklarını (Özet, Giriş, Gereç ve Yöntem, Bulgular, Tartışma, Sonuç, Kaynaklar) ayrı satırlara yazmasını iste. Tahminle bölüm atama.
   - Çıkış `0` ya da `1`: devam et (`1` = KESİN bulgu var; araç hatası değildir).
   - `UYARI: dil denetimi yapılmadı` yazarsa (İngilizce makale) bunu kullanıcıya açıkça söyle; dil kalıplarını adım 4'te sen değerlendir ve bunların betik denetimi olmadığını belirt.
3. Oku: `_calisma/editor/<makale>/makale.md` (bölüm ve paragraf kimlikli metin), `denetim.md`, varsa `analiz/<ad>/hipotezler.md` ve ihtiyaç duyduğun doğrulanmış tablolar (`_calisma/<tür>/<klasör>/tablo.md`). Ham veriyi açma.
4. Editör okuması; bu sırayla, her başlıkta yalnız gerçekten bulduğun sorunları yaz:
   1. **Amaç → yöntem → bulgu → sonuç zinciri.** Giriş'in sonundaki amaç (ve `hipotezler.md`'deki birincil hipotez) Bulgular'da yanıtlanmış mı, Sonuç aynı soruya mı yanıt veriyor? Birincil sonuç ikincil sonuçların arasında kaybolmuş mu?
   2. **Sonuç bölümü verinin ötesine geçiyor mu?** Tasarımı Yöntem'den belirle (retrospektif / kesitsel / kohort / randomize; tek / çok merkez). Gözlemsel tasarımda neden-sonuç ya da tedavi önerisi, tek merkezde genelleme, istatistiksel olarak anlamlı olmayan sonuçtan "etkisiz / fark yok" çıkarımı.
   3. **Tartışma.** Her "bulgumuz / çalışmamızda" cümlesi Bulgular'daki bir sonuca dayanıyor mu? Alt grup ya da keşif analizleri ana bulgu gibi sunulmuş mu? İstatistiksel olarak anlamlı ama küçük etki klinik olarak abartılmış mı? Anlamlı olmayan sonuç yokluk kanıtı gibi yorumlanmış mı?
   4. **Özet-gövde uyumu.** Özet'teki yön, anlamlılık ve sayılar gövdeyle aynı mı (betiğin SOR maddeleri)? Özet'te gövdede olmayan bir sonuç ya da daha güçlü bir ifade var mı?
   5. **Yöntem-Bulgular uyumu.** Yöntem'de anlatılan her analiz Bulgular'da var mı, tersi (betiğin "anlatılmamış" ve "hiçbiri geçmiyor" maddeleri)? Dışlanan hasta sayısı ve eksik veri yönetimi yazılmış mı?
   6. **Kısıtlılıklar.** Bölüm ya da paragraf var mı? Tasarıma uygun mu (retrospektif veri, tek merkez, örneklem büyüklüğü / güç, ölçülmeyen karıştırıcılar, çoklu karşılaştırma)?
   7. **Raporlama kılavuzu.** Tasarıma göre hangisi geçerli: gözlemsel çalışma STROBE, randomize çalışma CONSORT, tanısal doğruluk (ROC, duyarlılık / özgüllük) STARD. Yalnız metinde açıkça eksik görünen temel maddeleri yaz (tasarımın başlıkta ya da özette belirtilmesi, katılımcı akışı ve sayıları, eksik veri, kısıtlılıklar). Tam kontrol listesi yapılmadığını belirt.
   8. **Tablo ve şekiller.** Atıf düzeni (betik); tablo başlığı ve dipnotlarda test ve kısaltma açıklaması; metnin tabloyu tekrar edip etmediği.
5. Değerlendirmeyi `_calisma/editor/<makale>/degerlendirme.md` dosyasına yaz:
   ```
   # Editör değerlendirmesi (model değerlendirmesi; araştırmacı doğrulamalı)
   Makale: <dosya> · Tarih: <bugün> · Tasarım (Yöntem'den): <...>
   ## Özet kanı
   (2-3 cümle: en önemli majör sorunlar; "kabul / ret" kararı verme)
   ## Majör
   1. [B3] "kısa alıntı" — sorun. Neden: <kural / kılavuz>. Yapılması gereken: <tek cümle>.
   ## Minör
   ...
   ## Betik denetimi
   (denetim.md'nin KESİN ve SOR listeleri, aynen)
   ## Denetlenmeyenler
   (denetim.md'den aynen; ek olarak: literatür ve kaynaklar, klinik doğruluk, istatistik dışı bölümlerin bilimsel içeriği)
   ```
6. Kullanıcıya önce KESİN sayısını ve majör maddeleri göster, sonra dosya yollarını ver. Minör maddeleri ve SOR listesini tek tek okumaya zorlama; dosyada olduklarını söyle.
7. Araştırmacı makaleyi düzeltirse adım 2'den yeniden çalıştır. Düzeltme yalnız betik maddelerindeyse adım 4 yeniden yapılmaz; Tartışma ya da Sonuç değiştiyse ilgili başlıkları yeniden oku.

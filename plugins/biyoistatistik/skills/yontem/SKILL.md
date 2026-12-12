---
name: yontem
description: Biyoistatistik akışının analizlerden sonraki adımı. Projede yapılmış analizlerin kayıtlarından (tablo dipnotları, araştırmacı notları, hipotez planı, veri temizliği kararları) makalenin yöntem bölümündeki "İstatistiksel analiz" alt başlığını Türkçe ve/veya İngilizce yazar; metinde adı geçen her yöntemi kayıtla denetler, Word dosyası üretir. Yalnızca /biyoistatistik:yontem yazıldığında ya da kullanıcı bu eklentiyle yöntem metni istediğinde kullanılır; eklenti, beceri, skill ya da biyoistatistik akışı anılmayan genel yöntem yazımı isteklerinde kullanılmaz.
argument-hint: "[veri-adi]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
---

# Yöntem: İstatistiksel analiz

Argüman: $ARGUMENTS (veri adı)

## Kesin kurallar
- Bu iş veriye dokunmaz; metni sen yazarsın. Ama metindeki her bilgi `yontem_topla.py` kaydından gelir. Kayıtta olmayan bir yöntem, test, yazılım, eşik ya da kaynak yazma.
- Yalnızca bu projede fiilen kullanılmış testleri anlat. Kayıttaki "TEST SEÇİMİ" satırı kuralın tamamıdır. Metinde yalnızca "KULLANILAN TESTLER" listesindeki testlerin dallarını yaz; örneğin Welch t hiç kullanılmadıysa "varyanslar homojen değilse Welch t" deme.
- Sonuç sayısı yazma: p değerleri, katsayılar, R², OR ve grup ortalamaları Bulgular bölümüne aittir. Yazabileceğin sayılar şunlar: kayıttaki eşikler (p<0.05, n≥10, beklenen değer 5, %20, 1), SPSS sürümü, kaynak yılları ve kayıttaki veri temizliği ile eksik veri sayıları.
- Doğrulama cümlesi yazma: "değerler Python'da bağımsız olarak doğrulanmıştır" ya da benzeri bir ifade metne girmez. Python'dan, eklentiden ya da yapay zekâdan söz etme.
- Kaynak olarak yalnızca kayıtta adı ve yılı geçenleri ver (ör. Holm, 1979; ε² kullanıldıysa Tomczak ve Tomczak, 2014). Kaynak uydurma.
- Çalışma tasarımı, etik kurul, örneklem seçimi ve güç analizi bu metnin konusu değil; bunları yazma, yazılmadıklarını sonda hatırlat.
- `.md` dosyalarında ondalık ayırıcı nokta olmalı (0.05). Türkçe Word'e dönüştürülürken virgüle çevrilir.
- Var olan `yontem.md` / `yontem_en.md` dosyasının üzerine sormadan yazma.

## Adımlar
1. Veri adı `<ad>` verilmemişse `${CLAUDE_PROJECT_DIR}/analiz/` altındaki klasörleri listele ve sor.
2. Kaydı al:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/yontem_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
   ```
   - Çıkış `0`: kayıt listesi. Metnin tek kaynağı budur.
   - Çıkış `2`: `HATA:` mesajını olduğu gibi göster ve dur (ör. henüz analiz yapılmamışsa önce analiz becerileri çalıştırılmalı).
   - Çıkış `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir.
3. Araştırmacıya sor:
   - Dil: Türkçe, İngilizce ya da ikisi.
   - Kayıtta "YAZILIM" satırında sürüm yoksa yazılım sürümü.
   - Kayıtta "HIPOTEZ PLANI" satırında revizyon varsa bunun metinde nasıl belirtileceği. Revizyonu gizleme.
4. Metni yaz. Tek alt başlık olsun (`## İstatistiksel analiz` / `## Statistical analysis`). Kayıtta karşılığı olan parçaları şu sırayla, akıcı paragraflar halinde yaz:
   1. Hipotez planı: "hipotezler ve analiz planı analizlerden önce belirlendi" anlamındaki cümleyi yalnızca kayıttaki `PLAN ZAMANI` satırı "... once." ile bitiyorsa yaz. Satırda `UYARI` ya da `NOT` varsa bu cümleyi yazma; araştırmacıya durumu göster ve ne yazılacağını ona sor.
   2. Yazılım: kayıttaki "YAZILIM" satırı. SPSS: IBM SPSS Statistics ve sürümü. jamovi: jamovi ve sürümü (The jamovi project), hesaplamaların jamovi'nin R ortamı ve jmv paketiyle yapıldığı (sürümleriyle); kayıtta ROC ya da sağkalım için ROCR ya da survival paketi yazıyorsa onlar da sürümleriyle.
   3. Tanımlayıcı istatistiklerin sunumu ("DEĞER BİÇİMLERİ" satırından): sayısal değişkenler ortalama ± SS ya da medyan (Ç1–Ç3), kategorik değişkenler n (%). Çeyreklik tanımı kayıttaysa kısaca.
   4. Normallik ve varyans homojenliği: kayıttaki testlerle (Shapiro-Wilk; tanımlayıcıda Kolmogorov-Smirnov, Lilliefors düzeltmeli; Levene).
   5. Grup karşılaştırmaları: yalnızca kullanılan testler ve hangi koşulda seçildikleri; çok grupta ikili karşılaştırma yöntemi ve ölçütü.
   6. Korelasyon: kullanılan katsayı(lar) ve seçim koşulu; eksik verinin çift bazında dışlandığı.
   7. Regresyon / lojistik regresyon: model türü, değişkenlerin modele birlikte (ENTER) alındığı ve otomatik seçim yapılmadığı, kategorik değişkenlerin referans düzeye göre kodlandığı, lojistikte olay düzeyi, raporlanan model istatistiklerinin adları, kayıttaki varsayım kontrolleri (artıkların normalliği, Durbin-Watson, VIF, Hosmer-Lemeshow), liste bazında silme.
   8. Eşleştirilmiş (tekrarlı ölçüm) karşılaştırmalar: kullanılan testler ve seçim koşulu (farkların ya da zamanların Shapiro-Wilk sonucu, n<10 kuralı), tekrarlı ölçümler ANOVA'da küresellik (Mauchly) ve Greenhouse-Geisser düzeltmesi, ikili karşılaştırma yöntemi; analize tüm zamanlarda verisi tam olan hastaların alındığı; uzun biçimli veri kayıttaysa hasta başına tek satıra çevrildiği.
   9. ROC analizi: durum değişkeni ve pozitif düzey, her belirtecin yönü, AUC'nin %95 GA'sının DeLong yöntemiyle hesaplandığı ve AUC=0.5'e karşı sınandığı, kesim noktasının Youden indeksine göre seçildiği ve o noktada duyarlılık, özgüllük, PPV, NPV verildiği; birden çok belirteçte AUC'lerin ortak hastalarda DeLong testiyle karşılaştırıldığı. KOPYA_n teknik adımını metne yazma.
   10. Sağkalım analizi: süre ve olay tanımı (sansürlenen hastalar son izlem zamanında sansürlendi), Kaplan-Meier yöntemi, medyan sağkalım ve %95 GA'sı (GA yöntemi tablo dipnotundadır: SPSS'te medyan ± 1.96 × SH, jamovi'de Brookmeyer-Crowley), belirli zamanlarda sağkalım için log(−log) dönüşümlü GA (kayıttaysa), grupların log-rank testiyle karşılaştırılması; Cox orantılı hazard regresyonu (değişkenler birlikte, ENTER; bağlarda Breslow), kategorik değişkenlerin referans düzeye göre kodlandığı, HR ve %95 GA'nın verildiği, orantılı hazard varsayımının zamana bağlı x × ln(t) terimiyle sınandığı; liste bazında silme.
   11. Etki büyüklükleri: yalnızca kayıtta izin verilenler.
   12. Veri temizliği ve eksik veri (kayıtta varsa): eksik kabul edilen değerler, tespit sınırı dışı değerlere uygulanan kural, çıkarılan kayıtlar; analizlerin eldeki gözlemlerle yapıldığı.
   13. Anlamlılık: p<0.05, iki yönlü. Çoklu karşılaştırma kayıttaysa "tablolarda düzeltilmemiş p değerleri verildi, çoklu karşılaştırmanın etkisi Holm (1979) yöntemiyle ayrıca değerlendirildi" anlamında yaz.
   İngilizce metin istenirse aynı içeriği ayrı bir dosyada yaz; terimleri yerleşik İngilizce adlarıyla kullan (Student's t-test, Mann-Whitney U test, Fisher's exact test vb.).
5. Kaydet: `${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/yontem/yontem.md` (Türkçe) ve/veya `yontem_en.md` (İngilizce).
6. Denetle (her dosya için):
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/yontem_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>" --denetle "<yontem.md yolu>"
   ```
   - Çıkış `0`: `DENETIM GECTI` satırını bildir.
   - Çıkış `1`: `KAYITTA YOK` satırlarındaki yöntemleri metinden çıkar (yerine kayıtta olmayan başka bir şey koyma), dosyayı yeniden yaz ve denetimi tekrarla. İki denemede geçmezse kalan satırları kullanıcıya göster ve dur.
   - Çıkış `2`: `HATA:` mesajını olduğu gibi göster.
7. Word dosyası (aynı klasöre):
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<klasör>/yontem.md" --metin --cikti "<klasör>" --ad yontem
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/tablo_hazirla.py" "<klasör>/yontem_en.md" --metin --ondalik nokta --cikti "<klasör>" --ad yontem_en
   ```
   - Çıkış `0`: `DOCX:` yolunu bildir.
   - Çıkış `1` ya da `2`: `HATA:` mesajını olduğu gibi göster (ör. md'de rakamlar arasında virgül varsa noktaya çevirip yeniden çalıştır).
8. Sonuç klasörü:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
   ```
   Yöntem metni `sonuc/` içinde `08_yontem.docx` (İngilizce: `08_yontem_en.docx`) adıyla yer alır. `UYARI:` satırlarını olduğu gibi bildir.
9. Metni kullanıcıya göster. Şunları hatırlat: metni kendi çalışmasına göre okuyup düzeltmeli; çalışma tasarımı, etik kurul, örneklem ve güç analizi bu metinde yok. Metin sonradan değiştirilirse denetim (Adım 6) ve Word (Adım 7) yeniden çalıştırılmalı.

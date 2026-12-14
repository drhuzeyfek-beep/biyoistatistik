---
name: veri-temizle
description: Biyoistatistik akışının 2. adımı. veri-kontrol ile üretilen ve kararları kullanıcıya sorularak doldurulan kararlar.csv dosyasını SPSS'e uygular; temiz.sav, temizle.sps sözdizimi ve değişiklik raporu üretir. Her hücreyi SPSS'ten bağımsız olarak yeniden hesaplayıp doğrular.
argument-hint: "[veri-adi]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *), Bash("${CLAUDE_PLUGIN_ROOT}/ortak/motor_kur.sh" *)
---

# Veri temizleme

Veri adı: $ARGUMENTS

## Kesin kurallar
- `kararlar.csv` dosyasını elle düzenleme, boş kararları kendin doldurma, geçersiz kararı kendin düzeltme. Sorunlu satırları kullanıcıya sor; yalnızca onun cevabını `karar_yaz.py` ile yaz.
- Doğrulama başarısız olursa bunu "küçük fark" diye geçiştirme. Dosya kaydedilmemiştir, bunu açıkça söyle.
- Betikleri değiştirme.
- Yalnızca kullanıcı temizlemeyi istediğinde çalıştır (ör. "kararları uygula", "veriyi temizle"). `veri-kontrol` bitti diye kendiliğinden başlatma; önce sor.

## Adımlar
1. Kontrol klasörü: `${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol`. Veri adı verilmemişse `analiz/` altındaki klasörleri listeleyip sor. Klasör ya da içinde `plan.json` yoksa önce `/biyoistatistik:veri-kontrol` çalıştırılması gerektiğini söyle ve dur.
2. Excel yolunu `plan.json` içindeki `kaynak` alanından al.
3. Motor. Projenin motoru burada belirlenir; sonraki analizler veri dosyasından anlar (`temiz.sav` → SPSS, `temiz.csv` → jamovi).
   - Önce ikisinin de durumuna bak: SPSS için `"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" --spss-var` (çıkış `0`: var, `1`: yok); jamovi için aşağıdaki `motor_kur.sh --kontrol` (çıkış `0` kurulu; çıkış `2` ve çıktıda jamovi bulunduysa jamovi var ama motor kopyalanmamış, seçilirse kurulur).
   - **İkisi de varsa kullanıcıya sor** (AskUserQuestion; kullanıcı daha önce bu projede açıkça seçtiyse yeniden sorma). Soruda şunları sade dille söyle: iki motor da aynı kurallarla test seçer; istenirse her sayı Python'la ayrıca doğrulanır; seçim proje boyunca geçerlidir (değiştirmek için temizleme yeniden yapılır). Farklar: çeyreklikler (Ç1–Ç3) biraz farklı hesaplanır; Friedman sonrası ikili karşılaştırma başka yöntemle yapılır (jamovi'de Durbin-Conover, SPSS'te Dunn); lojistikte Hosmer-Lemeshow uyum testi jamovi'de yoktur; ROC'ta AUC'nin güven aralığı ve p değeri jamovi kipinde yalnız Python'la hesaplanır; sağkalımda medyanın güven aralığı başka yöntemle verilir. Seçenekler: "SPSS (Önerilen)" (daha uzun süredir test ediliyor) ve "jamovi (deneysel, ücretsiz)". Seçime göre komuta `--motor spss` ya da `--motor jamovi` ekle.
   - Yalnız biri varsa onu kullan ve kullanıcıya hangi motorla çalışıldığını bir cümleyle söyle; jamovi motoruysa yukarıdaki farkları da kısaca söyle. jamovi motorunda akışın tamamı var (tanımlayıcı istatistikler, iki grup ve çok grup karşılaştırması, korelasyon, regresyon, lojistik regresyon, eşleştirilmiş ölçümler, kutu grafiği, ROC analizi, sağkalım analizi, şekiller).
   - Hiçbiri yoksa: SPSS 25+ ya da ücretsiz jamovi (https://www.jamovi.org) kurulması gerekir. Bunu söyle ve dur.
   - jamovi motorunun durumu: `"${CLAUDE_PLUGIN_ROOT}/ortak/motor_kur.sh" --kontrol`. Çıkış `0`: kurulu. Çıkış `2`: kurulu değil; çıktıda jamovi bulunduysa kullanıcıya sorup `"${CLAUDE_PLUGIN_ROOT}/ortak/motor_kur.sh"` ile kur (jamovi'nin içindeki R ve Python kullanıcı klasörüne kopyalanır, yaklaşık 300 MB, internet gerekmez, paket kurulmaz); jamovi yoksa kullanıcının https://www.jamovi.org adresinden kurması gerekir, dur. Çıkış `5`: jamovi güncellenmiş; kullanıcıya söyle, yeniden kurmayı öner.
4. Çalıştır (adım 3'te motor sorulduysa sona `--motor spss` ya da `--motor jamovi` ekle):
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/karar_uygula.py" "<kaynak>" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol"
   ```
   Çıktılar `analiz/<ad>/_calisma/temiz/` klasörüne yazılır. SPSS: `temiz.sav`, `temizle.sps`, `degisiklikler.txt`. jamovi: `temiz.csv`, `temiz_meta.json` (türler ve kategori etiketleri), `degisiklikler.txt`; Excel R ile ikinci kez okunur ve yazılan dosya R ile geri okunup doğrulanır. Proje tek motorla çalışır: diğer motorun eski temiz dosyası kaldırılır.
5. Çıkış koduna göre:
   - `0`: Başarılı. `degisiklikler.txt` özetini göster: uygulanan kararlar, silinen satırlar, uyarılar, kalan vaka sayısı ve doğrulanan hücre sayısı.
   - `2`: Karar listesinde sorun var ya da Excel karar listesinden sonra değişmiş. Hiçbir şey değiştirilmedi. Sorunları olduğu gibi listele.
     - Excel değişmişse `veri-kontrol` yeniden çalıştırılmalı. Bunu söyle ve dur.
     - Karar boş ya da geçersizse ilgili satırları kullanıcıya `veri-kontrol` adım 6'daki gibi sor: yalnızca izinli seçenekleri ver, tekrar eden hasta satırlarını tek soruda sor. Cevapları yaz:
       ```bash
       "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/karar_yaz.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol" --karar <no>=<karar>
       ```
       `BEKLEYEN: 0` olunca adım 4'ü yeniden çalıştır. `karar_yaz.py` çıkış 2 verirse sorunları göster ve o satırları yeniden sor.
     - `Satir N, ...: karar listesinde yok` hatası listede olmayan bir sorunlu hücreyi gösterir. Bu hücre için karar yazılamaz; `veri-kontrol` yeniden çalıştırılmalı.
     - jamovi motoru kurulu değil ya da çalışmadıysa (`DURDURULDU: jamovi ...`): mesajı olduğu gibi göster; adım 3'teki kontrolü yap.
   - `1`: Bağımsız doğrulama veya SPSS adımı başarısız, temiz dosya kaydedilmedi (jamovi'de Excel'in iki okuması ya da geri okuma uyuşmadı). Uyumsuz hücreleri ya da SPSS hatasını olduğu gibi göster.
   - `3`: Ne SPSS Python'u ne jamovi motoru bulundu. SPSS varsa `SPSS_PYTHON` ortam değişkeni ayarlanmalı; yoksa adım 3'teki jamovi motoru kurulumu.
6. `>Warning # 635 ... zero length` gibi SPSS uyarıları, `-` ve boş hücreler eksik değere çevrilirken çıkar ve zararsızdır. Ayrıca bahsetme.
7. Her değişkenin Excel orijinali temiz dosyada `<ad>_orj` olarak durur; kullanıcıya bunu hatırlat.

## Son adım: sonuç klasörü
Başarılı bir çalıştırmadan sonra kullanıcının açacağı dosyaları projenin tek klasöründe topla:
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. Kullanıcıya dosyaları `analiz/<ad>/sonuc/` içinden açmasını söyle (orijinal Excel, temiz veri, SPSS çıktısı, Word, Excel, yorum); `_calisma/` ara dosyalar içindir.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık). Analiz sonuçları `_calisma/` içinde geçerlidir; kullanıcı dosyayı kapatınca komutu yeniden çalıştır.
- Betik yalnızca kopyalar; tablodan eski Word/Excel ya da yorum dosyalarını almaz ve uyarır. Bunları elle kopyalamaya çalışma.

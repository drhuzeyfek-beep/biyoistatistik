---
name: veri-temizle
description: Biyoistatistik akışının 2. adımı. veri-kontrol ile üretilen ve kararları kullanıcıya sorularak doldurulan kararlar.csv dosyasını SPSS'e uygular; temiz.sav, temizle.sps sözdizimi ve değişiklik raporu üretir. Her hücreyi SPSS'ten bağımsız olarak yeniden hesaplayıp doğrular.
argument-hint: "[veri-adi]"
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" *)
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
3. Çalıştır:
   ```bash
   "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/karar_uygula.py" "<kaynak>" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol"
   ```
   Çıktılar `analiz/<ad>/_calisma/temiz/` klasörüne yazılır: `temiz.sav`, `temizle.sps`, `degisiklikler.txt`.
4. Çıkış koduna göre:
   - `0`: Başarılı. `degisiklikler.txt` özetini göster: uygulanan kararlar, silinen satırlar, uyarılar, kalan vaka sayısı ve doğrulanan hücre sayısı.
   - `2`: Karar listesinde sorun var ya da Excel karar listesinden sonra değişmiş. Hiçbir şey değiştirilmedi. Sorunları olduğu gibi listele.
     - Excel değişmişse `veri-kontrol` yeniden çalıştırılmalı. Bunu söyle ve dur.
     - Karar boş ya da geçersizse ilgili satırları kullanıcıya `veri-kontrol` adım 6'daki gibi sor: yalnızca izinli seçenekleri ver, tekrar eden hasta satırlarını tek soruda sor. Cevapları yaz:
       ```bash
       "${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/karar_yaz.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>/_calisma/kontrol" --karar <no>=<karar>
       ```
       `BEKLEYEN: 0` olunca adım 3'ü yeniden çalıştır. `karar_yaz.py` çıkış 2 verirse sorunları göster ve o satırları yeniden sor.
     - `Satir N, ...: karar listesinde yok` hatası listede olmayan bir sorunlu hücreyi gösterir. Bu hücre için karar yazılamaz; `veri-kontrol` yeniden çalıştırılmalı.
   - `1`: Bağımsız doğrulama veya SPSS adımı başarısız, `temiz.sav` kaydedilmedi. Uyumsuz hücreleri ya da SPSS hatasını olduğu gibi göster.
   - `3`: SPSS Python bulunamadı. `SPSS_PYTHON` ortam değişkeninin ayarlanması gerekir.
5. `>Warning # 635 ... zero length` gibi SPSS uyarıları, `-` ve boş hücreler eksik değere çevrilirken çıkar ve zararsızdır. Ayrıca bahsetme.
6. Her değişkenin Excel orijinali `temiz.sav` içinde `<ad>_orj` olarak durur; kullanıcıya bunu hatırlat.

## Son adım: sonuç klasörü
Başarılı bir çalıştırmadan sonra kullanıcının açacağı dosyaları projenin tek klasöründe topla:
```bash
"${CLAUDE_PLUGIN_ROOT}/ortak/spss_py.sh" "${CLAUDE_PLUGIN_ROOT}/ortak/sonuc_topla.py" "${CLAUDE_PROJECT_DIR}/analiz/<ad>"
```
- Çıkış `0`: `SONUC:` klasörünü ve `UYARI:` satırlarını olduğu gibi bildir. Kullanıcıya dosyaları `analiz/<ad>/sonuc/` içinden açmasını söyle (orijinal Excel, temiz veri, SPSS çıktısı, Word, Excel, yorum); `_calisma/` ara dosyalar içindir.
- Çıkış `2`: `HATA:` mesajını olduğu gibi göster (ör. dosya Word/Excel/SPSS'te açık). Analiz sonuçları `_calisma/` içinde geçerlidir; kullanıcı dosyayı kapatınca komutu yeniden çalıştır.
- Betik yalnızca kopyalar; tablodan eski Word/Excel ya da yorum dosyalarını almaz ve uyarır. Bunları elle kopyalamaya çalışma.

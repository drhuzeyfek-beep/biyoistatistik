# -*- coding: utf-8 -*-
"""sonuc_topla.py - bir projenin kullaniciya yonelik dosyalarini tek klasore toplar.

Proje duzeni:
  analiz/<ad>/_calisma/   betiklerin ara dosyalari (kontrol, temiz, tanimlayici/<g>, karsilastirma/<g>, korelasyon/<ad>, regresyon/<ad>, lojistik/<ad>, eslestirilmis/<ad>, roc/<ad>, kutu/<ad>, sagkalim/<ad>, yontem, bulgular)
  analiz/<ad>/sonuc/      kullanicinin acacagi dosyalarin KOPYALARI, adlarindan ne oldugu anlasilir

Yalnizca kopyalar; hicbir dosyayi degistirmez ya da tasimaz. sonuc/ icindeki onceki kopyalar
(iki rakam ve _ ile baslayanlar, or. 04_, 10_, ve icerik.txt) her calistirmada silinip yeniden yazilir; baska dosyalara dokunulmaz.
Tablodan eski Word/Excel ya da yorum dosyasi (bayat) kopyalanmaz, UYARI verilir.

Kullanim: sonuc_topla.py analiz/<ad>
Cikis: 0 tamam, 2 girdi hatasi ya da kopyalanamayan dosya (Word/Excel/SPSS'te acik olabilir).
"""
import os, sys, io, re, json, glob, shutil


def hata(m):
    print('HATA: ' + m)
    sys.exit(2)


if len(sys.argv) != 2:
    hata('kullanim: sonuc_topla.py <proje klasoru (analiz/<ad>)>')
P = os.path.abspath(sys.argv[1])
C = os.path.join(P, '_calisma')
S = os.path.join(P, 'sonuc')
if not os.path.isdir(C):
    hata('_calisma klasoru yok: ' + C)

liste, uyari = [], []  # liste: (kaynak, hedef ad, aciklama)


def ekle(f, ad, acik):
    if os.path.isfile(f):
        liste.append((f, ad, acik))
        return True
    return False


def yeni(a, b):
    """a dosyasi b'den eski degil mi (b yoksa True)."""
    return not os.path.isfile(b) or os.path.getmtime(a) + 1 >= os.path.getmtime(b)


# 1. orijinal veri
plan = os.path.join(C, 'kontrol', 'plan.json')
if os.path.isfile(plan):
    k = json.load(io.open(plan, encoding='utf-8')).get('kaynak')
    if k and os.path.isfile(k):
        ekle(k, '01_orijinal_' + os.path.basename(k), 'Orijinal Excel verisi (degistirilmemis kopya)')
    elif k:
        uyari.append('orijinal Excel bulunamadi: ' + k)

# 2. temizlenmis veri
T = os.path.join(C, 'temiz')
ekle(os.path.join(T, 'temiz.sav'), '02_temiz_veri.sav', 'Temizlenmis SPSS veri dosyasi (her degiskenin orijinali <ad>_orj olarak icinde)')
ekle(os.path.join(T, 'temiz.csv'), '02_temiz_veri.csv', 'Temizlenmis veri (jamovi motoru; UTF-8 CSV, her degiskenin orijinali <ad>_orj sutununda)')
ekle(os.path.join(T, 'temiz_meta.json'), '02_temiz_veri_etiketler.json', 'Temiz verinin degisken turleri ve kategori etiketleri (jamovi motoru)')
ekle(os.path.join(T, 'degisiklikler.txt'), '02_temizleme_degisiklikler.txt', 'Uygulanan kararlar ve silinen satirlar')
ekle(os.path.join(T, 'temizle.sps'), '02_temizleme_sozdizimi.sps', 'Temizlemenin SPSS sozdizimi')

# 3-6. analizler
for tur, no, md, baslik in (('tanimlayici', '03', 'tanimlayici', 'Tanimlayici istatistikler'),
                            ('karsilastirma', '04', 'tablo', 'Grup karsilastirmasi'),
                            ('korelasyon', '05', 'tablo', 'Korelasyon'),
                            ('regresyon', '06', 'tablo', 'Regresyon'),
                            ('lojistik', '07', 'tablo', 'Lojistik regresyon'),
                            ('eslestirilmis', '09', 'tablo', 'Eslestirilmis (tekrarli olcum) karsilastirma'),
                            ('roc', '10', 'tablo', 'ROC analizi'),
                            ('kutu', '11', None, 'Kutu grafigi'),
                            ('sagkalim', '12', 'tablo', 'Sagkalim analizi')):
    for d in sorted(glob.glob(os.path.join(C, tur, '*'))):
        if not os.path.isdir(d):
            continue
        g = os.path.basename(d)
        b = '%s_%s_%s' % (no, tur, g)
        nm = '%s (%s)' % (baslik, g)
        ekle(os.path.join(d, 'spss_cikti.spv'), b + '_spss.spv', nm + ': SPSS Viewer ciktisi')
        # sekiller (sekil_*.png/.tif/.svg/.docx): kaynak kayittan (tablo.md / kutu.json) eskiyse alinmaz
        kay = os.path.join(d, (md + '.md') if md else 'kutu.json')
        for f in sorted(glob.glob(os.path.join(d, 'sekil_*'))):
            kok, ek = os.path.splitext(os.path.basename(f))
            if ek.lower() not in ('.png', '.tif', '.svg', '.docx'):
                continue
            kalan = kok[len('sekil_'):]
            kalan = kalan[len(tur):].lstrip('_') if kalan.startswith(tur) else kalan
            hedef = b + '_sekil' + ('_' + kalan if kalan else '') + ek
            if os.path.isfile(kay) and yeni(f, kay):
                ekle(f, hedef, nm + ': Sekil (%s)' % {'.png': 'PNG 600 dpi', '.tif': 'TIFF 600 dpi, dergi icin', '.svg': 'SVG vektor', '.docx': 'Word, baslik ve aciklamayla'}[ek.lower()])
            else:
                uyari.append('%s/%s/%s%s kaynak kayittan eski ya da kayit yok; sekil yeniden cizilmeli, alinmadi' % (tur, g, kok, ek))
        if not md:
            continue
        mdf = os.path.join(d, md + '.md')
        if not os.path.isfile(mdf):
            uyari.append('%s/%s: %s.md yok (analiz basarisiz ya da calistirilmadi); Word/Excel/yorum alinmadi' % (tur, g, md))
            continue
        for ad, ek, acik in ((md + '.docx', '.docx', 'Word tablosu'), (md + '.xlsx', '.xlsx', 'Excel tablosu')):
            f = os.path.join(d, ad)
            if os.path.isfile(f):
                if yeni(f, mdf):
                    ekle(f, b + ek, nm + ': ' + acik)
                else:
                    uyari.append('%s/%s/%s tablodan eski; tablo_hazirla yeniden calistirilmali, alinmadi' % (tur, g, ad))
        ym, yd = os.path.join(d, 'yorum.md'), os.path.join(d, 'yorum.docx')
        if os.path.isfile(yd):
            if yeni(ym, mdf) and yeni(yd, ym):
                ekle(yd, b + '_yorum.docx', nm + ': Bulgular metni (Word)')
            else:
                uyari.append('%s/%s/yorum tablodan eski; tablo-yorumla yeniden calistirilmali, alinmadi' % (tur, g))

# 8. yontem metni (Istatistiksel analiz bolumu; Turkce ve/veya Ingilizce)
for dil, ek in (('', ''), ('_en', ' (Ingilizce)')):
    ym, yd = os.path.join(C, 'yontem', 'yontem%s.md' % dil), os.path.join(C, 'yontem', 'yontem%s.docx' % dil)
    if os.path.isfile(yd):
        if yeni(yd, ym):
            ekle(yd, '08_yontem%s.docx' % dil, 'Istatistiksel analiz (yontem) metni%s' % ek)
        else:
            uyari.append('yontem/yontem%s.docx metinden eski; Word yeniden uretilmeli, alinmadi' % dil)

# 13. Bulgular belgesi (bulgular_yaz.py; secilen analizlerin tablolarindan)
bm, bd, bs = (os.path.join(C, 'bulgular', x) for x in ('bulgular.md', 'bulgular.docx', 'secim.json'))
if os.path.isfile(bd):
    kaynak_eski = []
    if os.path.isfile(bs):
        for s in json.load(io.open(bs, encoding='utf-8')).get('sec', []):
            tur_, _, kl_ = s.partition('/')
            kf = os.path.join(C, tur_, kl_, 'tanimlayici.md' if tur_ == 'tanimlayici' else 'tablo.md')
            if os.path.isfile(kf) and not yeni(bm, kf):
                kaynak_eski.append(s)
    if yeni(bd, bm) and not kaynak_eski:
        ekle(bd, '13_bulgular.docx', 'Bulgular bolumu (secilen analizler, tek belge)')
    else:
        uyari.append('bulgular/bulgular.docx ' + ('kaynak tablolardan eski (%s)' % ', '.join(kaynak_eski) if kaynak_eski else 'metinden eski')
                     + '; bulgular_yaz yeniden calistirilmali, alinmadi')

if not liste:
    hata('toplanacak dosya yok: ' + C)

# sonuc/ yeniden kur (yalnizca kendi kopyalarimiz silinir)
os.makedirs(S, exist_ok=True)
kopyalanamayan = []
for f in os.listdir(S):
    if re.match(r'^\d\d_', f) or f == 'icerik.txt':
        try:
            os.remove(os.path.join(S, f))
        except OSError:
            kopyalanamayan.append(f)
for kaynak, ad, _ in liste:
    try:
        shutil.copy2(kaynak, os.path.join(S, ad))
    except OSError:
        kopyalanamayan.append(ad)
if kopyalanamayan:
    hata('su dosyalar yazilamadi (Word/Excel/SPSS\'te acik olabilir, kapatip tekrar deneyin): ' + ', '.join(kopyalanamayan))

with io.open(os.path.join(S, 'icerik.txt'), 'w', encoding='utf-8-sig') as f:
    f.write('Bu klasordeki dosyalar analiz/%s/_calisma/ altindaki sonuclarin kopyalaridir.\n' % os.path.basename(P))
    f.write('Her calistirmada yeniden olusturulur; kendi dosyalarinizi iki rakam ve _ ile baslayan (or. 04_, 10_) adlarla buraya koymayin.\n\n')
    for _, ad, acik in liste:
        f.write('%-45s %s\n' % (ad, acik))

for u in uyari:
    print('UYARI: ' + u)
for _, ad, _ in liste:
    print('  ' + ad)
print('Dosya sayisi: %d' % len(liste))
print('SONUC: ' + S)

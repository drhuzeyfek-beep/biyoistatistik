# -*- coding: utf-8 -*-
# Kullanicinin sohbette verdigi kararlari kararlar.csv'nin karar sutununa yazar.
# Karar uretmez, tahmin etmez: yalnizca --karar ile verilen degerleri yazar.
# Tek bir gecersiz deger varsa dosyaya hic dokunmaz (cikis 2).
#
# Kullanim:
#   python karar_yaz.py kontrol_klasoru --listele
#   python karar_yaz.py kontrol_klasoru --karar 4=TUT --karar 7=SATIR_SIL [--karar 9=12,5]
#
# --listele : her satiri no, satir, hasta, degisken, deger, sorun, secenekler, karar ile basar
#             (karar bossa BOS). Son satir: BEKLEYEN: n
# --karar   : NO=DEGER. DEGER buyuk/kucuk harf ve Turkce harf farki gozetmeden okunur
#             (HARİC = HARIC). Sayi ve tarih kullanicinin yazdigi gibi saklanir.
# Cikis: 0 yazildi / listelendi, 2 girdi hatasi (dosya degismedi).
import sys, os, io, csv, json, re, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xlsx_oku import fold

RE_LOD = re.compile(r'^ *[<>] *([0-9]+(?:[.,][0-9]+)?) *$')
RE_SAYI = re.compile(r'^-?[0-9]+(?:[.,][0-9]+)?$')
RE_TARIH = re.compile(r'^ *([0-9]{1,2})[./-]([0-9]{1,2})[./-]([0-9]{4}) *$')
SABIT = ('TUT', 'HARIC', 'SATIR_SIL', 'SINIR', 'YARI')


def dur(msg):
    print('DURDURULDU: ' + msg)
    sys.exit(2)


def sayi_mi(s):
    return bool(RE_SAYI.match(str(s).strip().replace('−', '-')))


def tarih_mi(s):
    import datetime
    m = RE_TARIH.match(str(s))
    if not m:
        return False
    try:
        datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        return True
    except ValueError:
        return False


ap = argparse.ArgumentParser(add_help=True)
ap.add_argument('kontrol')
ap.add_argument('--listele', action='store_true')
ap.add_argument('--karar', action='append', default=[])
ap.add_argument('--dosya', default='')
A = ap.parse_args()

if not A.listele and not A.karar:
    dur('--listele ya da en az bir --karar NO=DEGER verin')
kfile = A.dosya or os.path.join(A.kontrol, 'kararlar.csv')
pfile = os.path.join(A.kontrol, 'plan.json')
if not os.path.isfile(kfile):
    dur('karar dosyasi yok: ' + kfile)
if not os.path.isfile(pfile):
    dur('plan.json yok: ' + pfile)
plan = json.load(io.open(pfile, encoding='utf-8'))
byS = {d['sutun']: d for d in plan['degiskenler']}

# --- Okuma (karar_uygula.py ile ayni kural: utf-8-sig ya da cp1254, ; ya da ,) ---
ham = open(kfile, 'rb').read()
try:
    txt = ham.decode('utf-8-sig')
except UnicodeDecodeError:
    txt = ham.decode('cp1254')
satirlar = [l for l in txt.splitlines() if l.strip()]
if not satirlar:
    dur('karar dosyasi bos')
ayr = ';' if satirlar[0].count(';') >= satirlar[0].count(',') else ','
kayit = list(csv.reader(satirlar, delimiter=ayr))
bas = [fold(x) for x in kayit[0]]
if bas[:6] != ['no', 'satir', 'hasta_no', 'sutun', 'degisken', 'deger'] or bas[-1] != 'karar':
    dur('Karar dosyasinin basliklari beklenen gibi degil: ' + ' | '.join(kayit[0]))
i_sec = bas.index('secenekler') if 'secenekler' in bas else None
i_sor = bas.index('sorun') if 'sorun' in bas else None
NK = len(kayit[0])
for r in kayit[1:]:
    while len(r) < NK:
        r.append('')
idx = {}
for i, r in enumerate(kayit[1:], 1):
    no = r[0].strip()
    if no in idx:
        dur('karar dosyasinda ayni no iki kez: ' + no)
    idx[no] = i


def bilgi(r):
    d = byS.get(r[3].strip().upper())
    return {'no': r[0].strip(), 'satir': r[1].strip(), 'hasta': r[2].strip(), 'sutun': r[3].strip(),
            'degisken': r[4].strip(), 'deger': r[5].strip(),
            'sorun': r[i_sor].strip() if i_sor is not None else '',
            'secenekler': r[i_sec].strip() if i_sec is not None else '',
            'karar': r[-1].strip(), 'tip': d['tip'] if d else None}


if A.listele and not A.karar:
    bek = 0
    for r in kayit[1:]:
        b = bilgi(r)
        if not b['karar']:
            bek += 1
        print('no %s | satir %s | hasta %s | %s (%s) | deger: %s | sorun: %s | secenekler: %s | karar: %s'
              % (b['no'], b['satir'], b['hasta'], b['degisken'], b['tip'] or '?', b['deger'], b['sorun'],
                 b['secenekler'], b['karar'] or 'BOS'))
    print('BEKLEYEN: %d / %d' % (bek, len(kayit) - 1))
    sys.exit(0)


def denetle(b, ham_deger):
    """(yazilacak deger, None) ya da (None, hata) doner."""
    k = fold(ham_deger).upper().replace(' ', '')
    tip = b['tip']
    if tip is None:
        return None, 'sutun %s plan.json icinde yok' % b['sutun']
    sec = [fold(x).upper().strip() for x in b['secenekler'].split('|')] if b['secenekler'] else []
    lod = RE_LOD.match(b['deger'])
    izin = '%s' % b['secenekler'] if b['secenekler'] else '?'
    if k in SABIT:
        if sec and k not in sec:
            return None, '"%s" bu satir icin izinli degil (izinli: %s)' % (ham_deger, izin)
        if k in ('SINIR', 'YARI') and (tip != 'sayisal' or not lod):
            return None, '"%s" yalnizca <0,5 gibi sinir degerlerinde kullanilir' % ham_deger
        if k == 'HARIC' and tip == 'kimlik':
            return None, 'kimlik sutununda HARIC olmaz (izinli: %s)' % izin
        if k == 'TUT' and tip == 'sayisal' and not sayi_mi(b['deger']):
            return None, '"%s" sayi degil, TUT uygulanamaz (izinli: %s)' % (b['deger'], izin)
        return k, None
    v = ham_deger.strip()
    if tip == 'sayisal' and sayi_mi(v):
        if sec and not any('SAYI' in x for x in sec):
            return None, 'bu satirda dogru sayi yazilamaz (izinli: %s)' % izin
        return v.replace('−', '-'), None
    if tip == 'tarih' and tarih_mi(v):
        return v, None
    return None, 'gecersiz karar "%s" (izinli: %s)' % (ham_deger, izin)


yeni, hata = {}, []
for a in A.karar:
    if '=' not in a:
        hata.append('"%s": NO=DEGER biciminde degil' % a); continue
    no, deger = a.split('=', 1)
    no = no.strip()
    if no not in idx:
        hata.append('no %s karar dosyasinda yok' % no); continue
    if not deger.strip():
        hata.append('no %s: bos karar yazilmaz' % no); continue
    b = bilgi(kayit[idx[no]])
    v, h = denetle(b, deger)
    if h:
        hata.append('no %s (satir %s, %s): %s' % (no, b['satir'], b['degisken'], h)); continue
    if no in yeni and yeni[no] != v:
        hata.append('no %s icin iki farkli karar verildi' % no); continue
    yeni[no] = v

if hata:
    print('KARAR YAZILMADI (%d sorun):' % len(hata))
    for h in hata:
        print('  ' + h)
    dur('Dosya degistirilmedi.')

mesaj = []
for no, v in yeni.items():
    r = kayit[idx[no]]
    eski = r[-1].strip()
    r[-1] = v
    if not eski:
        mesaj.append('YAZILDI: no %s = %s' % (no, v))
    elif eski != v:
        mesaj.append('DEGISTI: no %s: %s -> %s' % (no, eski, v))
    else:
        mesaj.append('AYNI: no %s = %s' % (no, v))

# Atomik yazma: once gecici dosya, sonra yer degistirme. Excel dosyayi kilitlediyse yarim dosya kalmaz.
tmp = kfile + '.yaz_tmp'
try:
    with io.open(tmp, 'w', encoding='utf-8-sig', newline='') as f:
        csv.writer(f, delimiter=ayr).writerows(kayit)
    os.replace(tmp, kfile)
except OSError as e:
    if os.path.exists(tmp):
        os.remove(tmp)
    dur('karar dosyasi yazilamadi, Excel\'de acik olabilir; kapatip tekrar deneyin (%s)' % e)
for m in mesaj:
    print(m)

# Geri oku ve dogrula
geri = list(csv.reader([l for l in io.open(kfile, encoding='utf-8-sig').read().splitlines() if l.strip()], delimiter=ayr))
if geri != kayit:
    print('HATA: yazilan dosya geri okundugunda beklenenle uyusmadi: ' + kfile)
    sys.exit(1)
bek = sum(1 for r in kayit[1:] if not r[-1].strip())
print('BEKLEYEN: %d / %d' % (bek, len(kayit) - 1))

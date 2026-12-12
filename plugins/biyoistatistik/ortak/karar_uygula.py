# -*- coding: utf-8 -*-
# Karar listesini uygular ve temiz veri dosyasi uretir. Hicbir karar tahmin edilmez:
# bos, gecersiz veya celiskili karar varsa hicbir sey yapilmadan durur.
# Kullanim: python karar_uygula.py veri.xlsx kontrol_klasoru [kararlar.csv] [cikti_klasoru] [--motor spss|jamovi]
# Motor: spss -> temiz.sav (SPSS uygular, Python dogrular); jamovi -> temiz.csv + temiz_meta.json (Python yazar;
# Excel R/openxlsx ile ikinci kez okunur, yazilan dosya R ile geri okunup dogrulanir). Varsayilan: SPSS Python'u
# ile calisiliyorsa spss, degilse jamovi. Projenin motoru bu secimle belirlenir; analizler veri dosyasindan anlar.
import sys, os, io, csv, json, hashlib, re, datetime, importlib.util
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xlsx_oku import oku, tablo, fold

def dur(msg):
    print('DURDURULDU: ' + msg)
    sys.exit(2)

a = sys.argv[1:]
MOTOR = None
if '--motor' in a:
    i_ = a.index('--motor'); MOTOR = a[i_ + 1] if i_ + 1 < len(a) else ''; del a[i_:i_ + 2]
    if MOTOR not in ('spss', 'jamovi'):
        dur('--motor spss ya da jamovi olmali')
if MOTOR is None:
    MOTOR = 'spss' if importlib.util.find_spec('spss') else 'jamovi'
if len(a) < 2:
    dur('kullanim: karar_uygula.py veri.xlsx kontrol_klasoru [kararlar.csv] [cikti_klasoru]')
xlsx, kont = a[0], a[1]
kfile = a[2] if len(a) > 2 and a[2] else os.path.join(kont, 'kararlar.csv')
out = os.path.abspath(a[3] if len(a) > 3 else os.path.join(os.path.dirname(os.path.abspath(kont)), 'temiz'))
plan = json.load(io.open(os.path.join(kont, 'plan.json'), encoding='utf-8'))
if hashlib.sha256(open(xlsx, 'rb').read()).hexdigest() != plan['sha256']:
    dur('Excel dosyasi karar listesi uretildikten sonra degismis. Once karar_uret.py yeniden calistirilmali.')
if plan.get('baslik_satiri', 1) != 1:
    dur('Baslik 1. satirda degil; bu surum desteklemiyor.')
sayfa = [s for s in oku(xlsx) if s['name'] == plan['sayfa']]
if not sayfa:
    dur('Sayfa bulunamadi: ' + plan['sayfa'])
_, rows, bos, _ = tablo(sayfa[0])
BOS = sorted(set(bos) | set(plan.get('bos_satirlar', [])))
DEG = sorted(plan['degiskenler'], key=lambda d: d['c'])
byS = {d['sutun']: d for d in DEG}
KIM = [d for d in DEG if d['tip'] == 'kimlik'][0]
ESLE = {d['spss_ad']: {k.strip(): v for k, v in d['kategori_esle'].items()} for d in DEG}
KOD = {}
for d in DEG:
    etk = []
    for v in ESLE[d['spss_ad']].values():
        if v not in etk:
            etk.append(v)
    KOD[d['spss_ad']] = {v: i + 1 for i, v in enumerate(etk)}

RE_LOD = re.compile(r'^ *[<>] *([0-9]+(?:[.,][0-9]+)?) *$')
RE_SAYI = re.compile(r'^-?[0-9]+(?:[.,][0-9]+)?$')
RE_TARIH = re.compile(r'^ *([0-9]{1,2})[./-]([0-9]{1,2})[./-]([0-9]{4}) *$')

def sayi(s):
    s = str(s).strip().replace('−', '-')
    return float(s.replace(',', '.')) if RE_SAYI.match(s) else None

def tarih(s):
    m = RE_TARIH.match(str(s))
    if not m:
        return None
    try:
        return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None

# --- Karar dosyasi (Excel'de kaydedilmis olabilir: cp1254, ; veya ,) ---
ham = open(kfile, 'rb').read()
try:
    txt = ham.decode('utf-8-sig')
except UnicodeDecodeError:
    txt = ham.decode('cp1254')
satirlar = [l for l in txt.splitlines() if l.strip()]
ayr = ';' if satirlar[0].count(';') >= satirlar[0].count(',') else ','
kayit = list(csv.reader(satirlar, delimiter=ayr))
bas = [fold(x) for x in kayit[0]]
if bas[:6] != ['no', 'satir', 'hasta_no', 'sutun', 'degisken', 'deger'] or bas[-1] != 'karar':
    dur('Karar dosyasinin basliklari beklenen gibi degil: ' + ' | '.join(kayit[0]))

hata, uyari, yok_sayilan, K = [], [], [], []
for r in kayit[1:]:
    if len(r) < 7:
        hata.append('Eksik alanli satir: ' + ayr.join(r)); continue
    try:
        s = int(float(r[1]))
    except ValueError:
        hata.append('no %s: satir numarasi okunamadi' % r[0]); continue
    d = byS.get(r[3].strip().upper())
    if d is None:
        hata.append('no %s: bilinmeyen sutun %s' % (r[0], r[3])); continue
    if s not in rows:
        hata.append('no %s: Excel satiri %d bos veya yok' % (r[0], s)); continue
    K.append({'no': r[0].strip(), 's': s, 'd': d, 'hasta': r[2].strip(), 'deger': r[5].strip(),
              'ham': r[-1].strip(), 'k': fold(r[-1]).upper().replace(' ', ''), 'cell': rows[s].get(d['c'])})

SIL = sorted({x['s'] for x in K if x['k'] == 'SATIR_SIL'})
IZIN = {'kimlik': 'TUT | SATIR_SIL', 'sayisal': 'TUT | HARIC | SATIR_SIL | dogru sayi',
        'tarih': 'TUT | HARIC | SATIR_SIL | GG.AA.YYYY', 'kategorik': 'TUT | HARIC | SATIR_SIL'}
UYG, META = {}, {}
for x in K:
    no, s, d, k, cell = x['no'], x['s'], x['d'], x['k'], x['cell']
    tip, ad = d['tip'], d['spss_ad']
    etiket = 'no %s (satir %d, %s)' % (no, s, ad)
    if k == 'SATIR_SIL':
        continue
    if s in SIL:
        if k:
            yok_sayilan.append(etiket + ': satir silindigi icin uygulanmadi')
        continue
    if k == '':
        hata.append(etiket + ': karar bos'); continue
    metin = cell[1] if cell and cell[0] == 'metin' else None
    lod = RE_LOD.match(metin) if metin is not None else None
    v = None
    if k == 'TUT':
        neden = None
        if tip == 'sayisal' and cell and cell[0] != 'sayi' and sayi(cell[1]) is None:
            neden = 'sayi degil; HARIC, SINIR/YARI veya dogru sayi yazin'
        elif tip == 'kategorik' and cell and str(cell[1]).strip() not in ESLE[ad]:
            neden = 'tanimli bir kategori degil'
        elif tip == 'tarih' and cell and cell[0] != 'tarih':
            neden = 'tarih degil; HARIC veya GG.AA.YYYY yazin'
        if neden:
            hata.append('%s: "%s" %s, TUT uygulanamaz' % (etiket, cell[1], neden)); continue
        v = ('TUT', None)
    elif k == 'HARIC' and tip != 'kimlik':
        v = ('HARIC', None)
    elif k in ('SINIR', 'YARI') and tip == 'sayisal' and lod:
        L = float(lod.group(1).replace(',', '.'))
        v = ('SAYI', L if k == 'SINIR' else L / 2)
    elif tip == 'sayisal' and sayi(x['ham']) is not None:
        v = ('SAYI', sayi(x['ham']))
    elif tip == 'tarih' and tarih(x['ham']) is not None:
        v = ('TARIH', tarih(x['ham']))
    if v is None:
        hata.append('%s: gecersiz karar "%s" (izinli: %s)' % (etiket, x['ham'], IZIN[tip] + (' | SINIR | YARI' if lod else '')))
        continue
    key = (s, ad)
    if key in UYG and UYG[key] != v:
        hata.append(etiket + ': ayni hucre icin celiskili iki karar'); continue
    UYG[key], META[key] = v, x

# --- Kararsiz kalan sorunlu hucre var mi? ---
for s in sorted(rows):
    if s in SIL:
        continue
    for d in DEG:
        cell, ad = rows[s].get(d['c']), d['spss_ad']
        if cell is None or (s, ad) in UYG:
            continue
        t, val = cell
        if d['tip'] == 'sayisal' and t != 'sayi' and sayi(val) is None:
            neden = 'sayi degil'
        elif d['tip'] == 'kategorik' and str(val).strip() not in ESLE[ad]:
            neden = 'tanimli kategori degil'
        elif d['tip'] == 'tarih' and t != 'tarih':
            neden = 'tarih degil'
        elif d['tip'] == 'kimlik' and t not in ('sayi', 'metin'):
            neden = 'kimlik okunamadi'
        else:
            continue
        hata.append('Satir %d, %s: "%s" %s ve karar listesinde yok' % (s, ad, val, neden))

ids = {}
for s in rows:
    if s not in SIL and KIM['c'] in rows[s]:
        ids.setdefault(str(rows[s][KIM['c']][1]), []).append(s)
for kk, ss in sorted(ids.items()):
    if len(ss) > 1:
        uyari.append('%s %s birden fazla satirda kaldi: %s (TUT secildi)' % (KIM['spss_ad'], kk, ', '.join(map(str, sorted(ss)))))

if hata:
    print('KARAR LISTESINDE SORUN VAR (%d):' % len(hata))
    for h in hata:
        print('  ' + h)
    dur('Hicbir degisiklik yapilmadi.')

# --- Beklenen degerler: Excel + kararlardan, SPSS'ten bagimsiz ---
SPSS0 = datetime.date(1582, 10, 14)
GUN = (datetime.date(1899, 12, 30) - SPSS0).days

def bekle(s, d):
    ad = d['spss_ad']; kr = UYG.get((s, ad), ('TUT', None)); cell = rows[s].get(d['c'])
    if kr[0] == 'HARIC': return None
    if kr[0] == 'SAYI': return kr[1]
    if kr[0] == 'TARIH': return (kr[1] - SPSS0).days * 86400.0
    if cell is None: return None
    t, val = cell
    if d['tip'] == 'kimlik': return val
    if d['tip'] == 'sayisal': return val if t == 'sayi' else sayi(val)
    if d['tip'] == 'tarih': return (GUN + val) * 86400.0
    return KOD[ad][ESLE[ad][str(val).strip()]]

def esit(e, g, tarihmi):
    if isinstance(g, str): g = g.strip() or None
    if isinstance(e, str): e = e.strip() or None
    if e is None or g is None: return e is None and g is None
    if isinstance(g, str) or isinstance(e, str):
        e = '%g' % e if isinstance(e, float) else e
        g = '%g' % g if isinstance(g, float) else g
        return e == g
    return abs(e - g) <= (1.0 if tarihmi else 1e-9 * max(1.0, abs(e)))

def yeni(v):
    if v[0] == 'HARIC': return '(eksik / analiz disi)'
    if v[0] == 'SAYI': return '%g' % v[1]
    if v[0] == 'TARIH': return v[1].strftime('%d.%m.%Y')
    return 'degismedi'

def rapor(kalan, orj_notu):
    R = ['UYGULANAN KARARLAR', 'Kaynak: ' + os.path.abspath(xlsx), 'Karar dosyasi: ' + os.path.abspath(kfile), '']
    for key in sorted(UYG, key=lambda k: (int(META[k]['no']) if META[k]['no'].isdigit() else 0)):
        x = META[key]
        R.append('no %s | satir %d | %s %s | %s: %s -> %s (%s)' % (
            x['no'], key[0], KIM['spss_ad'], x['hasta'], key[1], x['deger'], yeni(UYG[key]), x['ham']))
    R += ['', 'SILINEN SATIRLAR (SATIR_SIL): ' + (', '.join(map(str, SIL)) or 'yok'),
          'BOS SATIRLAR (cikarildi): ' + (', '.join(map(str, BOS)) or 'yok')]
    if yok_sayilan:
        R += ['', 'UYGULANMAYAN (satir silindi):'] + ['  ' + y for y in yok_sayilan]
    if uyari:
        R += ['', 'UYARILAR:'] + ['  ' + u for u in uyari]
    R += ['', 'Kalan vaka: %d' % kalan, orj_notu, 'Cikti: ' + out]
    with io.open(os.path.join(out, 'degisiklikler.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(R) + '\n')
    print('\n'.join(R))

if MOTOR == 'jamovi':
    import karar_jamovi
    karar_jamovi.uygula(globals())
    sys.exit(0)

# --- SPSS ---
for f_ in ('temiz.csv', 'temiz_meta.json'):  # proje tek motorla calisir: eski jamovi ciktisi kaldirilir
    if os.path.exists(os.path.join(out, f_)):
        os.remove(os.path.join(out, f_)); print('NOT: onceki jamovi ciktisi (%s) kaldirildi; proje SPSS motoruyla devam ediyor.' % f_)
import locale
locale.setlocale(locale.LC_ALL, 'English_United States.1252')
import spss
try:
    spss.Submit("SET LOCALE='English_United States.1252'.")
except Exception as e:
    print('locale bootstrap:', e)
os.makedirs(out, exist_ok=True)
log = []

def sub(lines):
    txt = '\n'.join(lines)
    log.append(txt)
    try:
        spss.Submit(txt)
    except spss.SpssError as e:
        print('SPSS HATASI:', e); print(txt); raise

def q(s):
    return "'" + str(s).replace("'", "''") + "'"

def oku_spss():
    ad = [spss.GetVariableName(i) for i in range(spss.GetVariableCount())]
    c = spss.Cursor(accessType='r'); c.SetUserMissingInclude(True); r = c.fetchall(); c.close()
    return {nm: i for i, nm in enumerate(ad)}, r

sub(['SET DECIMAL=DOT.',
     'GET DATA /TYPE=XLSX /FILE=%s /SHEET=NAME %s /CELLRANGE=FULL' % (q(os.path.abspath(xlsx)), q(plan['sayfa'])),
     '  /READNAMES=ON /ASSUMEDSTRWIDTH=256.'])
n = spss.GetVariableCount()
if n != len(DEG):
    dur('SPSS %d sutun okudu, plan %d sutun bekliyor.' % (n, len(DEG)))
eski = [spss.GetVariableName(i) for i in range(n)]
ren = [(o, d['spss_ad']) for o, d in zip(eski, DEG) if o != d['spss_ad']]
if ren:
    sub(['RENAME VARIABLES (%s = %s).' % (' '.join(o for o, _ in ren), ' '.join(y for _, y in ren))])
sub(['* Orijinal Excel satir numarasi (baslik = satir 1).', 'COMPUTE satir = $CASENUM + 1.',
     'FORMATS satir (F6.0).', 'EXECUTE.'])
TIP = {spss.GetVariableName(i): spss.GetVariableType(i) for i in range(spss.GetVariableCount())}

# Hizalama: SPSS satiri ile Excel satiri ayni hasta mi?
ix, rw = oku_spss()
for r in rw:
    s = int(r[ix['satir']])
    e = rows[s].get(KIM['c'], (None, None))[1] if s in rows else None
    if not esit(e, r[ix[KIM['spss_ad']]], False):
        dur('SPSS satir %d Excel ile hizali degil (Excel %r, SPSS %r).' % (s, e, r[ix[KIM['spss_ad']]]))

def yorum(key):
    x = META[key]
    return '* Karar no %s: satir %d, %s %s, Excel degeri [%s], karar %s.' % (
        x['no'], key[0], KIM['spss_ad'], x['hasta'], x['deger'], x['ham'])

def ata(ad, key, v):
    s = key[0]
    if v[0] == 'HARIC': return 'IF (satir = %d) %s = $SYSMIS.' % (s, ad)
    if v[0] == 'SAYI': return 'IF (satir = %d) %s = %r.' % (s, ad, v[1])
    return 'IF (satir = %d) %s = DATE.DMY(%d, %d, %d).' % (s, ad, v[1].day, v[1].month, v[1].year)

for d in DEG:
    ad, tip = d['spss_ad'], d['tip']
    if tip == 'kimlik':
        continue
    L = ['* --- %s (%s, Excel sutun %s) ---.' % (ad, tip, d['sutun'])]
    if tip == 'sayisal':
        if TIP[ad] == 0:
            L += ['COMPUTE %s_orj = %s.' % (ad, ad)]
        else:
            L += ['RENAME VARIABLES (%s = %s_orj).' % (ad, ad), 'NUMERIC %s (F12.3).' % ad,
                  "COMPUTE %s = NUMBER(REPLACE(LTRIM(RTRIM(%s_orj)), ',', '.'), F16.0)." % (ad, ad)]
    elif tip == 'tarih':
        if TIP[ad] != 0:
            dur('%s tarih sutunu metin olarak okundu; bu surum desteklemiyor.' % ad)
        L += ['COMPUTE %s_orj = %s.' % (ad, ad), 'FORMATS %s_orj (DATE11).' % ad]
    elif tip == 'kategorik':
        if TIP[ad] == 0:
            dur('%s kategorik sutunu sayisal okundu; bu surum desteklemiyor.' % ad)
        grp = {}
        for k2, v2 in ESLE[ad].items():
            grp.setdefault(KOD[ad][v2], []).append(q(k2))
        L += ['RENAME VARIABLES (%s = %s_orj).' % (ad, ad), 'STRING kat_t (A256).',
              'COMPUTE kat_t = LTRIM(RTRIM(%s_orj)).' % ad,
              'RECODE kat_t %s (ELSE = SYSMIS) INTO %s.' % (
                  ' '.join('(%s = %d)' % (','.join(g), c) for c, g in sorted(grp.items())), ad),
              'VALUE LABELS %s %s.' % (ad, ' '.join('%d %s' % (c, q(e)) for e, c in KOD[ad].items())),
              'FORMATS %s (F2.0).' % ad]
    else:
        dur('Bilinmeyen degisken tipi: %s (%s)' % (tip, ad))
    for key in sorted(k for k in UYG if k[1] == ad):
        L.append(yorum(key))
        L.append('*   TUT: deger degistirilmedi.' if UYG[key][0] == 'TUT' else ata(ad, key, UYG[key]))
    L.append('EXECUTE.')
    if tip == 'kategorik':
        L.append('DELETE VARIABLES kat_t.')
    sub(L)

cik = sorted(set(SIL) | set(BOS))
if cik:
    sub(['* Cikarilan satirlar: SATIR_SIL %s, bos satir %s.' % (SIL or '-', BOS or '-'),
         'COMPUTE sil_ = ANY(satir, %s).' % ', '.join(map(str, cik)),
         'SELECT IF sil_ = 0.', 'EXECUTE.', 'DELETE VARIABLES sil_.'])

lab = []
for d in DEG:
    lab.append('%s %s' % (d['spss_ad'], q(d['baslik'])))
    if d['tip'] != 'kimlik':
        lab.append('%s_orj %s' % (d['spss_ad'], q(d['baslik'] + ' (Excel orijinali)')))
sub(['VARIABLE LABELS ' + ' /'.join(lab) + " /satir 'Excel satir numarasi'."])

# --- Bagimsiz dogrulama ---
ix, rw = oku_spss()
bek_s = sorted(s for s in rows if s not in SIL)
gel_s = [int(r[ix['satir']]) for r in rw]
uyum = []
if gel_s != bek_s:
    uyum.append('Kalan satirlar farkli: SPSS %s, beklenen %s' % (gel_s, bek_s))
kn = 0
for r in rw:
    s = int(r[ix['satir']])
    if s not in rows:
        continue
    for d in DEG:
        e, g = bekle(s, d), r[ix[d['spss_ad']]]
        kn += 1
        if not esit(e, g, d['tip'] == 'tarih'):
            uyum.append('Satir %d | %s: SPSS %r, beklenen %r' % (s, d['spss_ad'], g, e))
if uyum:
    print('!!! DOGRULAMA BASARISIZ, dosya kaydedilmedi:')
    print('\n'.join(uyum))
    sys.exit(1)
print('Dogrulama: %d satir x %d degisken = %d hucre Excel ve kararlardan yeniden hesaplandi, uyumsuzluk yok.' % (len(rw), len(DEG), kn))

sav = os.path.join(out, 'temiz.sav').replace(os.sep, '/')
sub(['SAVE OUTFILE=%s /KEEP=satir ALL.' % q(sav)])
with io.open(os.path.join(out, 'temizle.sps'), 'w', encoding='utf-8-sig') as f:
    f.write('* Otomatik uretilen temizlik sozdizimi (karar_uygula.py).\n\n' + '\n\n'.join(log) + '\n')

rapor(spss.GetCaseCount(), 'Her degiskenin Excel orijinali <ad>_orj olarak dosyada duruyor.')

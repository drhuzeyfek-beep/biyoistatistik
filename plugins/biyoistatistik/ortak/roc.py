# -*- coding: utf-8 -*-
# ROC analizi: bir ya da daha fazla sayisal belirtecin ikili bir durumu (hastalik var/yok) ayirt etme gucu.
#   - Her belirtec AYRI analiz edilir (o belirtecte ve durumda verisi olan hastalar): AUC, %95 GA (DeLong),
#     AUC=0.5 icin p; Youden indeksine gore kesim noktasi, duyarlilik, ozgulluk, PPV, NPV.
#   - Iki ya da daha fazla belirtec varsa AUC'ler, tum belirtecleri olan ORTAK hastalarda DeLong testiyle
#     ikili karsilastirilir (ikinci tablo).
#   - Yon: belirtec basina arastirmaci belirtir (buyuk: buyuk deger pozitif, kucuk: kucuk deger pozitif);
#     belirtilmezse buyuk. AUC<0.5 cikarsa yon kendiliginden cevrilmez, notta uyarilir.
#   - Pozitif durum: varsayilan buyuk kodlu duzey (lojistikle ayni kural); --pozitif <kod|etiket> ile degisir.
# Sayilar SPSS 27 ROC ANALYSIS ciktisindan alinir (standart hata ve fark testi DeLong; tek belirtecte DeLong icin
# belirtec kopyasiyla eslestirilmis tasarim kullanilir, bkz. asagi). --dogrula ile her sayi
# Python'da bagimsiz hesaplanir (roc_istat.py); tek uyumsuzlukta tablo.md yazilmaz.
#
# Kullanim: spss_py.sh roc.py temiz.sav plan.json cikti --durum <degisken> --belirtecler "crp,albumin:kucuk"
#           [--pozitif <kod|etiket>] [--dogrula]
# Cikis kodlari: 0 basarili, 1 dogrulama basarisiz, 2 kullanim/veri hatasi, 3 SPSS Python yok (spss_py.sh).
import sys, os, io, json, math, locale, argparse, itertools
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor
from istat import holm
from roc_istat import auc_delong, delong_fark, youden, youden_sec, kestirim, dortlu, egri
ESIK_GRUP = 10  # pozitif ya da negatif grupta bundan az hasta varsa uyari

ap = argparse.ArgumentParser()
ap.add_argument('sav'); ap.add_argument('plan'); ap.add_argument('cikti')
ap.add_argument('--durum', required=True); ap.add_argument('--belirtecler', required=True)
ap.add_argument('--pozitif'); ap.add_argument('--dogrula', action='store_true')
A = ap.parse_args()
DOGRULA = A.dogrula
ISTENDI = DOGRULA  # --dogrula verildi mi
sav, out = os.path.abspath(A.sav), os.path.abspath(A.cikti)
JAMOVI = motor.jamovi_mi(sav)
if JAMOVI:
    DOGRULA = True  # jamovi: degerler hep karsilastirma yolundan gecer (eksik deger denetimi); uyum yalniz --dogrula ile degerlendirilir
    sys.stdout.reconfigure(encoding='utf-8')
plan = json.load(io.open(A.plan, encoding='utf-8'))
PD = {d['spss_ad']: d for d in plan['degiskenler']}


def dur(msj):
    print('DURDURULDU: ' + msj); sys.exit(2)


BEL = []  # (ad, kucuk, yon_belirtildi)
for parca in [x.strip() for x in A.belirtecler.split(',') if x.strip()]:
    ad, _, yon = parca.partition(':')
    ad, yon = ad.strip(), yon.strip().lower()
    if yon not in ('', 'buyuk', 'büyük', 'kucuk', 'küçük'):
        dur("belirtec '%s': yon 'buyuk' ya da 'kucuk' olmali" % parca)
    BEL.append((ad, yon in ('kucuk', 'küçük'), bool(yon)))
if not BEL: dur('--belirtecler bos')
if len(set(b[0] for b in BEL)) != len(BEL): dur('ayni belirtec birden fazla verilmis')

if not JAMOVI:
    locale.setlocale(locale.LC_ALL, 'English_United States.1252')
    import spss
    try:
        spss.Submit("SET LOCALE='English_United States.1252'.")
    except Exception as e:
        print('locale bootstrap:', e)


def q(s):
    return "'" + str(s).replace("'", "''") + "'"


if JAMOVI:
    try:
        KOLV, META = motor.veri_oku(sav)
    except motor.MotorHatasi as e:
        dur(str(e))
    ADLAR = list(KOLV)
    TIPM = {x['ad']: x.get('tip') for x in META.get('degiskenler', [])}
    _et = motor.etiketler(META)
    etiket = {v: _et.get(v, {}) for v in ADLAR}
else:
    spss.Submit('SET OLANG=ENGLISH DECIMAL=DOT TVARS=NAMES TNUMBERS=VALUES.\nGET FILE=%s.' % q(sav.replace(os.sep, '/')))
    if os.environ.get('BIYO_AYRINTI') != '1':
        spss.SetOutput('OFF')
    ADLAR = [spss.GetVariableName(i) for i in range(spss.GetVariableCount())]
    etiket = {}
    try:
        import spssaux
        vd = spssaux.VariableDict()
        for v in ADLAR:
            try:
                etiket[v] = {float(k_): s for k_, s in vd[v].ValueLabels.items()}
            except Exception:
                etiket[v] = {}
    except Exception as e:
        print('deger etiketleri okunamadi:', e)


def plan_tip(v):
    if v not in PD: dur('%s plan.json icinde yok' % v)
    if v not in ADLAR: dur('%s veri dosyasinda (%s) yok' % (v, os.path.basename(sav)))
    if (TIPM.get(v) not in ('sayisal', 'kategorik')) if JAMOVI else spss.GetVariableType(ADLAR.index(v)) != 0:
        dur('%s metin (string) olarak kayitli; betik sayi kodlu degisken bekler. /biyoistatistik:veri-temizle yeniden calistirilmali.' % v)
    return PD[v]['tip']


DV = A.durum
if plan_tip(DV) != 'kategorik': dur('durum degiskeni %s plan.json icinde kategorik olmali' % DV)
for b in BEL:
    if b[0] == DV: dur('durum degiskeni belirtec olarak verilemez')
    if plan_tip(b[0]) != 'sayisal': dur('belirtec %s plan.json icinde sayisal olmali (tip: %s)' % (b[0], PD[b[0]]['tip']))
tum = [DV] + [b[0] for b in BEL]
CAKISAN = [v for v in ADLAR if v.upper() in set(['K%d' % k for k in range(1, len(BEL) + 1)] + ['KOPYA_%d' % k for k in range(1, len(BEL) + 1)])]
if CAKISAN and not JAMOVI:  # jamovi kipinde calisma degiskeni olusturulmaz
    dur('veride betigin calisma degiskenleriyle ayni adli degisken var (%s); bu degiskenin adi veri-temizle oncesinde degistirilmeli.' % ', '.join(CAKISAN))
if JAMOVI:
    rows = list(zip(*[KOLV[v] for v in tum]))
else:
    cur = spss.Cursor([ADLAR.index(v) for v in tum], accessType='r'); rows = cur.fetchall(); cur.close()
kodlar = sorted(set(r[0] for r in rows if r[0] is not None))
dlab = etiket.get(DV, {})
def dad(c): return str(dlab.get(float(c), '%g' % c)).strip()
if len(kodlar) != 2:
    dur('durum degiskeni %s veride tam iki duzeyli olmali; bulunan: %s' % (DV, ', '.join('%g=%s' % (c, dad(c)) for c in kodlar) or 'yok'))
if A.pozitif:
    es = [c for c in kodlar if A.pozitif.strip().casefold() in ('%g' % c, dad(c).casefold())]
    if len(es) != 1: dur('--pozitif %s durum duzeylerinden biri olmali: %s' % (A.pozitif, ', '.join('%g=%s' % (c, dad(c)) for c in kodlar)))
    POZ = es[0]; POZ_BELIRTILDI = True
else:
    POZ = kodlar[-1]; POZ_BELIRTILDI = False
NEG = [c for c in kodlar if c != POZ][0]
BASLIK = {b[0]: PD[b[0]].get('baslik') or b[0] for b in BEL}
DBAS = PD[DV].get('baslik') or DV

# ---------------- SPSS ----------------
os.makedirs(out, exist_ok=True)


def jsay(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)): return None
    return None if math.isnan(x) or math.isinf(x) else float(x)


if JAMOVI:
    try:
        J, _ = motor.r_calistir('roc', {'veri': sav, 'meta': os.path.join(os.path.dirname(sav), motor.META), 'durum': DV,
                                        'poz': POZ, 'neg': NEG, 'belirtecler': [{'ad': b[0], 'kucuk': b[1]} for b in BEL],
                                        'ortak': False}, os.path.join(out, '_motor'), 'roc')
    except motor.MotorHatasi as e:
        dur(str(e))
    print('motor: jamovi %s (R %s, ROCR %s)' % (motor.surum().get('jamovi'), J['motor']['R'], J['motor']['ROCR']))
else:
    import spv
    SPV = spv.baslat(out)
NS = '{http://www.ibm.com/software/analytics/spss/xml/oms}'


def calistir(ad, komutlar):
    f = os.path.join(out, ad + '.xml').replace(os.sep, '/')
    try:
        spss.Submit('\n'.join(["OMS /SELECT TABLES /DESTINATION FORMAT=OXML OUTFILE=%s /TAG='k'." % q(f)] + komutlar + ["OMSEND TAG=['k']."]))
    except Exception as e:
        try: spss.Submit("OMSEND TAG=['k'].")
        except Exception: pass
        dur('SPSS komutu calismadi (%s): %s. ROC ANALYSIS komutu SPSS 26 ve uzerini gerektirir; ayrinti spss_cikti.spv '
            'dosyasinda.' % (e, ' / '.join(k for k in komutlar if k.startswith('ROC'))))
    H = []
    def gez(el, st, yol):
        t = el.tag.replace(NS, '')
        if t == 'pivotTable': st = el.get('subType')
        if t in ('dimension', 'category', 'group'):
            yol = yol + [(el.get('text') or '').strip()]
        if t == 'cell':
            n = el.get('number')
            H.append((st, yol, float(n) if n not in (None, '') else None)); return
        for ch in el: gez(ch, st, yol)
    gez(ET.parse(f).getroot(), None, [])
    if os.environ.get('BIYO_YOL') == '1':
        for st, yol, n in H:
            if n is not None: print('  YOL %s | %s | %s' % (st, ' > '.join(y for y in yol if y), n))
    return H


def bul(H, st, *parca):
    def esit(y, a): return y.lower().startswith(a[1:].lower()) if a.startswith('~') else y.lower() == a.lower()
    for s, yol, n in H:
        if n is None or (st and (s or '').lower() != st.lower()): continue
        i = 0
        for p in parca:
            alts = p if isinstance(p, (list, tuple)) else [p]
            while i < len(yol) and not any(esit(yol[i], a) for a in alts): i += 1
            if i == len(yol): break
            i += 1
        else:
            return n
    return None


def koordinatlar(H, v):
    """SPSS 'Coordinates of the ROC Curve' tablosu -> [(kesim, duyarlilik, ozgulluk)]"""
    sat = {}
    for s, yol, n in H:
        if n is None or (s or '') != 'Coordinates of the ROC Curve' or v not in yol or 'Coordinates' not in yol: continue
        i = yol.index('Coordinates')
        if i + 1 >= len(yol): continue
        r = sat.setdefault(yol[i + 1], {})
        son = yol[-1]
        if son.startswith('Positive if'): r['c'] = n
        elif son == 'Sensitivity': r['se'] = n
        elif son == '1 - Specificity': r['fp'] = n
    return [(r['c'], r['se'], 1 - r['fp']) for k, r in sorted(sat.items(), key=lambda kv: float(kv[0]) if kv[0].lstrip('-').isdigit() else 0)
            if {'c', 'se', 'fp'} <= set(r)]


UYUM = []
YEDEK = []


def kontrol(ne, py, sp, tol=None):
    if not DOGRULA:
        if sp is None and py is not None: YEDEK.append(ne)
        return py if sp is None else sp
    if py is None or (isinstance(py, float) and py != py):
        UYUM.append((ne, py, sp, 'OK' if sp is None else 'UYUMSUZ')); return sp
    if sp is None:
        UYUM.append((ne, py, None, 'JAMOVI_YOK' if JAMOVI else 'SPSS_YOK')); return py
    t = tol if tol is not None else max(5e-4, 1e-3 * abs(sp))
    UYUM.append((ne, py, sp, 'OK' if abs(py - sp) <= t else 'UYUMSUZ'))
    return sp


def roc_komut(degiskenler, kucuk, cift=False):
    return ('ROC ANALYSIS %s BY %s (%g) /PLOT CURVE=NONE MODELQUALITY=FALSE /PRINT SE=TRUE COORDINATES=ROC '
            '/CRITERIA CUTOFF=INCLUDE TESTPOS=%s DISTRIBUTION=FREE CI=95 /DESIGN PAIR=%s /MISSING USERMISSING=EXCLUDE.'
            % (' '.join(degiskenler), DV, POZ, 'SMALL' if kucuk else 'LARGE', 'TRUE' if cift else 'FALSE'))


sonuc = {'durum': DV, 'durum_baslik': PD[DV].get('baslik') or DV, 'pozitif': {'kod': POZ, 'etiket': dad(POZ), 'belirtildi': POZ_BELIRTILDI},
         'negatif': {'kod': NEG, 'etiket': dad(NEG)}, 'belirtecler': [], 'karsilastirmalar': []}
NOT = []
for j, (v, kucuk, yb) in enumerate(BEL, 1):
    i = j  # rows icinde sutun
    pos = [r[i] for r in rows if r[0] == POZ and r[i] is not None]
    neg = [r[i] for r in rows if r[0] == NEG and r[i] is not None]
    eksik = sum(1 for r in rows if r[0] is not None and r[i] is None)
    R = {'ad': v, 'baslik': BASLIK[v], 'kucuk': kucuk, 'yon_belirtildi': yb, 'n_pozitif': len(pos), 'n_negatif': len(neg), 'eksik': eksik}
    if len(pos) < 2 or len(neg) < 2 or len(set(pos + neg)) < 2:
        NOT.append('%s: pozitif ya da negatif grupta en az iki ölçüm ve en az iki farklı değer gerekir (pozitif %d, negatif %d); analiz yapılmadı.' % (BASLIK[v], len(pos), len(neg)))
        continue
    if JAMOVI:
        JR = (J.get('belirtecler') or {}).get(v) or {}
        if 'hata' in JR: NOT.append('%s: jamovi (R) hatası: %s' % (BASLIK[v], JR['hata']))
        kontrol(v + '.n_pozitif', float(len(pos)), jsay(JR.get('n_pozitif')), 0)
        kontrol(v + '.n_negatif', float(len(neg)), jsay(JR.get('n_negatif')), 0)
        D = auc_delong(pos, neg, kucuk)
        R['auc'] = kontrol(v + '.auc', D['auc'], jsay(JR.get('auc')), 1e-9)
        # DeLong standart hatasi, GA ve p jamovi'de yok: yalniz Python (notta yazilir)
        R['se'], R['ga_alt'], R['ga_ust'], R['p'] = D['se'], D['ga_alt'], D['ga_ust'], D['p']
        Ypy = youden(pos, neg, kucuk)
        egri_py = egri(pos, neg, kucuk)
        pn = sorted((b_, c_) for a_, b_, c_ in egri_py)
        jd, jo = JR.get('duy') or [], JR.get('ozg') or []
        jn = sorted(zip([jsay(x_) for x_ in jd], [jsay(x_) for x_ in jo])) if None not in [jsay(x_) for x_ in jd + jo] else []
        kontrol(v + '.egri_nokta_sayisi', float(len(pn)), float(len(jn)) if jn else None, 0)
        if jn and len(jn) == len(pn):
            kontrol(v + '.egri_en_buyuk_fark', 0.0, max(max(abs(a_[0] - b_[0]), abs(a_[1] - b_[1])) for a_, b_ in zip(pn, jn)), 1e-9)
        R['egri'] = [list(x) for x in sorted(egri_py)]
        JY = JR.get('youden') or {}
        # kesim noktasi SPSS ile ayni tanimla (komsu iki gozlemin ortasi) Python'dan; jamovi (ROCR) ayni Youden noktasini
        # gozlenen degerle verir: duyarlilik, ozgulluk ve dortlu tablo sayilari karsilastirilir (asagida)
        R['kesim'] = Ypy['kesim']
        R['duyarlilik'] = kontrol(v + '.duyarlilik', Ypy['duyarlilik'], jsay(JY.get('duyarlilik')), 1e-9)
        R['ozgulluk'] = kontrol(v + '.ozgulluk', Ypy['ozgulluk'], jsay(JY.get('ozgulluk')), 1e-9)
    else:
        # ROC ANALYSIS tek degiskende (PAIR=FALSE) DeLong disi bir standart hata verir; belirtec kendi kopyasiyla
        # eslestirilmis tasarimda calistirilinca her degiskenin AUC standart hatasi DeLong olur (kopya ayni hastalar).
        H = calistir('r_' + v, ['COMPUTE KOPYA_%d = %s.' % (j, v), 'EXECUTE.', roc_komut([v, 'KOPYA_%d' % j], kucuk, cift=True)])
        kontrol(v + '.n_pozitif', float(len(pos)), bul(H, 'Case Processing Summary', DV, 'Positive', 'Valid N (listwise)'), 0)
        kontrol(v + '.n_negatif', float(len(neg)), bul(H, 'Case Processing Summary', DV, 'Negative', 'Valid N (listwise)'), 0)
        D = auc_delong(pos, neg, kucuk)
        AUC = '~Area Under the ROC Curve'
        R['auc'] = kontrol(v + '.auc', D['auc'], bul(H, None, v, 'Area'), 1e-6)
        R['se'] = kontrol(v + '.se', D['se'], bul(H, None, v, 'Std. Error'), 1e-6)
        R['ga_alt'] = kontrol(v + '.ga_alt', D['ga_alt'], bul(H, None, v, '~Asymptotic 95%', 'Lower Bound'), 1e-6)
        R['ga_ust'] = kontrol(v + '.ga_ust', D['ga_ust'], bul(H, None, v, '~Asymptotic 95%', 'Upper Bound'), 1e-6)
        R['p'] = kontrol(v + '.p', D['p'], bul(H, None, v, 'Asymptotic Sig.'), 1e-6)
        Ypy = youden(pos, neg, kucuk)
        nok = koordinatlar(H, v)
        if nok:
            Ysp = youden_sec(nok)
        else:
            Ysp = {'kesim': None, 'duyarlilik': None, 'ozgulluk': None, 'J': None}
        # Egri koordinatlari (sekil icin): SPSS'in Coordinates tablosu; --dogrula ile Python'daki aday kesim
        # noktalariyla nokta nokta karsilastirilir (sayi ve en buyuk fark).
        egri_py = egri(pos, neg, kucuk)
        if nok:
            sp_s = sorted(nok); py_s = sorted(egri_py)
            kontrol(v + '.egri_nokta_sayisi', float(len(py_s)), float(len(sp_s)), 0)
            if len(sp_s) == len(py_s):
                fark = max(max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2])) for a, b in zip(sp_s, py_s))
                kontrol(v + '.egri_en_buyuk_fark', 0.0, fark, 1e-6)
            R['egri'] = [list(x) for x in sp_s]
        else:
            R['egri'] = [list(x) for x in sorted(egri_py)]
        R['kesim'] = kontrol(v + '.kesim', Ypy['kesim'], Ysp['kesim'], 1e-6)
        R['duyarlilik'] = kontrol(v + '.duyarlilik', Ypy['duyarlilik'], Ysp['duyarlilik'], 1e-9)
        R['ozgulluk'] = kontrol(v + '.ozgulluk', Ypy['ozgulluk'], Ysp['ozgulluk'], 1e-9)
    R['J'] = R['duyarlilik'] + R['ozgulluk'] - 1
    tp = int(round(R['duyarlilik'] * len(pos))); tn = int(round(R['ozgulluk'] * len(neg)))
    R['tp'], R['fn'], R['fp'], R['tn'] = tp, len(pos) - tp, len(neg) - tn, tn
    if DOGRULA:  # dortlu tablo veriden de sayilir
        for k_, a_, b_ in zip(('tp', 'fn', 'fp', 'tn'), dortlu(pos, neg, R['kesim'], kucuk), (R['tp'], R['fn'], R['fp'], R['tn'])):
            kontrol('%s.%s' % (v, k_), float(a_), float(b_), 0)
    if JAMOVI:  # jamovi'nin Youden noktasindaki dortlu tablo, Python kesim noktasindakiyle ayni olmali (ayni siniflama)
        for k_ in ('tp', 'fn', 'fp', 'tn'):
            kontrol('%s.%s_jamovi' % (v, k_), float(R[k_]), jsay(JY.get(k_)), 0)
    R['ppv'], R['npv'] = kestirim(R['tp'], R['fn'], R['fp'], R['tn'])
    R['V'] = (D['V10'], D['V01'])
    if eksik:
        NOT.append('%s: belirteç değeri eksik olan %d hasta bu belirtecin analizine alınmamıştır (analiz n=%d).' % (BASLIK[v], eksik, len(pos) + len(neg)))
    if R['auc'] < 0.5:
        NOT.append('%s: AUC 0.5\'in altında (%.3f). Belirtilen yönde (%s değer pozitif) belirteç durumu ters yönde ayırıyor; '
                   'yön kendiliğinden çevrilmedi. Yönün doğru belirtildiğini araştırmacıyla kontrol edin.' % (BASLIK[v], R['auc'], 'küçük' if kucuk else 'büyük'))
    if len(pos) < ESIK_GRUP or len(neg) < ESIK_GRUP:
        NOT.append('%s: pozitif (%d) ya da negatif (%d) grupta %d\'dan az hasta var; AUC güven aralığı güvenilir olmayabilir.' % (BASLIK[v], len(pos), len(neg), ESIK_GRUP))
    sonuc['belirtecler'].append(R)

if not sonuc['belirtecler']:
    for x in NOT: print('NOT: ' + x)
    dur('analiz edilebilecek belirtec kalmadi')

# ---------------- ikili karsilastirma (ortak hastalar, DeLong) ----------------
BL = sonuc['belirtecler']
idx = {b[0]: k + 1 for k, b in enumerate(BEL)}
ortak = [r for r in rows if r[0] is not None and all(r[idx[R['ad']]] is not None for R in BL)]
if len(BL) >= 2 and (sum(1 for r in ortak if r[0] == POZ) < 2 or sum(1 for r in ortak if r[0] == NEG) < 2):
    NOT.append('AUC karşılaştırması yapılmadı: tüm belirteçleri olan hasta sayısı pozitif (%d) ya da negatif (%d) grupta 2\'den az '
               '(belirteçler farklı hastalarda ölçülmüş).' % (sum(1 for r in ortak if r[0] == POZ), sum(1 for r in ortak if r[0] == NEG)))
elif len(BL) >= 2:
    kom = []
    for k, R in enumerate(BL, 1):
        kom.append('COMPUTE K%d = %s%s.' % (k, '-' if R['kucuk'] else '', R['ad']))
    kom.append('EXECUTE.')
    if JAMOVI:  # ortak hastalar yalniz analiz edilebilen belirteclerle (BL) belirlenir: ikinci R cagrisi
        try:
            J['ortak'], J['ortak_n'] = (lambda J2: (J2.get('ortak'), J2.get('ortak_n')))(motor.r_calistir(
                'roc', {'veri': sav, 'meta': os.path.join(os.path.dirname(sav), motor.META), 'durum': DV, 'poz': POZ, 'neg': NEG,
                        'belirtecler': [{'ad': R['ad'], 'kucuk': R['kucuk']} for R in BL], 'ortak': True, 'yalniz_ortak': True},
                os.path.join(out, '_motor'), 'roc_ortak')[0])
        except motor.MotorHatasi as e:
            dur(str(e))
    else:
        spss.Submit(kom)
        H = calistir('r_karsilastirma', [roc_komut(['K%d' % k for k in range(1, len(BL) + 1)], False, cift=True)])
    DO = {}
    for k, R in enumerate(BL, 1):
        c = idx[R['ad']]
        DO[k] = auc_delong([r[c] for r in ortak if r[0] == POZ], [r[c] for r in ortak if r[0] == NEG], R['kucuk'])
        DO[k]['ortak_auc'] = kontrol('ortak.K%d.auc' % k, DO[k]['auc'],
                                     jsay((J.get('ortak') or {}).get(R['ad'])) if JAMOVI else bul(H, None, 'K%d' % k, 'Area'), 1e-6)
    no = DO[1]['m']; nn = DO[1]['n']
    kontrol('ortak.n_pozitif', float(no), jsay((J.get('ortak_n') or {}).get('pozitif')) if JAMOVI else bul(H, 'Case Processing Summary', DV, 'Positive', 'Valid N (listwise)'), 0)
    kontrol('ortak.n_negatif', float(nn), jsay((J.get('ortak_n') or {}).get('negatif')) if JAMOVI else bul(H, 'Case Processing Summary', DV, 'Negative', 'Valid N (listwise)'), 0)
    for a, b in itertools.combinations(range(1, len(BL) + 1), 2):
        F = delong_fark(DO[a], DO[b])
        cift = ['K%d - K%d' % (a, b), 'K%d-K%d' % (a, b)]
        S = {'a': BL[a - 1]['ad'], 'b': BL[b - 1]['ad'], 'n_pozitif': no, 'n_negatif': nn,
             'auc_a': DO[a]['ortak_auc'], 'auc_b': DO[b]['ortak_auc']}
        if JAMOVI:  # DeLong farki jamovi'de yok: yalniz Python (notta yazilir)
            for k_ in ('fark', 'ga_alt', 'ga_ust', 'z', 'p'): S[k_] = F[k_]
        else:
            S['fark'] = kontrol('fark.%d_%d' % (a, b), F['fark'], bul(H, 'Paired-Sample Area Difference', cift, 'AUC Difference'), 1e-6)
            S['ga_alt'] = kontrol('fark.%d_%d.ga_alt' % (a, b), F['ga_alt'], bul(H, 'Paired-Sample Area Difference', cift, '~Asymptotic 95%', 'Lower Bound'), 1e-6)
            S['ga_ust'] = kontrol('fark.%d_%d.ga_ust' % (a, b), F['ga_ust'], bul(H, 'Paired-Sample Area Difference', cift, '~Asymptotic 95%', 'Upper Bound'), 1e-6)
            S['z'] = kontrol('fark.%d_%d.z' % (a, b), F['z'], bul(H, 'Paired-Sample Area Difference', cift, 'Asymptotic', 'z'), 1e-5)
            S['p'] = kontrol('fark.%d_%d.p' % (a, b), F['p'], bul(H, 'Paired-Sample Area Difference', cift, 'Asymptotic', '~Sig.'), 1e-6)
        sonuc['karsilastirmalar'].append(S)
    farkli_n = [R['baslik'] for R in BL if (R['n_pozitif'], R['n_negatif']) != (no, nn)]
    NOT.append('AUC karşılaştırması: tüm belirteçleri olan %d hasta (pozitif %d, negatif %d) üzerinde yapılmıştır%s.'
               % (no + nn, no, nn, ('; ' + ', '.join(farkli_n) + ' için bu hastalardaki AUC birinci tablodakinden farklı olabilir ('
                                    + ', '.join('%s %.3f' % (BL[k - 1]['baslik'], DO[k]['ortak_auc']) for k in DO) + ')') if farkli_n else ''))

# ---------------- cikti ----------------
def fp(p): return '–' if p is None or p != p else ('<0.001' if p < 0.001 else '%.3f' % p)
def fkes(c):
    s = ('%.4f' % c).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s
def yuzde(x): return '–' if x is None or x != x else '%.1f' % (100 * x)
def f3(x):
    s = '%.3f' % x
    return '0.000' if s == '-0.000' else s
KESILEN = []
TAM = []
def auc_ga(R):
    if R['se'] == 0:
        TAM.append(R['baslik']); return '%s (–)' % f3(R['auc'])
    a, u = max(0.0, R['ga_alt']), min(1.0, R['ga_ust'])
    if (a, u) != (R['ga_alt'], R['ga_ust']): KESILEN.append(R['baslik'])
    return '%s (%s–%s)' % (f3(R['auc']), f3(a), f3(u))
if JAMOVI and not ISTENDI: UYUM[:] = [u for u in UYUM if u[3] == 'JAMOVI_YOK']
kotu = sum(1 for u in UYUM if u[3] != 'OK')
for R, ph in zip(BL, holm([R['p'] for R in BL])): R['p_holm'] = ph
KS = sonuc['karsilastirmalar']
for S, ph in zip(KS, holm([S['p'] for S in KS])): S['p_holm'] = ph

bas = ['Belirteç', 'n (pozitif/negatif)', 'AUC (%95 GA)', 'p', 'Kesim noktası', 'Duyarlılık (%)', 'Özgüllük (%)', 'PPV (%)', 'NPV (%)']
L = ['| ' + ' | '.join(bas) + ' |', '|' + '---|' * len(bas)]
for R in BL:
    L.append('| ' + ' | '.join([R['baslik'], '%d/%d' % (R['n_pozitif'], R['n_negatif']),
                                auc_ga(R), fp(R['p']) + 'ᵃ',
                                ('≤' if R['kucuk'] else '≥') + fkes(R['kesim']), yuzde(R['duyarlilik']), yuzde(R['ozgulluk']),
                                yuzde(R['ppv']), yuzde(R['npv'])]) + ' |')
ALT = ['ᵃ ROC analizi; AUC için %95 GA DeLong yöntemiyle hesaplanmıştır, p değeri AUC=0.5 sınamasıdır.',
       'Pozitif durum: %s = %s. Kesim noktası Youden indeksinin (duyarlılık + özgüllük − 1) en büyük olduğu değerdir; '
       '≥: bu değer ve üstü pozitif, ≤: bu değer ve altı pozitif kabul edilmiştir.' % (DBAS, dad(POZ)),
       'Kısaltmalar: AUC: ROC eğrisi altında kalan alan; GA: güven aralığı; PPV: pozitif kestirim değeri; NPV: negatif kestirim değeri.']
L2 = []
if KS:
    bas2 = ['Karşılaştırma', 'n (pozitif/negatif)', 'AUC farkı (%95 GA)', 'p']
    L2 = ['| ' + ' | '.join(bas2) + ' |', '|' + '---|' * len(bas2)]
    for S in KS:
        L2.append('| ' + ' | '.join(['%s – %s' % (BASLIK[S['a']], BASLIK[S['b']]), '%d/%d' % (S['n_pozitif'], S['n_negatif']),
                                     '%s (%s–%s)' % (f3(S['fark']), f3(S['ga_alt']), f3(S['ga_ust'])), fp(S['p']) + 'ᵇ']) + ' |')
    ALT2 = ['ᵇ DeLong testi; aynı hastalarda iki AUC arasındaki fark (ilk belirteç − ikinci belirteç).']

GN = ['Yön: ' + '; '.join('%s için %s değer pozitif (%s)' % (BASLIK[R['ad']], 'küçük' if R['kucuk'] else 'büyük',
                                                              'araştırmacı belirtti' if R['yon_belirtildi'] else 'varsayılan')
                          for R in BL) + '.',
      'Pozitif durum: %s = %s (kod %g; %s), negatif: %s (kod %g).' % (DBAS, dad(POZ), POZ, 'araştırmacı belirtti' if POZ_BELIRTILDI else 'varsayılan: büyük kodlu düzey',
                                                                       dad(NEG), NEG),
      'Youden indeksi (J): ' + '; '.join('%s %.3f' % (R['baslik'], R['J']) for R in BL) + '. Eşit J veren kesim noktalarından duyarlılığı yüksek olan seçilir.',
      'PPV ve NPV bu örneklemdeki pozitif oranına (prevalans) bağlıdır; farklı prevalanslı topluma doğrudan aktarılamaz.',
      ('Analizler jamovi %s ile yapılmıştır (R %s, ROCR %s).' % (motor.surum().get('jamovi'), J['motor']['R'], J['motor']['ROCR']) if JAMOVI else
       'Teknik not: SPSS ROC ANALYSIS tek değişkende DeLong standart hatası vermediği için her belirteç kendi kopyasıyla (KOPYA_n) eşleştirilmiş tasarımda çalıştırılmıştır; SPSS çıktısındaki "belirteç – KOPYA_n" farkı (0) bu teknik adımdır ve yorumlanmaz.')]
if JAMOVI:
    GN.append('Yalnız Python ile hesaplanan değerler: AUC standart hatası, %95 GA ve p değeri' + (', AUC karşılaştırmaları (fark, GA, p)' if KS else '')
              + ' (DeLong yöntemi). jamovi\'de DeLong yöntemi bulunmadığı için bu değerler ikinci bir hesapla doğrulanamamıştır; '
              'aynı Python hesabı eklentinin testlerinde SPSS 27 çıktısıyla birebir aynı bulunmuştur. Kesim noktası SPSS ile aynı tanımla '
              '(komşu iki gözlemin ortası) verilmiştir.')
if TAM:
    GN.append('Tam ayırma (standart hata 0): ' + ', '.join(TAM) + '. Güven aralığı normal yaklaşımla hesaplanamaz, tabloda "–" gösterildi; p değeri yorumlanırken örneklemin bu belirteçte grupları tamamen ayırdığı belirtilmelidir.')
if KESILEN:
    GN.append('AUC güven aralığı 0–1 dışına taştığı için sınırda gösterildi (normal yaklaşım): ' + ', '.join(KESILEN) + '; ham değerler roc.json dosyasındadır.')
for nm, lst, ad_ in (('belirteç', BL, 'baslik'), ('karşılaştırma', KS, None)):
    mh = sum(1 for x in lst if x['p'] is not None and x['p'] == x['p'])
    if mh > 1:
        isim = (lambda x: x['baslik']) if ad_ else (lambda x: '%s – %s' % (BASLIK[x['a']], BASLIK[x['b']]))
        kayip = [isim(x) for x in lst if x['p'] < 0.05 and x['p_holm'] >= 0.05]
        s_ = ("Çoklu karşılaştırma (%s): tablodaki p değerleri düzeltilmemiştir; Holm (1979) yöntemiyle düzeltilmiş p değerleri roc.json dosyasında (p_holm) yer alır. " % nm)
        s_ += ('Holm düzeltmesinden sonra anlamlılığını yitiren: ' + ', '.join(kayip) + '.') if kayip else 'Holm düzeltmesinden sonra anlamlılık kararı değişen %s yoktur.' % nm
        GN.append(s_)
if JAMOVI and ISTENDI:
    GN.append("Doğrulama: AUC, ROC eğrisi noktaları, Youden noktası, duyarlılık, özgüllük ve dörtlü tablo sayıları Python'da ve jamovi'de (R, ROCR) birbirinden bağımsız hesaplanmış, %d/%d değer uyumlu bulunmuştur." % (len(UYUM) - kotu, len(UYUM)))
elif ISTENDI:
    GN.append("Doğrulama: tablodaki tüm istatistikler Python'da ve SPSS'te birbirinden bağımsız hesaplanmış, %d/%d değer uyumlu bulunmuştur." % (len(UYUM) - kotu, len(UYUM)))
else:
    s_ = "Kaynak: AUC, GA, p, kesim noktası, duyarlılık ve özgüllük SPSS ROC ANALYSIS çıktısından alınmıştır; PPV ve NPV bu değerlerden ve grup sayılarından hesaplanmıştır."
    if JAMOVI: s_ = "Kaynak: AUC, kesim noktası, duyarlılık ve özgüllük jamovi (R, ROCR) çıktısından alınmıştır; AUC'nin GA'sı ve p değeri (DeLong) Python ile hesaplanmıştır; PPV ve NPV bu değerlerden ve grup sayılarından hesaplanmıştır."
    if YEDEK: s_ += ' SPSS çıktısında bulunamayan %d değer Python ile hesaplanmıştır: %s.' % (len(YEDEK), ', '.join(YEDEK))
    GN.append(s_)
NOTLAR = ['> **Araştırmacıya not** (yalnızca yorum içindir; son tabloya geçerken bu bölümü silin)', '>'] + ['> - ' + x_ for x_ in NOT + GN]
metin = '\n'.join(NOTLAR) + '\n\n' + '\n'.join(L) + '\n\n' + '\n\n'.join(ALT) + '\n'
if L2:
    metin += '\n' + '\n'.join(L2) + '\n\n' + '\n\n'.join(ALT2) + '\n'
for R in BL: R.pop('V', None)
sonuc['arastirmaci_notu'] = NOT + GN
tf = os.path.join(out, 'tablo.md')
if kotu == 0:
    io.open(tf, 'w', encoding='utf-8').write(metin)
elif os.path.exists(tf):
    os.remove(tf)
sonuc['kip'] = 'jamovi' if JAMOVI else ('dogrula' if DOGRULA else 'spss')
if JAMOVI: sonuc['motor'] = dict(J['motor'], jamovi=motor.surum().get('jamovi'))
sonuc['python_yedek'] = YEDEK
sonuc['dogrulama'] = [{'ne': n_, 'python': p_, ('jamovi' if JAMOVI else 'spss'): s_, 'durum': d_} for n_, p_, s_, d_ in UYUM]
json.dump(sonuc, io.open(os.path.join(out, 'roc.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(metin)
if ISTENDI:
    for n_, p_, s_, d_ in UYUM:
        if d_ != 'OK': print('%-10s %-28s py=%s ' % (d_, n_, p_) + ('jamovi' if JAMOVI else 'spss') + '=%s' % (s_,))
    print('dogrulama: %d/%d OK' % (len(UYUM) - kotu, len(UYUM)))
else:
    print('dogrulama: kapali (%s degerleri kullanildi; bagimsiz Python kontrolu icin --dogrula)' % ('jamovi' if JAMOVI else 'SPSS'))
    if YEDEK: print('SPSS ciktisinda bulunamayip Python ile doldurulan: ' + ', '.join(YEDEK))
if JAMOVI and any(u[3] == 'JAMOVI_YOK' for u in UYUM):
    print('DURDURULDU: jamovi ciktisinda beklenen deger(ler) yok (dogrulama uyumsuzlugu degil, motor sorunu): '
          + ', '.join(u[0] for u in UYUM if u[3] == 'JAMOVI_YOK')); sys.exit(2)
if kotu: print('DURDURULDU: uyumsuzluk var, tablo.md yazilmadi')
sys.exit(1 if kotu else 0)

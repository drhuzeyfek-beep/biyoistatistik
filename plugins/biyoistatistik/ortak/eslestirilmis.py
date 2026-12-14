# -*- coding: utf-8 -*-
# Eslestirilmis (tekrarli olcum) karsilastirma: ayni hastalarda iki ya da daha fazla zaman noktasi.
#   Iki zaman  : sayisal -> eslestirilmis t ya da Wilcoxon isaretli sira; kategorik -> McNemar (2x2, kesin binom)
#                ya da McNemar-Bowker (kxk).
#   Uc+ zaman  : sayisal -> tekrarli olcumler ANOVA (Mauchly; ihlalde Greenhouse-Geisser) ya da Friedman;
#                ikili kategorik -> Cochran Q. Ikili karsilastirmalar Bonferroni duzeltmeli.
# Varsayilan: tablodaki degerler SPSS ciktisindan (OXML) alinir. --dogrula: her sayi Python'da bagimsiz hesaplanir
# ve SPSS ile karsilastirilir; tek uyumsuzlukta tablo.md yazilmaz.
# Kullanim:
#   genis: spss_py.sh eslestirilmis.py temiz.sav plan.json cikti --olcumler "a_0:a_6,b_0:b_6" [--zamanlar "Başlangıç,6. ay"] [--dogrula]
#   uzun : spss_py.sh eslestirilmis.py temiz.sav plan.json cikti --uzun <zaman_degiskeni> --degiskenler a,b --zamanlar "<etiket1,etiket2,...>" [--dogrula]
#          (uzun bicimde her hasta-zaman bir satirdir; hasta plan.json'daki kimlik degiskeniyle tanimlanir.
#           --zamanlar zorunludur: zaman degiskeninin etiketleri KRONOLOJIK sirayla. Metin zaman sutunu temizlikte
#           ilk gorulme sirasiyla kodlanir; kod sirasi zaman sirasi sayilmaz.)
# Cikis kodlari: 0 basarili, 1 dogrulama basarisiz, 2 kullanim/veri hatasi, 3 SPSS Python yok (spss_py.sh).
import sys, os, io, json, math, locale, argparse, itertools
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor
from istat import ort, holm
from eslesik_istat import ss, eslestirilmis_t, wilcoxon, mcnemar_kesin, bowker, tekrarli_anova, friedman, cochran, wilcoxon_r, durbin_conover
from normallik import shapiro, pct, pct7
ESIK_N = 10  # tam veri cifti/hasta sayisi bunun altindaysa normallige bakilmadan nonparametrik test

ap = argparse.ArgumentParser()
ap.add_argument('sav'); ap.add_argument('plan'); ap.add_argument('cikti')
ap.add_argument('--olcumler'); ap.add_argument('--zamanlar')
ap.add_argument('--uzun'); ap.add_argument('--degiskenler')
ap.add_argument('--dogrula', action='store_true')
A = ap.parse_args()
DOGRULA = A.dogrula
ISTENDI = DOGRULA  # --dogrula verildi mi
sav, out = os.path.abspath(A.sav), os.path.abspath(A.cikti)
JAMOVI = motor.jamovi_mi(sav)
if JAMOVI: DOGRULA = True  # jamovi: degerler hep karsilastirma yolundan gecer (eksik deger denetimi); uyum yalniz --dogrula ile degerlendirilir
plan = json.load(io.open(A.plan, encoding='utf-8'))
PD = {d['spss_ad']: d for d in plan['degiskenler']}


def dur(msj):
    print('DURDURULDU: ' + msj); sys.exit(2)


if bool(A.olcumler) == bool(A.uzun):
    dur('genis bicim icin --olcumler, uzun bicim icin --uzun <zaman> --degiskenler verilmeli (ikisi birden degil)')
if A.uzun and not A.degiskenler:
    dur('uzun bicimde --degiskenler verilmeli')

if not JAMOVI:
    locale.setlocale(locale.LC_ALL, 'English_United States.1252')
    import spss
    try:
        spss.Submit("SET LOCALE='English_United States.1252'.")
    except Exception as e:
        print('locale bootstrap:', e)


def q(s):
    return "'" + str(s).replace("'", "''") + "'"


# ---------------- veri ----------------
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


def ortak_ad(basliklar, yedek):
    p = os.path.commonprefix(basliklar).rstrip(' (_-–')
    return p if len(p) >= 2 else yedek


OLC = []  # her olcum: ad, tip, kaynak (zaman basina SPSS degiskeni), veri (hasta basina k deger)
if A.olcumler:
    for parca in [x for x in A.olcumler.split(',') if x.strip()]:
        vs = [x.strip() for x in parca.split(':')]
        if len(vs) < 2: dur("olcum '%s' en az iki degisken icermeli (once:sonra)" % parca)
        tipler = set(plan_tip(v) for v in vs)
        if len(tipler) != 1 or list(tipler)[0] not in ('sayisal', 'kategorik'):
            dur("olcum '%s': degiskenler ayni tipte (hepsi sayisal ya da hepsi kategorik) olmali; plan.json: %s"
                % (parca, ', '.join('%s=%s' % (v, PD[v]['tip']) for v in vs)))
        OLC.append({'ad': ortak_ad([PD[v]['baslik'] for v in vs], vs[0]), 'tip': list(tipler)[0], 'kaynak': vs})
    K = len(OLC[0]['kaynak'])
    if any(len(o['kaynak']) != K for o in OLC):
        dur('tum olcumlerde zaman sayisi ayni olmali (%s). Farkli zaman sayilarini ayri calistirin.'
            % ', '.join('%s=%d' % (o['ad'], len(o['kaynak'])) for o in OLC))
    tum = sorted(set(v for o in OLC for v in o['kaynak']), key=ADLAR.index)
    if JAMOVI:
        kol = {v: list(KOLV[v]) for v in tum}; rows = list(range(len(KOLV[tum[0]])))
    else:
        cur = spss.Cursor([ADLAR.index(v) for v in tum], accessType='r'); rows = cur.fetchall(); cur.close()
        kol = {v: [r[i] for r in rows] for i, v in enumerate(tum)}
    for o in OLC:
        o['veri'] = [tuple(kol[v][i] for v in o['kaynak']) for i in range(len(rows))]
        o['etiket'] = [etiket.get(v, {}) for v in o['kaynak']]
    if A.zamanlar:
        ZAMAN = [x.strip() for x in A.zamanlar.split(',')]
    else:
        b = [PD[v]['baslik'] for v in OLC[0]['kaynak']]; pre = len(os.path.commonprefix(b))
        ZAMAN = [x[pre:].strip(' ()_-') for x in b]
        if any(not z for z in ZAMAN) or len(set(ZAMAN)) != K: ZAMAN = ['Zaman %d' % (j + 1) for j in range(K)]
    if len(ZAMAN) != K: dur('--zamanlar %d ad icermeli, %d verildi' % (K, len(ZAMAN)))
    BICIM = 'genis'
    N_SATIR = len(rows)
else:
    ZV = A.uzun
    if plan_tip(ZV) != 'kategorik': dur('zaman degiskeni %s plan.json icinde kategorik olmali' % ZV)
    KIM = [d['spss_ad'] for d in plan['degiskenler'] if d['tip'] == 'kimlik' and d['spss_ad'] in ADLAR]
    if not KIM: dur('uzun bicim icin plan.json icinde veride bulunan bir kimlik degiskeni gerekli')
    KIM = KIM[0]
    DV = [x.strip() for x in A.degiskenler.split(',') if x.strip()]
    for v in DV:
        if plan_tip(v) not in ('sayisal', 'kategorik'): dur('%s sayisal ya da kategorik olmali' % v)
    if JAMOVI:
        rows = list(zip(*[KOLV[v] for v in [KIM, ZV] + DV]))
    else:
        cur = spss.Cursor([ADLAR.index(v) for v in [KIM, ZV] + DV], accessType='r'); rows = cur.fetchall(); cur.close()
    kodlar = sorted(set(r[1] for r in rows if r[1] is not None))
    if len(kodlar) < 2: dur('zaman degiskeni %s en az iki duzeyli olmali' % ZV)
    if any(c != int(c) for c in kodlar): dur('zaman degiskeni kodlari tamsayi olmali')
    K = len(kodlar)
    zlab = etiket.get(ZV, {})
    zad = lambda c: str(zlab.get(float(c), '%g' % c)).strip()
    duzey = ', '.join('%g=%s' % (c, zad(c)) for c in kodlar)
    if not A.zamanlar:
        dur('uzun bicimde --zamanlar zorunlu: zaman degiskeni %s duzeylerini kronolojik sirayla yazin (kod sirasi zaman sirasi '
            'degildir). Duzeyler (kod=etiket): %s' % (ZV, duzey))
    istenen = [x.strip() for x in A.zamanlar.split(',') if x.strip()]
    kod_of = {zad(c).casefold(): c for c in kodlar}
    if len(istenen) != K or len(set(z.casefold() for z in istenen)) != K or any(z.casefold() not in kod_of for z in istenen):
        dur('--zamanlar, zaman degiskeni %s etiketlerinin her birini bir kez ve kronolojik sirayla icermeli. Duzeyler (kod=etiket): %s'
            % (ZV, duzey))
    kodlar = [kod_of[z.casefold()] for z in istenen]  # bundan sonra her yerde kronolojik sira
    ZAMAN = [zad(c) for c in kodlar]
    print('zaman sirasi (arastirmaci): ' + ' -> '.join('%s (kod %g)' % (zad(c), c) for c in kodlar))
    hasta = {}; tekrar = []; kimliksiz = 0; zamansiz = 0
    for r in rows:
        if r[0] is None or r[0] == '': kimliksiz += 1; continue
        if r[1] is None: zamansiz += 1; continue
        h = hasta.setdefault(r[0], {})
        if r[1] in h: tekrar.append(r[0])
        h[r[1]] = r[2:]
    if tekrar:
        dur('ayni hasta-zaman icin birden fazla satir var (%d tekrar; hasta: %s). Uzun bicimde her hasta her zamanda '
            'tek satir olmali; veri-kontrol ile duzeltilmeli.' % (len(tekrar), ', '.join('%g' % t if isinstance(t, float) else str(t) for t in sorted(set(tekrar))[:10])))
    ids = sorted(hasta)
    OLC = []
    for i_, v in enumerate(DV):
        OLC.append({'ad': v, 'tip': PD[v]['tip'], 'kaynak': ['%s__%d' % (v, int(c)) for c in kodlar], 'uzun_ad': v,
                    'veri': [tuple(hasta[h][c][i_] if c in hasta[h] else None for c in kodlar) for h in ids],
                    'etiket': [etiket.get(v, {})] * K})
    BICIM = 'uzun'
    N_SATIR = len(ids)
    if kimliksiz or zamansiz:
        print('Not: kimligi bos %d, zamani bos %d satir analize alinmadi.' % (kimliksiz, zamansiz))

# kategorik duzeylerin etiketle eslestirilmesi (zaman basina ayri kodlanmis olabilir)
def katla(s): return str(s).strip().casefold()


for o in OLC:
    if o['tip'] != 'kategorik': continue
    kumeler = []; birlesik = []; goster = {}
    for j in range(K):
        kod = set(x[j] for x in o['veri'] if x[j] is not None) | set(o['etiket'][j])
        km = {}
        for c in sorted(kod):
            e = o['etiket'][j].get(float(c), '%g' % c); km[c] = katla(e); goster.setdefault(katla(e), e)
            if katla(e) not in birlesik: birlesik.append(katla(e))
        kumeler.append(km)
    if len(birlesik) > max(len(set(km.values())) for km in kumeler):
        dur("olcum '%s': zamanlardaki kategori etiketleri uyusmuyor (%s). Kodlama veri-temizle ile duzeltilmeli."
            % (o['ad'], ' | '.join('/'.join(goster[x] for x in sorted(set(km.values()), key=birlesik.index)) for km in kumeler)))
    # hic gozlenmeyen duzeyler atilir; kalanlara 1..m ortak kod verilir
    gozlenen = [e for e in birlesik if any(kumeler[j].get(x[j]) == e for x in o['veri'] for j in range(K) if x[j] is not None)]
    yeni = {e: i + 1 for i, e in enumerate(gozlenen)}
    o['duzeyler'] = [goster[e] for e in gozlenen]
    o['esle'] = [{c: yeni[e] for c, e in km.items() if e in yeni} for km in kumeler]
    o['veri'] = [tuple(o['esle'][j].get(x[j]) if x[j] is not None else None for j in range(K)) for x in o['veri']]

# ---------------- SPSS calistirma ve OXML okuma ----------------
os.makedirs(out, exist_ok=True)
if not JAMOVI:
    import spv
    SPV = spv.baslat(out)
    NS = '{http://www.ibm.com/software/analytics/spss/xml/oms}'
    if BICIM == 'uzun':
        # zaman bicimi tamsayi yapilir: CASESTOVARS yeni adlara bicimdeki ondaliklari da ekler (agri__1.00)
        spss.Submit(['FORMATS %s (F8.0).' % ZV, 'SORT CASES BY %s %s.' % (KIM, ZV),
                     'CASESTOVARS /ID=%s /INDEX=%s /SEPARATOR="__" /GROUPBY=VARIABLE.' % (KIM, ZV)])
        YENI = [spss.GetVariableName(i) for i in range(spss.GetVariableCount())]
        eks = [v for o in OLC for v in o['kaynak'] if v not in YENI]
        if eks: dur('SPSS CASESTOVARS beklenen degiskenleri uretmedi: %s' % ', '.join(eks))
        if spss.GetCaseCount() != N_SATIR:
            dur('SPSS CASESTOVARS %d hasta uretti, Python %d hasta saydi' % (spss.GetCaseCount(), N_SATIR))
    # calisma degiskenleri: E<i>_<j> (kategorikte ortak kodlu), D<i> (iki zamanda sonraki - onceki)
    _calisma = set(['E%d_%d' % (i, j + 1) for i in range(1, len(OLC) + 1) for j in range(K)] + ['D%d' % i for i in range(1, len(OLC) + 1)])
    _cak = [spss.GetVariableName(i) for i in range(spss.GetVariableCount()) if spss.GetVariableName(i).upper() in _calisma]
    if _cak: dur('veride betigin calisma degiskenleriyle ayni adli degisken var (%s); bu degiskenin adi veri-temizle oncesinde degistirilmeli.' % ', '.join(_cak))
    kom = []
    for i, o in enumerate(OLC, 1):
        o['E'] = ['E%d_%d' % (i, j + 1) for j in range(K)]
        if o['tip'] == 'sayisal' and K == 2: o['D'] = 'D%d' % i
        for j, (s, e) in enumerate(zip(o['kaynak'], o['E'])):
            if o['tip'] == 'kategorik':
                kom.append('RECODE %s %s (ELSE=SYSMIS) INTO %s.' % (s, ' '.join('(%g=%d)' % (c, n) for c, n in sorted(o['esle'][j].items())), e))
                kom.append('FORMATS %s (F4.0).' % e); kom.append('VARIABLE LEVEL %s (NOMINAL).' % e)  # NPTESTS COCHRAN kategorik ister
            else:
                kom.append('COMPUTE %s = %s.' % (e, s)); kom.append('VARIABLE LEVEL %s (SCALE).' % e)  # NPTESTS FRIEDMAN surekli ister
        if o['tip'] == 'sayisal' and K == 2:
            o['D'] = 'D%d' % i; kom.append('COMPUTE %s = %s - %s.' % (o['D'], o['E'][1], o['E'][0]))
    kom.append('EXECUTE.')
    spss.Submit(kom)
else:
    # jamovi: veri R'da ayrica okunur (uzun bicimde hasta x zaman ayrica kurulur); kategorik kodlar ayni etiket eslemesiyle
    for i, o in enumerate(OLC, 1):
        o['E'] = ['e%d' % (j + 1) for j in range(K)]  # jamovi tablolarindaki sutun adlari
        if o['tip'] == 'sayisal' and K == 2: o['D'] = 'fark'
    _is = {'veri': sav, 'meta': os.path.join(os.path.dirname(sav), motor.META), 'bicim': BICIM, 'K': K,
           'olcumler': [{'ad': o['ad'], 'tip': o['tip'], 'kaynak': [o['uzun_ad']] if BICIM == 'uzun' else o['kaynak'],
                         'esle': [{'%g' % c: n for c, n in es.items()} for es in o['esle']] if o['tip'] == 'kategorik' else None,
                         'm': len(o.get('duzeyler', []))} for o in OLC]}
    if BICIM == 'uzun': _is.update(kim=KIM, zv=ZV, kodlar=kodlar)
    try:
        J, _ = motor.r_calistir('esl', _is, os.path.join(out, '_motor'), 'esl')
    except motor.MotorHatasi as e:
        dur(str(e))
    print('motor: jamovi %s (jmv %s, R %s)' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R']))
    if J.get('n_hasta') != N_SATIR:
        dur('jamovi %s hasta okudu, Python %d hasta saydi' % (J.get('n_hasta'), N_SATIR))
    for o, jo in zip(OLC, J['olcumler']):
        o['J'] = jo


def jsay(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)): return None
    return None if math.isnan(x) or math.isinf(x) else float(x)


def jhata(o):
    h = o['J'].get('hatalar') or {}
    if h: NOT.append('%s: jamovi uyarısı: %s.' % (o['ad'], '; '.join('%s: %s' % kv for kv in h.items())))


def calistir(ad, komutlar):
    f = os.path.join(out, ad + '.xml').replace(os.sep, '/')
    spss.Submit('\n'.join(["OMS /SELECT TABLES /DESTINATION FORMAT=OXML OUTFILE=%s /TAG='k'." % q(f)] + komutlar + ["OMSEND TAG=['k']."]))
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
    # her parca: tek metin ya da alternatifler listesi; parcalar yolda BU SIRAYLA bulunmali (capraz tabloda satir/sutun
    # karismasin). Etiket metne ESIT olmali (degisken adlari icin) ya da '~' ile baslayan parcada bu metinle baslamali.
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


UYUM = []
YEDEK = []


def kontrol(ne, py, sp, tol=None, mutlak=False):
    if not DOGRULA:
        if sp is None and py is not None: YEDEK.append(ne)
        return py if sp is None else sp
    if py is None or (isinstance(py, float) and py != py):
        UYUM.append((ne, py, sp, 'OK' if sp is None else 'UYUMSUZ')); return sp
    if sp is None:
        UYUM.append((ne, py, None, 'JAMOVI_YOK' if JAMOVI else 'SPSS_YOK')); return py
    t = tol if tol is not None else max(5e-4, 1e-3 * abs(sp))
    ok = abs(py - sp) <= t or (mutlak and abs(abs(py) - abs(sp)) <= t)
    UYUM.append((ne, py, sp, 'OK' if ok else 'UYUMSUZ'))
    return sp


def ozet(ad, x, e, H, ek=''):
    """Ortalama, SS, medyan, C1/C3: Python; SPSS EXAMINE (liste bazinda) ya da jamovi descriptives ile dogrulanir."""
    if JAMOVI:
        s_ = sorted(x); D = H or {}; g = lambda k: jsay(D.get('%s[%s]' % (e, k)))
        R = {'ort': ort(x), 'ss': ss(x) if len(x) > 1 else None, 'med': pct7(s_, .5),
             'q1': pct7(s_, .25) if len(x) >= 3 else None, 'q3': pct7(s_, .75) if len(x) >= 3 else None}
        R['ort'] = kontrol('%s.ort_%s' % (ad, ek), R['ort'], g('mean'))
        R['ss'] = kontrol('%s.ss_%s' % (ad, ek), R['ss'], g('sd'))
        R['med'] = kontrol('%s.medyan_%s' % (ad, ek), R['med'], g('median'))
        if R['q1'] is not None:  # n<3: ceyreklik verilmez (SPSS HAVERAGE de bos birakir)
            R['q1'] = kontrol('%s.q1_%s' % (ad, ek), R['q1'], g('perc1'))
            R['q3'] = kontrol('%s.q3_%s' % (ad, ek), R['q3'], g('perc2'))
        return R
    s_ = sorted(x); R = {'ort': ort(x), 'ss': ss(x) if len(x) > 1 else float('nan'), 'med': pct(s_, .5), 'q1': pct(s_, .25), 'q3': pct(s_, .75)}
    R['ort'] = kontrol('%s.ort_%s' % (ad, ek), R['ort'], bul(H, 'Descriptives', e, 'Mean', 'Statistic'))
    R['ss'] = kontrol('%s.ss_%s' % (ad, ek), R['ss'], bul(H, 'Descriptives', e, 'Std. Deviation', 'Statistic'))
    R['med'] = kontrol('%s.medyan_%s' % (ad, ek), R['med'], bul(H, 'Descriptives', e, 'Median', 'Statistic'))
    WA = '~Weighted Average'
    R['q1'] = kontrol('%s.q1_%s' % (ad, ek), R['q1'], bul(H, 'Percentiles', WA, e, '25'))
    R['q3'] = kontrol('%s.q3_%s' % (ad, ek), R['q3'], bul(H, 'Percentiles', WA, e, '75'))
    return R


def sw(ad, x, e, H, ek=''):
    r_ = shapiro(x)
    if r_ is None: return None
    if JAMOVI:
        D = H or {}
        kontrol('%s.sw_W_%s' % (ad, ek), r_[0], jsay(D.get('%s[sww]' % e)), 1e-4)
        return kontrol('%s.sw_p_%s' % (ad, ek), r_[1], jsay(D.get('%s[sw]' % e)), 5e-3)
    kontrol('%s.sw_W_%s' % (ad, ek), r_[0], bul(H, 'Tests of Normality', e, 'Shapiro-Wilk', 'Statistic'), 1e-4)
    return kontrol('%s.sw_p_%s' % (ad, ek), r_[1], bul(H, 'Tests of Normality', e, 'Shapiro-Wilk', 'Sig.'), 5e-3)


sonuc = {'bicim': BICIM, 'zamanlar': ZAMAN, 'n_hasta': N_SATIR, 'veri_surum': 1, 'olcumler': []}
NOT = []
for o in OLC:
    ad = o['ad']; E = o['E']
    tam = [x for x in o['veri'] if all(v is not None for v in x)]
    n = len(tam); eksik = sum(1 for x in o['veri'] if any(v is not None for v in x)) - n
    R = {'ad': ad, 'tip': o['tip'], 'kaynak': [o.get('uzun_ad', v) for v in o['kaynak']] if BICIM == 'genis' else o['kaynak'],
         'n': n, 'eksik_cift': eksik}
    if eksik > 0:
        NOT.append('%s: en az bir zamanda değeri eksik olan %d hasta analiz dışı bırakılmıştır (analiz n=%d).' % (ad, eksik, n))
    if n < 2:
        NOT.append('%s: tam veri n=%d; analiz yapılmadı.' % (ad, n)); continue
    X = [list(x) for x in tam]
    if o['tip'] == 'sayisal':
        # once-sonra (profil) grafigi icin: analiz edilen tam veri, sutunlar ZAMAN sirasinda. sonuc/ klasorune kopyalanmaz.
        R['degerler'] = X
        kol_ = [[x[j] for x in X] for j in range(K)]
        ex = 'EXAMINE VARIABLES=%s /PLOT NPPLOT /STATISTICS DESCRIPTIVES /PERCENTILES(25,50,75) HAVERAGE /MISSING LISTWISE /NOTOTAL.' % ' '.join(E + ([o['D']] if K == 2 else []))
        if JAMOVI:
            JO = o['J']; jhata(o); H = JO.get('tanim')
            kontrol(ad + '.n', n, jsay(JO.get('n')))
        if K == 2 and JAMOVI:
            d = [b - a for a, b in X]
            R['ozet'] = [ozet(ad, kol_[j], E[j], H, ZAMAN[j]) for j in range(K)]
            R['fark_ozet'] = ozet(ad, d, o['D'], H, 'fark')
            R['sw_p'] = sw(ad, d, o['D'], H, 'fark')
            T = eslestirilmis_t(kol_[0], kol_[1]); JT = JO.get('t') or {}
            if not (T['t'] == T['t']): T['ga_alt'] = T['ga_ust'] = None  # farklar sabit: SH=0, jamovi GA vermez
            for k_ in ('fark', 't', 'df', 'p', 'ga_alt', 'ga_ust'):
                T[k_] = kontrol('%s.%s' % (ad, 'p_t' if k_ == 'p' else k_), T[k_], jsay(JT.get(k_)))
            if 'd' in T:
                T['d'] = kontrol(ad + '.d', T['d'], jsay(JT.get('d')))
                T['d_alt'] = kontrol(ad + '.d_alt', T['d_alt'], jsay(JT.get('d_alt')), 2e-3)
                T['d_ust'] = kontrol(ad + '.d_ust', T['d_ust'], jsay(JT.get('d_ust')), 2e-3)
            for k_ in ('g', 'g_alt', 'g_ust', 'J'):
                T.pop(k_, None)  # jamovi Hedges g vermiyor: iki motorla dogrulanamayan deger yazilmaz
            # jamovi Wilcoxon: V = (sonraki - onceki) pozitif farklarin sira toplami; p R kuraliyla; etki rank-biserial
            W = wilcoxon_r(kol_[1], kol_[0])
            W['V'] = kontrol(ad + '.V', W['V'], jsay(JT.get('V')))
            W['p'] = kontrol(ad + '.p_w', W['p'], jsay(JT.get('p_w')))
            S_ = W['n'] * (W['n'] + 1) / 2.0
            W['rb'] = kontrol(ad + '.rb', (2 * W['V'] / S_ - 1) if S_ > 0 else None, jsay(JT.get('rb')))
            R['t'], R['wilcoxon'] = T, W
        if K == 2 and not JAMOVI:
            H = calistir('e_' + E[0], [
                'T-TEST PAIRS=%s WITH %s (PAIRED) /CRITERIA=CI(.95) /MISSING=ANALYSIS.' % (E[1], E[0]),
                'NPAR TESTS /WILCOXON=%s WITH %s (PAIRED) /MISSING ANALYSIS.' % (E[1], E[0]), ex])
            d = [b - a for a, b in X]
            R['ozet'] = [ozet(ad, kol_[j], E[j], H, ZAMAN[j]) for j in range(K)]
            R['fark_ozet'] = ozet(ad, d, o['D'], H, 'fark')
            R['sw_p'] = sw(ad, d, o['D'], H, 'fark')
            T = eslestirilmis_t(kol_[0], kol_[1]); PT = 'Paired Samples Test'; dl = '%s - %s' % (E[1], E[0])
            T['fark'] = kontrol(ad + '.fark', T['fark'], bul(H, PT, dl, 'Mean'))
            T['t'] = kontrol(ad + '.t', T['t'], bul(H, PT, dl, 't'))
            T['df'] = kontrol(ad + '.df', T['df'], bul(H, PT, dl, 'df'))
            T['p'] = kontrol(ad + '.p_t', T['p'], bul(H, PT, dl, 'Sig. (2-tailed)'))
            T['ga_alt'] = kontrol(ad + '.ga_alt', T['ga_alt'], bul(H, PT, dl, 'Lower'))
            T['ga_ust'] = kontrol(ad + '.ga_ust', T['ga_ust'], bul(H, PT, dl, 'Upper'))
            ES = 'Paired Samples Effect Sizes'
            if 'd' in T:
                for k_, sat, et_ in (('d', "Cohen's d", 'Point Estimate'), ('d_alt', "Cohen's d", 'Lower'), ('d_ust', "Cohen's d", 'Upper'),
                                     ('g', "Hedges' correction", 'Point Estimate'), ('g_alt', "Hedges' correction", 'Lower'),
                                     ('g_ust', "Hedges' correction", 'Upper')):
                    sp = bul(H, ES, dl, sat, et_)
                    if sp is not None or not DOGRULA: T[k_] = kontrol('%s.%s' % (ad, k_), T[k_], sp, 2e-3)
            W = wilcoxon(kol_[0], kol_[1]); WT = 'Wilcoxon Test Statistics'; wl = '%s - %s' % (E[0], E[1])
            W['Z'] = kontrol(ad + '.Z', W['Z'], bul(H, WT, 'Z', wl), mutlak=True)
            W['p'] = kontrol(ad + '.p_w', W['p'], bul(H, WT, '~Asymp', wl))
            kontrol(ad + '.n_sifir', W['n_sifir'], bul(H, 'Wilcoxon Ranks', wl, 'Ties', 'N'))
            zs = bul(H, WT, 'Z', wl)
            W['r'] = kontrol(ad + '.r', W.get('r'), abs(zs) / math.sqrt(n) if zs is not None else None)
            R['t'], R['wilcoxon'] = T, W
        if K == 2:
            R['kucuk_n'] = n < ESIK_N
            ok = not R['kucuk_n'] and R['sw_p'] is not None and R['sw_p'] >= 0.05
            R['test'] = 'Eşleştirilmiş t' if ok else 'Wilcoxon'
            R['p_secilen'] = T['p'] if ok else W['p']
            if R['kucuk_n']:
                R['gerekce'] = 'tam veri n=%d<%d → normallik testine bakılmadan Wilcoxon işaretli sıralar testi' % (n, ESIK_N)
            elif R['sw_p'] is None:
                R['gerekce'] = 'farkların normalliği değerlendirilemedi → Wilcoxon işaretli sıralar testi'
            else:
                R['gerekce'] = 'farklarda (%s − %s) Shapiro-Wilk p%s → %s' % (ZAMAN[1], ZAMAN[0], ('<0.001' if R['sw_p'] < 0.001 else '=%.3f' % R['sw_p']),
                                                                       'normallikten anlamlı sapma yok → eşleştirilmiş t testi' if ok else 'normal dağılım varsayılamadı → Wilcoxon işaretli sıralar testi')
            if W['n_sifir'] and not ok:
                R['gerekce'] += '; farkı sıfır olan %d hasta Wilcoxon testinde dışlanır' % W['n_sifir']
        elif JAMOVI:
            R['ozet'] = [ozet(ad, kol_[j], E[j], H, ZAMAN[j]) for j in range(K)]
            R['sw_p'] = [sw(ad, kol_[j], E[j], H, ZAMAN[j]) for j in range(K)]
            AN = tekrarli_anova(X); JA = JO.get('anova') or {}
            # n<ESIK_N: tabloda Friedman kullanilir; jamovi kucuk orneklemde kuresellik degerlerini vermeyebilir (tekil kovaryans),
            # o zaman ANOVA degerleri zorunlu denetlenmez (tabloya girmez). n>=ESIK_N'de hepsi zorunlu.
            kA = lambda ne, py, sp, tol=None: py if (sp is None and n < ESIK_N) else kontrol(ne, py, sp, tol)
            if 'mauchly_W' in AN:
                AN['mauchly_W'] = kA(ad + '.mauchly_W', AN['mauchly_W'], jsay(JA.get('mauchly_W')), 1e-4)
                AN['mauchly_p'] = kA(ad + '.mauchly_p', AN['mauchly_p'], jsay(JA.get('mauchly_p')))
            AN['gg'] = kA(ad + '.gg_eps', AN['gg'], jsay(JA.get('gg')), 1e-4)
            for k_ in ('F', 'p_kd', 'p_gg', 'eta2p'):
                AN[k_] = kA('%s.%s' % (ad, k_), AN[k_], jsay(JA.get(k_)))
            for (a, b), v in AN['ikili'].items():
                v['p_bonf'] = kA('%s.bonf_%d_%d' % (ad, a + 1, b + 1), v['p_bonf'], jsay(((JA.get('ikili') or {}).get('%d %d' % (a + 1, b + 1)) or {}).get('p')))
            FR = friedman(X); JF = JO.get('friedman') or {}
            FR['chi2'] = kontrol(ad + '.friedman_chi2', FR['chi2'], jsay(JF.get('chi2')))
            FR['p'] = kontrol(ad + '.friedman_p', FR['p'], jsay(JF.get('p')))
            jw = jsay(JF.get('chi2'))
            FR['W'] = kontrol(ad + '.kendall_W', FR['W'], jw / (n * (K - 1)) if jw is not None else None)
            # jamovi'nin Friedman sonrasi ikili yontemi: Durbin-Conover (duzeltmesiz); Bonferroni burada uygulanir (cift sayisi ile carpilir)
            DC = durbin_conover(X); mc = K * (K - 1) // 2
            for (a, b), v in FR['ikili'].items():
                jp = jsay(((JF.get('ikili') or {}).get('%d %d' % (a + 1, b + 1)) or {}).get('p'))
                ph = kontrol('%s.durbin_%d_%d' % (ad, a + 1, b + 1), DC[(a, b)]['p'], jp)
                v.pop('p_bonf', None)
                v['t_dc'] = DC[(a, b)]['t']; v['p_ham'] = ph
                v['p_bonf'] = None if ph is None else min(1.0, ph * mc)
            R['anova'], R['friedman'] = AN, FR
        else:
            H = calistir('e_' + E[0], [
                'GLM %s /WSFACTOR=zaman %d Polynomial /METHOD=SSTYPE(3) /EMMEANS=TABLES(zaman) COMPARE ADJ(BONFERRONI) /PRINT=ETASQ /CRITERIA=ALPHA(.05) /WSDESIGN=zaman.' % (' '.join(E), K),
                'NPAR TESTS /FRIEDMAN=%s /KENDALL=%s /MISSING LISTWISE.' % (' '.join(E), ' '.join(E)),
                'NPTESTS /RELATED TEST(%s) FRIEDMAN(COMPARE=PAIRWISE) /MISSING SCOPE=ANALYSIS USERMISSING=EXCLUDE /CRITERIA ALPHA=0.999 CILEVEL=95.' % ' '.join(E),
                ex])
            R['ozet'] = [ozet(ad, kol_[j], E[j], H, ZAMAN[j]) for j in range(K)]
            R['sw_p'] = [sw(ad, kol_[j], E[j], H, ZAMAN[j]) for j in range(K)]
            AN = tekrarli_anova(X)
            MT = 'Mauchly Test'
            if 'mauchly_W' in AN:
                AN['mauchly_W'] = kontrol(ad + '.mauchly_W', AN['mauchly_W'], bul(H, MT, "Mauchly's W"), 1e-4)
                AN['mauchly_p'] = kontrol(ad + '.mauchly_p', AN['mauchly_p'], bul(H, MT, 'Sig.'))
            AN['gg'] = kontrol(ad + '.gg_eps', AN['gg'], bul(H, MT, 'Greenhouse-Geisser'), 1e-4)
            WS = 'Tests of Within Subjects Effects'
            AN['F'] = kontrol(ad + '.F', AN['F'], bul(H, WS, 'zaman', 'Sphericity Assumed', 'F'))
            AN['p_kd'] = kontrol(ad + '.p_kd', AN['p_kd'], bul(H, WS, 'zaman', 'Sphericity Assumed', 'Sig.'))
            AN['p_gg'] = kontrol(ad + '.p_gg', AN['p_gg'], bul(H, WS, 'zaman', 'Greenhouse-Geisser', 'Sig.'))
            AN['eta2p'] = kontrol(ad + '.eta2p', AN['eta2p'], bul(H, WS, 'zaman', 'Sphericity Assumed', 'Partial Eta Squared'))
            for (a, b), v in AN['ikili'].items():
                v['p_bonf'] = kontrol('%s.bonf_%d_%d' % (ad, a + 1, b + 1), v['p_bonf'],
                                      bul(H, 'EMMEANS Pairwise Comparisons', '(I) zaman', str(a + 1), '(J) zaman', str(b + 1), 'Sig.'))
            FR = friedman(X)
            FR['chi2'] = kontrol(ad + '.friedman_chi2', FR['chi2'], bul(H, 'Friedman Test Statistics', 'Chi-Square'))
            FR['p'] = kontrol(ad + '.friedman_p', FR['p'], bul(H, 'Friedman Test Statistics', 'Asymp. Sig.'))
            FR['W'] = kontrol(ad + '.kendall_W', FR['W'], bul(H, 'Kendall Test Statistics', "Kendall's W"))
            for (a, b), v in FR['ikili'].items():
                sp = bul(H, 'Pairwise Comparisons Table', ['%s-%s' % (E[a], E[b]), '%s-%s' % (E[b], E[a])], 'Adj. Sig.')
                v['p_bonf'] = kontrol('%s.dunn_%d_%d' % (ad, a + 1, b + 1), v['p_bonf'], sp)
            R['anova'], R['friedman'] = AN, FR
        if K > 2:
            R['kucuk_n'] = n < ESIK_N
            ok = not R['kucuk_n'] and all(p is not None and p >= 0.05 for p in R['sw_p'])
            swm = 'Shapiro-Wilk ' + ', '.join('%s %s' % (z, ('hesaplanamadı' if p is None else ('p<0.001' if p < 0.001 else 'p=%.3f' % p))) for z, p in zip(ZAMAN, R['sw_p']))
            if ok:
                kuresel = AN.get('mauchly_p') is None or AN['mauchly_p'] >= 0.05
                R['test'] = 'Tekrarlı ANOVA' if kuresel else 'Tekrarlı ANOVA (GG)'
                R['p_secilen'] = AN['p_kd'] if kuresel else AN['p_gg']
                R['gerekce'] = swm + ' → normallikten anlamlı sapma yok; Mauchly p%s → %s' % (
                    ('<0.001' if AN['mauchly_p'] < 0.001 else '=%.3f' % AN['mauchly_p']) if AN.get('mauchly_p') is not None else ' hesaplanamadı',
                    'küresellik varsayımı karşılandı → tekrarlı ölçümler ANOVA' if kuresel else 'küresellik varsayımı karşılanmadı → tekrarlı ölçümler ANOVA, Greenhouse-Geisser düzeltmesi (ε=%.3f)' % AN['gg'])
                R['ikili_sec'] = AN['ikili']
            else:
                R['test'] = 'Friedman'; R['p_secilen'] = FR['p']; R['ikili_sec'] = FR['ikili']
                R['gerekce'] = ('tam veri n=%d<%d → normallik testine bakılmadan Friedman testi' % (n, ESIK_N) if R['kucuk_n']
                                else swm + ' → en az bir zamanda normal dağılım varsayılamadı → Friedman testi')
            R['gerekce'] += '; ikili karşılaştırmalar ' + ('Bonferroni düzeltmeli eşleştirilmiş t' if ok else ('Durbin-Conover (Bonferroni düzeltmeli)' if JAMOVI else 'Dunn (Bonferroni düzeltmeli)'))
    else:
        m = len(o['duzeyler']); R['duzeyler'] = o['duzeyler']
        R['frekans'] = [[sum(1 for x in X if x[j] == c) for c in range(1, m + 1)] for j in range(K)]
        if m < 2:
            NOT.append('%s: tek düzey gözlendi; analiz yapılmadı.' % ad); continue
        if K == 2:
            tab = [[sum(1 for x in X if x[0] == a and x[1] == b) for b in range(1, m + 1)] for a in range(1, m + 1)]
            R['tablo'] = tab
            if JAMOVI:
                JO = o['J']; jhata(o); kontrol(ad + '.n', n, jsay(JO.get('n'))); JT_ = JO.get('tablo') or []
                for a in range(m):
                    for b in range(m):
                        kontrol('%s.hucre_%d_%d' % (ad, a + 1, b + 1), tab[a][b], jsay(JT_[a][b]) if a < len(JT_) and b < len(JT_[a]) else None)
            else:
                H = calistir('e_' + E[0], ['CROSSTABS VARIABLES=%s(1,%d) %s(1,%d) /TABLES=%s BY %s /STATISTICS=MCNEMAR /CELLS=COUNT.'
                                           % (E[0], m, E[1], m, E[0], E[1])])
                for a in range(m):
                    for b in range(m):
                        kontrol('%s.hucre_%d_%d' % (ad, a + 1, b + 1), tab[a][b], bul(H, 'Crosstabulation', 'Count', E[0], '%d' % (a + 1), E[1], '%d' % (b + 1)))
            if m == 2:
                R['test'] = 'McNemar'; b_, c_ = tab[0][1], tab[1][0]
                R['p_secilen'] = kontrol(ad + '.mcnemar_p', mcnemar_kesin(b_, c_), jsay(o['J'].get('mcnemar_p')) if JAMOVI else bul(H, 'Chi Square Tests', 'McNemar Test', '~Exact Sig.'))
                R['gerekce'] = '2×2 eşleştirilmiş tablo, uyumsuz çift %d (%s→%s: %d, %s→%s: %d) → McNemar testi (kesin binom)' % (
                    b_ + c_, o['duzeyler'][0], o['duzeyler'][1], b_, o['duzeyler'][1], o['duzeyler'][0], c_)
            else:
                chi, df, p = bowker(tab)
                if JAMOVI:
                    JB_ = o['J'].get('bowker') or {}
                    R['test'] = 'McNemar-Bowker'; R['bowker_chi2'] = kontrol(ad + '.bowker_chi2', chi, jsay(JB_.get('chi2')))
                    kontrol(ad + '.bowker_df', df, jsay(JB_.get('df')))
                    R['p_secilen'] = kontrol(ad + '.bowker_p', p, jsay(JB_.get('p')))
                    if JB_.get('ciftsiz'):
                        NOT.append('%s: toplamı sıfır olan hücre çifti olduğu için McNemar-Bowker bu çiftler dışarıda bırakılarak hesaplanmıştır (df=%d; SPSS ile aynı).' % (ad, df))
                else:
                    R['test'] = 'McNemar-Bowker'; R['bowker_chi2'] = kontrol(ad + '.bowker_chi2', chi, bul(H, 'Chi Square Tests', 'McNemar-Bowker Test', 'Value'))
                    kontrol(ad + '.bowker_df', df, bul(H, 'Chi Square Tests', 'McNemar-Bowker Test', 'df'))
                    R['p_secilen'] = kontrol(ad + '.bowker_p', p, bul(H, 'Chi Square Tests', 'McNemar-Bowker Test', '~Asymptotic Sig'))
                R['gerekce'] = '%d×%d eşleştirilmiş tablo → McNemar-Bowker simetri testi (df=%d)' % (m, m, df)
        else:
            if m > 2:
                NOT.append('%s: %d düzeyli kategorik değişkende üç ve daha fazla zaman için test eklentide yok; analiz yapılmadı.' % (ad, m)); continue
            Bm = [[1 if v == 1 else 0 for v in x] for x in X]
            if JAMOVI:
                JO = o['J']; jhata(o); kontrol(ad + '.n', n, jsay(JO.get('n'))); JFq = JO.get('frekans') or []
                for j in range(K):
                    for c in range(m):
                        kontrol('%s.frekans_%s_%d' % (ad, ZAMAN[j], c + 1), R['frekans'][j][c], jsay(JFq[j][c]) if j < len(JFq) and c < len(JFq[j]) else None)
                CQ = cochran(Bm); JC_ = JO.get('cochran') or {}
                CQ['Q'] = kontrol(ad + '.cochran_Q', CQ['Q'], jsay(JC_.get('Q')))
                CQ['p'] = kontrol(ad + '.cochran_p', CQ['p'], jsay(JC_.get('p')))
                # jamovi'de Cochran Q sonrasi ikili yontem yok: her zaman cifti icin kesin McNemar (iki motorda), Bonferroni ile
                mc = K * (K - 1) // 2
                for (a, b), v in CQ['ikili'].items():
                    b_ = sum(1 for x in Bm if x[a] == 1 and x[b] == 0); c_ = sum(1 for x in Bm if x[a] == 0 and x[b] == 1)
                    ph = kontrol('%s.mcnemar_%d_%d' % (ad, a + 1, b + 1), mcnemar_kesin(b_, c_),
                                 jsay(((JO.get('cochran_ikili') or {}).get('%d %d' % (a + 1, b + 1)) or {}).get('p')))
                    v['p_ham'] = ph; v['p_bonf'] = None if ph is None else min(1.0, ph * mc)
            else:
                H = calistir('e_' + E[0], ['NPAR TESTS /COCHRAN=%s /MISSING LISTWISE.' % ' '.join(E),
                                           'NPTESTS /RELATED TEST(%s) COCHRAN(SUCCESS=FIRST COMPARE=PAIRWISE) /MISSING SCOPE=ANALYSIS USERMISSING=EXCLUDE /CRITERIA ALPHA=0.999 CILEVEL=95.' % ' '.join(E)])
                for j in range(K):
                    for c in range(m):
                        kontrol('%s.frekans_%s_%d' % (ad, ZAMAN[j], c + 1), R['frekans'][j][c], bul(H, 'Cochran Frequencies', E[j], str(c + 1)))
                CQ = cochran(Bm)
                CQ['Q'] = kontrol(ad + '.cochran_Q', CQ['Q'], bul(H, 'Cochran Test Statistics', "Cochran's Q"))
                CQ['p'] = kontrol(ad + '.cochran_p', CQ['p'], bul(H, 'Cochran Test Statistics', 'Asymp. Sig.'))
                for (a, b), v in CQ['ikili'].items():
                    sp = bul(H, 'Pairwise Comparisons Table', ['%s-%s' % (E[a], E[b]), '%s-%s' % (E[b], E[a])], 'Adj. Sig.')
                    v['p_bonf'] = kontrol('%s.cochran_ikili_%d_%d' % (ad, a + 1, b + 1), v['p_bonf'], sp)
            R['cochran'] = CQ; R['test'] = 'Cochran Q'; R['p_secilen'] = CQ['p']; R['ikili_sec'] = CQ['ikili']
            R['gerekce'] = 'ikili değişken, %d zaman → Cochran Q testi; ikili karşılaştırmalar %sBonferroni düzeltmeli' % (K, 'kesin McNemar, ' if JAMOVI else '')
    sonuc['olcumler'].append(R)

if not sonuc['olcumler']:
    for x in NOT: print('NOT: ' + x)
    dur('analiz edilebilecek olcum kalmadi')

# ---------------- cikti ----------------
UST = str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹')
def fp(p): return '–' if p is None or p != p else ('<0.001' if p < 0.001 else '%.3f' % p)
def fpn(p): return 'p<0.001' if p < 0.001 else 'p=%.3f' % p
def ga(v, a, u, f='%.2f'): return (f + ' (' + f + '–' + f + ')') % (v, a, u)
if JAMOVI and not ISTENDI: UYUM[:] = [u for u in UYUM if u[3] == 'JAMOVI_YOK']
kotu = sum(1 for u in UYUM if u[3] != 'OK')
OL = sonuc['olcumler']
for R, ph in zip(OL, holm([R['p_secilen'] for R in OL])): R['p_holm'] = ph

HARF = 'ᵃᵇᶜᵈᵉᶠᵍʰⁱʲ'
if JAMOVI:
    TEST_AD_J = {'Friedman': 'Friedman testi (ikili karşılaştırma: Durbin-Conover, Bonferroni düzeltmeli)',
                 'Cochran Q': 'Cochran Q testi (ikili karşılaştırma: kesin McNemar, Bonferroni düzeltmeli)'}
TEST_AD = {'Eşleştirilmiş t': 'Eşleştirilmiş t testi', 'Wilcoxon': 'Wilcoxon işaretli sıralar testi',
           'McNemar': 'McNemar testi (kesin binom)', 'McNemar-Bowker': 'McNemar-Bowker simetri testi',
           'Tekrarlı ANOVA': 'Tekrarlı ölçümler ANOVA (ikili karşılaştırma: Bonferroni düzeltmeli eşleştirilmiş t)',
           'Tekrarlı ANOVA (GG)': 'Tekrarlı ölçümler ANOVA, Greenhouse-Geisser düzeltmeli (ikili karşılaştırma: Bonferroni düzeltmeli eşleştirilmiş t)',
           'Friedman': 'Friedman testi (ikili karşılaştırma: Dunn, Bonferroni düzeltmeli)',
           'Cochran Q': 'Cochran Q testi (ikili karşılaştırma: Bonferroni düzeltmeli)'}
if JAMOVI: TEST_AD.update(TEST_AD_J)
GOS = {'ort': 'ortalama ± standart sapma', 'ceyrek': 'medyan (Ç1–Ç3)', 'kat': 'n (%)'}
IMLER = []
def isaret(test, tip):
    if (test, tip) not in IMLER: IMLER.append((test, tip))
    return HARF[IMLER.index((test, tip))]


def ikili_metin(R):
    if R['p_secilen'] is None or R['p_secilen'] != R['p_secilen'] or R['p_secilen'] >= 0.05: return '–'
    an = ['%s–%s' % (ZAMAN[a], ZAMAN[b]) for (a, b), v in sorted(R['ikili_sec'].items()) if v['p_bonf'] is not None and v['p_bonf'] < 0.05]
    return ', '.join(an) if an else 'yok'


bas = ['Değişken', 'n'] + ZAMAN + (['Fark (%95 GA)'] if K == 2 else ['Anlamlı ikili farklar']) + ['Etki büyüklüğü', 'p']
L = ['| ' + ' | '.join(bas) + ' |', '|' + '---|' * len(bas)]
for R in OL:
    NOT.append('%s: %s.' % (R['ad'], R['gerekce']))
    if R['tip'] == 'sayisal':
        par = R['test'] in ('Eşleştirilmiş t', 'Tekrarlı ANOVA', 'Tekrarlı ANOVA (GG)'); tip = 'ort' if par else 'ceyrek'
        f2_ = lambda x: '–' if x is None else '%.2f' % x
        mq = lambda z: '%.2f (%s–%s)' % (z['med'], f2_(z['q1']), f2_(z['q3'])) if z['q1'] is not None else '%.2f (–)' % z['med']
        hc = [('%.2f ± %.2f' % (z['ort'], z['ss'])) if par else mq(z) for z in R['ozet']]
        if K == 2:
            T = R['t']; fz = R['fark_ozet']
            orta = [ga(T['fark'], T['ga_alt'], T['ga_ust']) if par else mq(fz)]
            if JAMOVI:
                rb_ = R['wilcoxon'].get('rb')
                eb = ('d=%s' % ga(T['d'], T['d_alt'], T['d_ust']) if 'd' in T else '') if par else ('r_rb=%.2f' % rb_ if rb_ is not None else '')
            else:
                eb = ('d=%s; g=%s' % (ga(T['d'], T['d_alt'], T['d_ust']), ga(T['g'], T['g_alt'], T['g_ust'])) if 'd' in T else '') if par else 'r=%.2f' % R['wilcoxon']['r']
        else:
            orta = [ikili_metin(R)]
            eb = 'η²p=%.3f' % R['anova']['eta2p'] if par else 'W=%.3f' % R['friedman']['W']
        R['isaret'] = isaret(R['test'], tip)
        L.append('| ' + ' | '.join([R['ad'], str(R['n'])] + hc + orta + [eb, fp(R['p_secilen']) + R['isaret']]) + ' |')
    else:
        R['isaret'] = isaret(R['test'], 'kat')
        orta = [''] if K == 2 else [ikili_metin(R)]
        L.append('| ' + ' | '.join([R['ad'], str(R['n'])] + [''] * K + orta + ['', fp(R['p_secilen']) + R['isaret']]) + ' |')
        for c, dz in enumerate(R['duzeyler']):
            L.append('| ' + ' | '.join(['&nbsp;&nbsp;' + dz, ''] + ['%d (%.1f%%)' % (R['frekans'][j][c], 100.0 * R['frekans'][j][c] / R['n']) for j in range(K)]
                                       + ['', '', '']) + ' |')

ALT = []
for i_, (t_, g_) in enumerate(IMLER):
    ALT.append('%s %s; değerler %s.' % (HARF[i_], TEST_AD[t_], GOS[g_]))
if K == 2 and any(R['tip'] == 'sayisal' for R in OL):
    fk = []
    if 'Eşleştirilmiş t' in [R['test'] for R in OL]: fk.append('eşleştirilmiş t satırlarında ortalama fark (%95 GA)')
    if 'Wilcoxon' in [R['test'] for R in OL]: fk.append('Wilcoxon satırlarında farkın medyanı (Ç1–Ç3)')
    ALT.append('Fark: %s − %s; %s.' % (ZAMAN[1], ZAMAN[0], ', '.join(fk)))
kis = []
tl = [R['test'] for R in OL]
if 'Eşleştirilmiş t' in tl: kis += ["d: Cohen's d (farkların standart sapmasıyla)"] + ([] if JAMOVI else ["g: Hedges' g"])
if 'Wilcoxon' in tl: kis.append('r_rb: sıra-çift serisel korelasyon (rank-biserial)' if JAMOVI else 'r: |Z|/√n')
if any(t.startswith('Tekrarlı') for t in tl): kis.append('η²p: kısmi eta kare')
if 'Friedman' in tl: kis.append('W: Kendall W')
if any(R['tip'] == 'sayisal' and R['test'] in ('Wilcoxon', 'Friedman') for R in OL): kis.append('Ç1–Ç3: birinci–üçüncü çeyreklik')
kis.append('GA: güven aralığı')
ALT.append('Kısaltmalar: ' + '; '.join(kis) + '.')

GN = [(('Analizler jamovi %s ile yapılmıştır (jmv %s, R %s). Çeyreklikler jamovi tanımıyla (R type 7, doğrusal interpolasyon) hesaplanmıştır; n<3 olan satırda çeyreklik verilmemiştir. '
        'Wilcoxon p değeri jamovi kuralıyla: farkı sıfır olmayan çift sayısı <50 ve sıfır ya da eşit fark yoksa kesin, aksi halde süreklilik düzeltmeli normal yaklaşım.'
        % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R'])) if JAMOVI else 'Çeyreklikler SPSS HAVERAGE (Definition 1) tanımıyla hesaplanmıştır.') + ' Her satırdaki değerler, tüm zamanlarda verisi tam olan hastalardan (n sütunu) hesaplanmıştır.',
      'Test seçimi: iki zamanda tam veri n<%d ise Wilcoxon işaretli sıralar testi; n≥%d ve farkların (sonraki − önceki) Shapiro-Wilk p≥0.05 ise eşleştirilmiş t testi, aksi halde Wilcoxon. '
      'Üç ve daha fazla zamanda n<%d ise Friedman; n≥%d ve tüm zamanlarda Shapiro-Wilk p≥0.05 ise tekrarlı ölçümler ANOVA (Mauchly p<0.05 ise Greenhouse-Geisser düzeltmesi; ikili karşılaştırma Bonferroni düzeltmeli eşleştirilmiş t), aksi halde Friedman (ikili karşılaştırma %s, Bonferroni düzeltmeli). '
      'Kategorik değişkenlerde iki zaman için 2×2 tabloda McNemar (kesin binom), daha çok düzeyde McNemar-Bowker; üç ve daha fazla zamanda ikili değişkenlerde Cochran Q%s.' % (ESIK_N, ESIK_N, ESIK_N, ESIK_N,
      'Durbin-Conover' if JAMOVI else 'Dunn', ' (ikili karşılaştırma kesin McNemar, Bonferroni düzeltmeli)' if JAMOVI else '')]
if JAMOVI and K > 2 and any(R['test'] == 'Friedman' for R in OL):
    GN.append("Friedman sonrası ikili karşılaştırma jamovi'nin yöntemiyle (Durbin-Conover) yapılmıştır; jamovi düzeltmesiz p verir, tablodaki karar Bonferroni düzeltmeli p (düzeltmesiz p × çift sayısı) ile verilmiştir. SPSS kipinde bu karşılaştırma Dunn yöntemiyledir.")
if JAMOVI and any(R['test'] == 'Cochran Q' for R in OL):
    GN.append("Cochran Q sonrası ikili karşılaştırma jamovi'de bulunmadığı için her zaman çifti kesin McNemar testiyle karşılaştırılmış, Bonferroni düzeltmesi uygulanmıştır%s. SPSS kipinde bu karşılaştırma SPSS'in Cochran ikili yöntemiyledir." % (' (iki hesapla doğrulandı)' if ISTENDI else ''))
if K > 2:
    GN.append('Anlamlı ikili farklar: yalnızca genel test p<0.05 olduğunda verilmiştir; Bonferroni düzeltmeli p<0.05 ölçüt alınmıştır. "yok": hiçbir çift anlamlı değil; "–": genel test anlamlı olmadığı için ikili karşılaştırma yorumlanmadı.')
if 'Wilcoxon' in tl and JAMOVI:
    GN.append('Wilcoxon satırlarında etki büyüklüğü r_rb = sıra-çift serisel korelasyon (rank-biserial; 2V/(n(n+1)/2) − 1, V pozitif farkların sıra toplamı, n farkı sıfır olmayan çift sayısı; −1 ile 1 arasında, 0 fark yok). Fark yönü: ' + ZAMAN[-1] + ' − ' + ZAMAN[0] + '.')
elif 'Wilcoxon' in tl:
    GN.append('Wilcoxon satırlarında etki büyüklüğü r = |Z|/√n (n: tam veri çifti sayısı, farkı sıfır olanlar dahil); kabaca 0.1 küçük, 0.3 orta, 0.5 büyük etki.')
if 'Eşleştirilmiş t' in tl and JAMOVI:
    GN.append("Eşleştirilmiş t satırlarında d = ortalama fark / farkların standart sapması (Cohen's d_z); %95 GA jamovi'nin verdiğidir. Farkın yönü: " + ZAMAN[-1] + ' − ' + ZAMAN[0] + '.')
elif 'Eşleştirilmiş t' in tl:
    GN.append("Eşleştirilmiş t satırlarında d = ortalama fark / farkların standart sapması (Cohen's d_z), g = Hedges düzeltmeli; %95 GA noncentral t dağılımıyla hesaplanmıştır. Farkın yönü: " + ZAMAN[-1] + ' − ' + ZAMAN[0] + '.')
mh = sum(1 for R in OL if R['p_secilen'] is not None and R['p_secilen'] == R['p_secilen'])
if mh > 1:
    kayip = [R['ad'] for R in OL if R['p_secilen'] is not None and R['p_secilen'] < 0.05 and R['p_holm'] >= 0.05]
    s_ = "Çoklu karşılaştırma: tablodaki p değerleri " + ("jamovi'nin" if JAMOVI else "SPSS'in") + " verdiği, düzeltilmemiş p değerleridir. %d değişken test edildiği için en az bir yanlış pozitif sonuç olasılığı tek bir teste göre yüksektir; Holm (1979) yöntemiyle düzeltilmiş p değerleri eslestirilmis.json dosyasında (p_holm) yer alır. " % mh
    s_ += ('Holm düzeltmesinden sonra anlamlılığını yitiren: ' + ', '.join(kayip) + '.') if kayip else 'Holm düzeltmesinden sonra anlamlılık kararı değişen değişken yoktur.'
    GN.append(s_)
if BICIM == 'uzun':
    GN.append('Veri uzun biçimdedir (her hasta-zaman bir satır); analiz için hasta başına tek satıra çevrilmiştir (' + ('Python ve R ayrı ayrı' if JAMOVI else 'SPSS CASESTOVARS') + '). Hasta sayısı: %d. Zaman sırası araştırmacının belirttiği gibidir: %s.' % (N_SATIR, ' → '.join(ZAMAN)))
if ISTENDI:
    GN.append("Doğrulama: tablodaki tüm istatistikler Python'da ve " + ("jamovi'de" if JAMOVI else "SPSS'te") + " birbirinden bağımsız hesaplanmış, %d/%d değer uyumlu bulunmuştur." % (len(UYUM) - kotu, len(UYUM)))
else:
    s_ = 'Kaynak: test istatistikleri, p değerleri, etki büyüklükleri ve özet değerler %s çıktısından alınmıştır; kategorik frekanslar veri dosyasından sayılmıştır.' % ('jamovi' if JAMOVI else 'SPSS')
    if YEDEK: s_ += ' SPSS çıktısında bulunamayan %d değer Python ile hesaplanmıştır: %s.' % (len(YEDEK), ', '.join(YEDEK))
    GN.append(s_)
NOTLAR = ['> **Araştırmacıya not** (yalnızca yorum içindir; son tabloya geçerken bu bölümü silin)', '>'] + ['> - ' + x_ for x_ in NOT + GN]
sonuc['arastirmaci_notu'] = NOT + GN
sonuc['tablo_alti'] = ALT
metin = '\n'.join(NOTLAR) + '\n\n' + '\n'.join(L) + '\n\n' + '\n\n'.join(ALT) + '\n'
tf = os.path.join(out, 'tablo.md')
if kotu == 0:
    io.open(tf, 'w', encoding='utf-8').write(metin)
elif os.path.exists(tf):
    os.remove(tf)
sonuc['kip'] = 'jamovi' if JAMOVI else ('dogrula' if DOGRULA else 'spss')
if JAMOVI: sonuc['motor'] = dict(J['motor'], jamovi=motor.surum().get('jamovi'))
sonuc['python_yedek'] = YEDEK
sonuc['dogrulama'] = [{'ne': n_, 'python': p_, ('jamovi' if JAMOVI else 'spss'): s_, 'durum': d_} for n_, p_, s_, d_ in UYUM]


def jsonla(o):
    if isinstance(o, dict): return {('%d-%d' % (k[0] + 1, k[1] + 1) if isinstance(k, tuple) else k): jsonla(v) for k, v in o.items()}
    if isinstance(o, list): return [jsonla(v) for v in o]
    return o


json.dump(jsonla(sonuc), io.open(os.path.join(out, 'eslestirilmis.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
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

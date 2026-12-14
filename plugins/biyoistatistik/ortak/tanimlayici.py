# -*- coding: utf-8 -*-
# Tanimlayici istatistikler. SPSS EXAMINE/FREQUENCIES ciktisi OMS (OXML) ile okunur ve ayni
# degerler Python'da bagimsiz olarak yeniden hesaplanir. Tek bir uyumsuzluk varsa tablo YAZILMAZ.
# jamovi motoru (veri temiz.csv): degerler jmv descriptives'ten (ortak/jmv/tanim.R), --dogrula ile Python'la dogrulanir;
# ceyreklik R type 7. jamovi Kolmogorov-Smirnov (Lilliefors) vermedigi icin normallik tablosunda yalnizca Shapiro-Wilk.
# Kullanim: python tanimlayici.py temiz.sav|temiz.csv plan.json cikti_klasoru [grup_degiskeni]
# Cikis kodlari: 0 basarili, 1 dogrulama basarisiz, 2 kullanim/plan hatasi ya da jamovi calismadi, 3 Python yok.
import sys, os, io, json, math, csv, shutil
import xml.etree.ElementTree as ET

def dur(m, k=2):
    print('DURDURULDU: ' + m)
    sys.exit(k)

a = sys.argv[1:]
# Varsayilan: tablo SPSS degerlerinden; --dogrula: Python ile bagimsiz yeniden hesaplanip karsilastirilir.
DOGRULA = '--dogrula' in a
a = [x for x in a if x != '--dogrula']
YEDEK = []
if len(a) < 3:
    dur('kullanim: tanimlayici.py temiz.sav plan.json cikti_klasoru [grup_degiskeni]')
sav, out = os.path.abspath(a[0]), os.path.abspath(a[2])
grup = a[3] if len(a) > 3 and a[3] else None
plan = json.load(io.open(a[1], encoding='utf-8'))
DEG = {d['spss_ad']: d for d in plan['degiskenler']}
if grup and (grup not in DEG or DEG[grup]['tip'] != 'kategorik'):
    dur('Grup degiskeni plan.json icinde kategorik olmali: %s' % grup)
SAY = [d['spss_ad'] for d in plan['degiskenler'] if d['tip'] == 'sayisal' and d['spss_ad'] != grup]
KAT = [d['spss_ad'] for d in plan['degiskenler'] if d['tip'] == 'kategorik' and d['spss_ad'] != grup]
if not SAY and not KAT:
    dur('Analiz edilecek sayisal/kategorik degisken yok.')
ETK = {}
for ad, d in DEG.items():
    ETK[d['baslik']] = ad
    ETK[ad] = ad

# ---------------- Bagimsiz Python hesaplari ----------------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor
JAMOVI = motor.jamovi_mi(sav)
from normallik import Phi, ppf, poly, shapiro, pct, pct7, lilliefors_p  # ortak, yan etkisiz modul

def tanim(x, pct=pct):
    n = len(x)
    r = {'n': n}
    if n == 0:
        return r
    x = sorted(x); mn = sum(x) / n
    med = x[n // 2] if n % 2 else (x[n // 2 - 1] + x[n // 2]) / 2.0
    r.update(mean=mn, min=x[0], max=x[-1], median=med)
    for k, p in (('p25', .25), ('p50', .5), ('p75', .75)):
        y = pct(x, p)
        if y is not None: r[k] = y
    if n < 2:
        return r
    s = math.sqrt(sum((v - mn) ** 2 for v in x) / (n - 1))
    r['sd'] = s
    if s <= 0:
        return r
    m3 = sum((v - mn) ** 3 for v in x); m4 = sum((v - mn) ** 4 for v in x)
    if n > 2:
        r['skew'] = n * m3 / ((n - 1) * (n - 2) * s ** 3)
        r['skew_se'] = math.sqrt(6.0 * n * (n - 1) / ((n - 2) * (n + 1) * (n + 3)))
    if n > 3:
        r['kurt'] = n * (n + 1) * m4 / ((n - 1) * (n - 2) * (n - 3) * s ** 4) - 3.0 * (n - 1) ** 2 / ((n - 2) * (n - 3))
        r['kurt_se'] = 2 * r['skew_se'] * math.sqrt((n * n - 1.0) / ((n - 3) * (n + 5)))
    sw = shapiro(x)
    if sw:
        r['sw_W'], r['sw_p'] = sw
    F = [Phi((v - mn) / s) for v in x]
    r['ks_D'] = max(max((i + 1.0) / n - f, f - float(i) / n) for i, f in enumerate(F))
    r['ks_p'] = lilliefors_p(r['ks_D'], n)
    return r

# ---------------- jamovi ----------------
JE = (('n', 'n'), ('mean', 'mean'), ('median', 'median'), ('sd', 'sd'), ('min', 'min'), ('max', 'max'), ('p25', 'perc1'),
      ('p50', 'perc2'), ('p75', 'perc3'), ('skew', 'skew'), ('skew_se', 'seSkew'), ('kurt', 'kurt'), ('kurt_se', 'seKurt'),
      ('sw_W', 'sww'), ('sw_p', 'sw'))

def tol(k, e):
    if k in ('sw_W', 'ks_D'): return 1e-4
    if k == 'sw_p': return 5e-3
    return 1e-6 * max(1.0, abs(e)) + 1e-9

if JAMOVI:
    os.makedirs(out, exist_ok=True)
    try:
        kol_, meta_ = motor.veri_oku(sav)
    except motor.MotorHatasi as e:
        dur(str(e))
    gerek = SAY + KAT + ([grup] if grup else [])
    eks = [v for v in gerek if v not in kol_]
    if eks:
        dur('Veri dosyasinda bulunmayan degisken(ler): %s' % ', '.join(eks))
    ETJ = motor.etiketler(meta_)
    VL = {v: ETJ.get(v, {}) for v in KAT + ([grup] if grup else [])}
    def etiket(v, kod):
        return VL.get(v, {}).get(float(kod), '%g' % kod)
    veri = [dict(zip(gerek, r)) for r in zip(*[kol_[v] for v in gerek])]
    KOL = [('Toplam', None)]
    bos_grup = 0
    if grup:
        kodlar = sorted(set(r[grup] for r in veri if r[grup] is not None))
        KOL += [(etiket(grup, k), k) for k in kodlar]
        bos_grup = sum(1 for r in veri if r[grup] is None)
    def sec(kod):
        return veri if kod is None else [r for r in veri if r[grup] == kod]
    try:
        J, _ = motor.r_calistir('tanim', {'veri': sav, 'meta': os.path.join(os.path.dirname(sav), motor.META), 'sayisal': SAY,
                                          'kategorik': KAT, 'grup': grup, 'kodlar': [k for _, k in KOL[1:]]},
                                os.path.join(out, '_motor'), 'tanim')
    except motor.MotorHatasi as e:
        dur(str(e))
    uyum, PY, KN, EKSIK = [], {}, 0, []
    for ad, kod in KOL:
        K = J['kolonlar'].get('toplam' if kod is None else '%g' % kod) or {}
        if 'hata' in K:
            dur('jamovi %s kolonunda calismadi: %s' % (ad, K['hata']))
        sat = sec(kod)
        D = K.get('tanim') or {}
        for v in SAY:
            r = tanim([float(x[v]) for x in sat if x[v] is not None], pct7)
            r.pop('ks_D', None); r.pop('ks_p', None)  # jamovi Lilliefors vermez: iki motorla dogrulanamayan deger yazilmaz
            for k, an in JE:
                if k not in r:
                    continue
                g = D.get('%s[%s]' % (v, an))
                if g is None or isinstance(g, str):
                    EKSIK.append('%s | %s | %s' % (ad, v, k)); continue
                KN += 1
                if DOGRULA and abs(r[k] - g) > tol(k, r[k]):
                    uyum.append('%s | %s | %s: jamovi %r, Python %r' % (ad, v, k, g, r[k]))
                elif k != 'n':
                    r[k] = g  # tabloya jamovi degeri
            PY[(ad, v)] = r
        FR = K.get('frekans') or {}
        for v in KAT:
            say = {}
            for x in sat:
                if x[v] is not None:
                    l = etiket(v, x[v]); say[l] = say.get(l, 0) + 1
            F = FR.get(v) if isinstance(FR.get(v), dict) else {}
            jf = {etiket(v, float(c)): int(n) for c, n in F.items() if n}
            KN += 1
            if DOGRULA and jf != say:
                uyum.append('%s | %s: jamovi frekanslari %r, Python %r' % (ad, v, jf, say))
            PY[(ad, v)] = say if DOGRULA or not jf else jf
    if EKSIK:
        dur('jamovi ciktisinda beklenen deger(ler) yok (dogrulama uyumsuzlugu degil, motor sorunu): ' + '; '.join(EKSIK[:10]))
    print('motor: jamovi %s (jmv %s, R %s)' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R']))

# ---------------- SPSS ----------------
if not JAMOVI:
    import locale
    locale.setlocale(locale.LC_ALL, 'English_United States.1252')
    try:
        import spss
    except ImportError:
        print('SPSS Python modulu bulunamadi; betigi spss_py.sh ile calistirin.')
        sys.exit(3)
    os.makedirs(out, exist_ok=True)
    tmpd = os.path.join(out, '_oms')
    shutil.rmtree(tmpd, ignore_errors=True)  # onceki calismadan kalan OXML dosyalari
    os.makedirs(tmpd, exist_ok=True)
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

    try:
        spss.Submit("SET LOCALE='English_United States.1252'.")
        # Konsolu sade tut: tablolar ekrana basilmaz (OXML dosyalarina yazilmaya devam eder), uyarilar gorunur kalir.
        if os.environ.get('BIYO_AYRINTI') != '1':
            spss.SetOutput('OFF')  # OXML dosyalari yazilmaya devam eder; ayrinti icin BIYO_AYRINTI=1
    except Exception as e:
        print('locale bootstrap:', e)
    sub(['SET OLANG=ENGLISH DECIMAL=DOT.', 'GET FILE=%s.' % q(sav.replace(os.sep, '/'))])
    ADLAR = [spss.GetVariableName(i) for i in range(spss.GetVariableCount())]
    gerek = SAY + KAT + ([grup] if grup else [])
    eks = [v for v in gerek if v not in ADLAR]
    if eks:
        dur('Veri dosyasinda bulunmayan degisken(ler): %s' % ', '.join(eks))
    # Betik sayi kodlu degisken bekler; metin (string) degisken eski/baska yolla uretilmis temiz.sav demektir.
    METIN = [v for v in gerek if spss.GetVariableType(ADLAR.index(v)) != 0]
    if METIN:
        dur('metin (string) olarak kayitli degisken(ler): %s. Betik sayi kodlu degisken bekler; temiz.sav eski bir '
            'surumle uretilmis olabilir. /biyoistatistik:veri-temizle yeniden calistirilmali.' % ', '.join(METIN))
    import spv
    SPV = spv.baslat(out)

    # Deger etiketleri dosyadan; okunamazsa plan sirasindan turetilir.
    VL = {}
    try:
        spss.StartDataStep()
        ds = spss.Dataset()
        for v in KAT + ([grup] if grup else []):
            VL[v] = {float(k): str(l) for k, l in ds.varlist[v].valueLabels.data.items()}
        spss.EndDataStep()
    except Exception as e:
        try: spss.EndDataStep()
        except Exception: pass
        print('Deger etiketleri okunamadi (%s); plan sirasi kullaniliyor.' % e)
        for v in KAT + ([grup] if grup else []):
            etk = []
            for x in DEG[v]['kategori_esle'].values():
                if x not in etk: etk.append(x)
            VL[v] = {float(i + 1): x for i, x in enumerate(etk)}

    def etiket(v, kod):
        return VL.get(v, {}).get(float(kod), '%g' % kod)

    idx = [ADLAR.index(v) for v in gerek]
    cur = spss.Cursor(idx, accessType='r'); veri = cur.fetchall(); cur.close()
    veri = [dict(zip(gerek, r)) for r in veri]

    KOL = [('Toplam', None)]
    bos_grup = 0
    if grup:
        kodlar = sorted(set(r[grup] for r in veri if r[grup] is not None))
        KOL += [(etiket(grup, k), k) for k in kodlar]
        bos_grup = sum(1 for r in veri if r[grup] is None)

    def sec(kod):
        return veri if kod is None else [r for r in veri if r[grup] == kod]

    NS = '{http://www.ibm.com/software/analytics/spss/xml/oms}'

    def hucreler(f):
        res = []
        def gez(el, cmd, st, tv, yol):
            t = el.tag.replace(NS, '')
            if t == 'command': cmd = el.get('command')
            if t == 'pivotTable': st, tv = el.get('subType'), el.get('varName')
            if t in ('category', 'group'):
                yol = yol + [(el.get('text') or '', el.get('varName'))]
            if t == 'cell':
                res.append((cmd, st, tv, yol, el.get('number'), el.get('text')))
                return
            for ch in el:
                gez(ch, cmd, st, tv, yol)
        gez(ET.parse(f).getroot(), None, None, None, [])
        return res

    def sayi(nm, tx):
        if nm not in (None, ''):
            try: return float(nm)
            except ValueError: pass
        s = ''.join(ch for ch in (tx or '') if ch in '0123456789.-eE')
        try: return float(s)
        except ValueError: return None

    def degisken(tv, yol):
        for _, vn in yol:
            if vn in ETK: return ETK[vn]
        if tv in ETK: return ETK[tv]
        for tx, _ in yol:
            if tx in ETK: return ETK[tx]
        return None

    STAT = {'Mean': 'mean', 'Median': 'median', 'Std. Deviation': 'sd', 'Minimum': 'min',
            'Maximum': 'max', 'Skewness': 'skew', 'Kurtosis': 'kurt'}

    def spss_calistir(kod, ad):
        f = os.path.join(tmpd, 'oms_%s.xml' % ad).replace(os.sep, '/')
        on = [] if kod is None else ['TEMPORARY.', 'SELECT IF (%s = %s).' % (grup, repr(float(kod)))]
        L = ['* --- Kolon: %s ---.' % ad,
             "OMS /SELECT TABLES /IF COMMANDS=['Explore' 'Frequencies'] /DESTINATION FORMAT=OXML OUTFILE=%s /TAG='tan'." % q(f)]
        if SAY:
            L += on + ['EXAMINE VARIABLES=%s /PLOT NPPLOT /STATISTICS DESCRIPTIVES' % ' '.join(SAY),
                       '  /PERCENTILES(25,50,75) HAVERAGE /MISSING PAIRWISE /NOTOTAL.']
        if KAT:
            L += on + ['FREQUENCIES VARIABLES=%s /ORDER=ANALYSIS.' % ' '.join(KAT)]
        L += ["OMSEND TAG=['tan']."]
        sub(L)
        S = {v: {} for v in SAY}; FR = {v: {} for v in KAT}
        for cmd, st, tv, yol, nm, tx in hucreler(f):
            v = degisken(tv, yol); x = sayi(nm, tx)
            T = [t for t, _ in yol]
            if v is None or x is None: continue
            if cmd == 'Explore' and v in S:
                if st == 'Case Processing Summary' and 'Valid' in T and 'N' in T:
                    S[v]['n'] = x
                elif st == 'Descriptives':
                    k = next((STAT[t] for t in T if t in STAT), None)
                    if k is None: continue
                    if 'Std. Error' in T:
                        if k in ('skew', 'kurt'): S[v][k + '_se'] = x
                    elif 'Statistic' in T:
                        S[v][k] = x
                elif st == 'Percentiles' and any(t.startswith('Weighted Average') for t in T):
                    for p in ('25', '50', '75'):
                        if p in T: S[v]['p' + p] = x
                elif st == 'Tests of Normality':
                    tst = 'ks' if any(t.startswith('Kolmogorov') for t in T) else ('sw' if 'Shapiro-Wilk' in T else None)
                    if tst is None: continue
                    if 'Statistic' in T: S[v]['ks_D' if tst == 'ks' else 'sw_W'] = x
                    elif 'Sig.' in T: S[v]['sw_p' if tst == 'sw' else 'ks_p'] = x
            elif cmd == 'Frequencies' and v in FR and 'Valid' in T and 'Frequency' in T:
                i = T.index('Frequency')
                lab = T[i - 1] if i > 0 else None
                if lab and lab not in ('Valid', 'Total'):
                    FR[v][lab] = x
        return S, FR

    def tol(k, e):
        if k in ('sw_W', 'ks_D'): return 1e-4
        if k == 'sw_p': return 5e-3
        return 1e-6 * max(1.0, abs(e)) + 1e-9

    CEKIRDEK = ('n', 'mean', 'median', 'min', 'max', 'p25', 'p50', 'p75')
    uyum, PY, SP, KN = [], {}, {}, 0
    for ad, kod in KOL:
        S, FR = spss_calistir(kod, 'toplam' if kod is None else 'g%g' % kod)
        sat = sec(kod)
        for v in SAY:
            r = tanim([float(x[v]) for x in sat if x[v] is not None])
            PY[(ad, v)], SP[(ad, v)] = r, S[v]
            # tabloya her iki kipte SPSS degerleri; SPSS'in vermedigi degerler Python'dan
            PY[(ad, v)] = dict(r, **{k: g for k, g in S[v].items() if k in r and g is not None})
            if not DOGRULA:
                YEDEK.extend('%s %s %s' % (ad, v, k) for k in CEKIRDEK if r.get(k) is not None and S[v].get(k) is None and r['n'] > 0)
                continue
            for k, e in r.items():
                g = S[v].get(k)
                if g is None:
                    if k in CEKIRDEK and r['n'] > 0:
                        uyum.append('%s | %s | %s: SPSS degeri yok, Python %r' % (ad, v, k, e))
                    continue
                KN += 1
                if k == 'ks_p':
                    # p<0.10: Dallal-Wilkinson birebir. p>=0.10: SPSS [0.10, 0.20] araliginda olmali (.200 = alt sinir).
                    ok = abs(e - g) <= max(5e-4, 1e-3 * abs(g)) if e < 0.1 else (0.1 - 5e-4 <= g <= 0.2 + 1e-9)
                    if not ok:
                        uyum.append('%s | %s | ks_p: SPSS %r, Python (Dallal-Wilkinson) %r' % (ad, v, g, e))
                    continue
                if abs(e - g) > tol(k, e):
                    uyum.append('%s | %s | %s: SPSS %r, Python %r' % (ad, v, k, g, e))
            for k, g in S[v].items():
                if k not in r and not k.endswith('_p_spss'):
                    uyum.append('%s | %s | %s: SPSS %r, Python degeri yok' % (ad, v, k, g))
        for v in KAT:
            say = {}
            for x in sat:
                if x[v] is not None:
                    l = etiket(v, x[v]); say[l] = say.get(l, 0) + 1
            PY[(ad, v)] = say
            sp = {k: int(c) for k, c in FR[v].items() if c}
            if not DOGRULA:
                if sp: PY[(ad, v)] = sp
                elif say: YEDEK.append('%s %s frekans' % (ad, v))
                continue
            KN += 1
            if sp != say:
                uyum.append('%s | %s: SPSS frekanslari %r, Python %r' % (ad, v, sp, say))

df = os.path.join(out, 'dogrulama.txt')
if not JAMOVI:
  with io.open(os.path.join(out, 'tanimlayici.sps'), 'w', encoding='utf-8-sig') as f:
    # OMS satirlari yalnizca betik icin gerekli; kayit SPSS'te dogrudan calistirilabilsin.
    kayit = ['\n'.join(l for l in b.split('\n') if not l.startswith(('OMS ', 'OMSEND'))) for b in log]
    f.write('* Otomatik uretilen sozdizimi (tanimlayici.py). SPSS sozdizimi penceresinde dogrudan calistirilabilir.\n\n' + '\n\n'.join(kayit) + '\n')
if uyum:
    with io.open(df, 'w', encoding='utf-8') as f:
        f.write('DOGRULAMA BASARISIZ - tablo yazilmadi.\n' + '\n'.join(uyum) + '\n')
    print('!!! DOGRULAMA BASARISIZ, tablo yazilmadi:')
    print('\n'.join(uyum))
    sys.exit(1)

# ---------------- Tablolar ----------------
def ondalik(v):
    xs = [float(r[v]) for r in veri if r[v] is not None]
    m = 0
    for x in xs:
        s = ('%.6f' % x).rstrip('0')
        m = max(m, len(s.split('.')[1]) if '.' in s else 0)
    return min(m + 1, 3)

def fp(p):
    return '<0.001' if p < 0.001 else '%.3f' % p

baslik = ['Değişken'] +['%s (n=%d)' % (ad, len(sec(kod))) for ad, kod in KOL]
sat = []
CEYREK = []  # HAVERAGE ile Ç1/Ç3 hesaplanamayan hucreler
for v in SAY:
    d = ondalik(v); f = '%.' + str(d) + 'f'
    sat.append(['%s, n' % DEG[v]['baslik']] + ['%d' % PY[(ad, v)]['n'] for ad, _ in KOL])
    sat.append(['  Ortalama ± SS'] + [(f % PY[(ad, v)]['mean'] + ' ± ' + f % PY[(ad, v)]['sd']) if 'sd' in PY[(ad, v)] else '-' for ad, _ in KOL])
    def mq(r, ad, v=v, f=f):
        if not r['n']: return '-'
        s = '%s (%s–%s)' % tuple(f % r[k] if k in r else '-' for k in ('median', 'p25', 'p75'))
        if 'p25' not in r or 'p75' not in r:
            CEYREK.append('%s / %s (n=%d)' % (DEG[v]['baslik'], ad, r['n']))
            s += ' †'
        return s
    sat.append(['  Medyan (Ç1–Ç3)'] + [mq(PY[(ad, v)], ad) for ad, _ in KOL])
    sat.append(['  Min–Maks'] + [('%s–%s' % (f % PY[(ad, v)]['min'], f % PY[(ad, v)]['max'])) if PY[(ad, v)]['n'] else '-' for ad, _ in KOL])
for v in KAT:
    sat.append(['%s, n (%%)' % DEG[v]['baslik']] + [''] * len(KOL))
    labs = [VL[v][k] for k in sorted(VL.get(v, {}))] or sorted(PY[(KOL[0][0], v)])
    for l in labs:
        h = ['  ' + l]
        for ad, _ in KOL:
            c = PY[(ad, v)]; tot = sum(c.values())
            h.append('%d (%.1f)' % (c.get(l, 0), 100.0 * c.get(l, 0) / tot) if tot else '-')
        sat.append(h)
    kay = ['  Eksik'] + ['%d' % (len(sec(kod)) - sum(PY[(ad, v)].values())) for ad, kod in KOL]
    if any(x != '0' for x in kay[1:]): sat.append(kay)

nb = ['Değişken', 'Kolon', 'n', 'Farklı değer', 'Shapiro-Wilk p'] + ([] if JAMOVI else ['Kolmogorov-Smirnov p'])
ns = []
for v in SAY:
    for ad, kod in KOL:
        r = PY[(ad, v)]
        fd = len(set(float(x[v]) for x in sec(kod) if x[v] is not None))
        # W ve D tabloya yazilmaz (yalnizca p); --dogrula kipinde yine SPSS ile karsilastirilir
        ns.append([DEG[v]['baslik'], ad, '%d' % r['n'], '%d' % fd,
                   fp(r['sw_p']) if 'sw_p' in r else '-'] +
                  ([] if JAMOVI else [(fp(r['ks_p']) if r['ks_p'] < 0.1 else '≥0.10') if 'ks_p' in r else '-']))

def md(b, rs):
    # alt satir girintisi &nbsp; ile: kopyala-yapistirda ve markdown goruntuleyicide kaybolmaz (CSV duz bosluk kalir)
    def g(c):
        return '&nbsp;&nbsp;' + c[2:] if c.startswith('  ') else c
    return '\n'.join(['| ' + ' | '.join(b) + ' |', '|' + '---|' * len(b)] + ['| ' + ' | '.join([g(r[0])] + list(r[1:])) + ' |' for r in rs])

for ad, b, rs in (('tanimlayici.csv', baslik, sat), ('normallik.csv', nb, ns)):
    with io.open(os.path.join(out, ad), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';'); w.writerow(b); w.writerows(rs)
# Tablo alti: yalnizca makaleye girecek kisa dipnotlar
ALT = ['Değerler n, ortalama ± SS, medyan (Ç1–Ç3) ve min–maks ya da n (%) olarak verilmiştir; yüzdeler eksik olmayanlar üzerinden hesaplanmıştır.']
if CEYREK:
    ALT.append('† Örneklem çok küçük olduğu için bu hücrede Ç1 ve/veya Ç3 hesaplanamamıştır.')
if bos_grup:
    ALT.append('Grup bilgisi (%s) eksik olan %d olgu yalnızca Toplam kolonunda yer almaktadır.' % (grup, bos_grup))
ALT.append('Kısaltmalar: SS: standart sapma; Ç1–Ç3: birinci–üçüncü çeyreklik.')
# Arastirmaciya not: yontem aciklamalari ve kaynak/dogrulama (tablonun ustune yazilir; Word/Excel'e aktarilmaz)
GN = [('Analizler jamovi %s ile yapılmıştır (jmv %s, R %s). Çeyreklikler jamovi tanımıyla (R type 7, doğrusal interpolasyon) hesaplanmıştır.'
       % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R'])) if JAMOVI else 'Çeyreklikler SPSS HAVERAGE (Definition 1) tanımıyla hesaplanmıştır.']
if CEYREK:
    GN.append('† işaretli hücrelerde Ç1 ve/veya Ç3 HAVERAGE tanımıyla hesaplanamadı (SPSS de boş bırakır): ' + '; '.join(CEYREK) + '. Bu hücrelerde medyan yerine değerlerin tek tek verilmesi düşünülebilir.')
GN.append('Normallik testleri küçük örneklemde güçsüz, çok tekrar eden değerlerde (n ile karşılaştırıldığında az "Farklı değer") yanıltıcı olabilir. Test seçimi bu tabloya tek başına dayanmamalı; n ve farklı değer sayısıyla birlikte değerlendirilmeli.')
if JAMOVI: GN.append('Normallik tablosunda yalnızca Shapiro-Wilk verilmiştir; jamovi tanımlayıcı istatistiklerde başka bir normallik testi vermediği için ikinci bir test iki bağımsız hesapla doğrulanamaz.')
else: GN.append('Kolmogorov-Smirnov p: SPSS Kolmogorov-Smirnov testi (Lilliefors düzeltmeli; SPSS tablosunda "Kolmogorov-Smirnov" başlığı ve "Lilliefors Significance Correction" dipnotu). p<0.10 için Dallal-Wilkinson (1986) yaklaşımı Python ve SPSS\'te birebir doğrulanmıştır; p≥0.10 bölgesinde SPSS tablo enterpolasyonu / .200 alt sınırı kullandığı için p "≥0.10" olarak verilmiştir.')
if DOGRULA:
    GN.append('Doğrulama: tablodaki değerler Python\'da ve %s birbirinden bağımsız hesaplanmış, %d değer uyumlu bulunmuştur.' % ("jamovi'de" if JAMOVI else "SPSS'te", KN))
else:
    GN.append(('Kaynak: tablodaki değerler jamovi çıktısından alınmıştır.' if JAMOVI else 'Kaynak: tablodaki değerler SPSS EXAMINE ve FREQUENCIES çıktısından alınmıştır.') + (' SPSS çıktısında bulunamayan %d değer Python ile hesaplanmıştır.' % len(YEDEK) if YEDEK else ''))
NOTLAR = ['> **Araştırmacıya not** (yalnızca yorum içindir; son tabloya geçerken bu bölümü silin)', '>'] + ['> - ' + x for x in GN]
with io.open(os.path.join(out, 'tanimlayici.md'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(NOTLAR) + '\n\n# Tanımlayıcı istatistikler\n\n' + md(baslik, sat) + '\n\n' + '\n\n'.join(ALT) + '\n\n## Normallik\n\n' + md(nb, ns) + '\n')
if DOGRULA:
    msg = 'Dogrulama: %d deger %s ile Python arasinda karsilastirildi, uyumsuzluk yok.' % (KN, 'jamovi' if JAMOVI else 'SPSS')
else:
    msg = 'Dogrulama: kapali (tablo %s degerlerinden; bagimsiz Python kontrolu icin --dogrula)' % ('jamovi' if JAMOVI else 'SPSS')
    if YEDEK: msg += '\nSPSS ciktisinda bulunamayip Python ile doldurulan: ' + ', '.join(YEDEK)
with io.open(df, 'w', encoding='utf-8') as f:
    f.write(msg + '\n')
print(msg)
if CEYREK:
    print('UYARI: C1/C3 hesaplanamayan hucreler (SPSS de bos birakir): ' + '; '.join(CEYREK))
if bos_grup:
    print('UYARI: grup degiskeni (%s) eksik olan %d olgu yalnizca Toplam kolonunda.' % (grup, bos_grup))
if not JAMOVI:
    shutil.rmtree(tmpd, ignore_errors=True)  # basarisizlikta dosyalar hata ayiklama icin kalir
    if os.path.isdir(tmpd):
        print('Not: gecici klasor silinemedi (kilitli olabilir): ' + tmpd)
print('Ciktilar: ' + out)

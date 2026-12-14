# -*- coding: utf-8 -*-
# Cok grup (k>=3) karsilastirmalari: her istatistik Python'da ve SPSS'te bagimsiz hesaplanip birebir dogrulanir.
# Sayisal: ANOVA, Welch, Brown-Forsythe, Levene (ort/medyan), etki buyuklukleri, Tukey HSD, Games-Howell,
#          Kruskal-Wallis, Dunn-Bonferroni; Shapiro-Wilk, medyan, C1/C3 (HAVERAGE), min/maks (EXAMINE).
# Kategorik: Pearson ki-kare, olabilirlik orani, Cramer V, Fisher-Freeman-Halton.
# Cikti: tablo.md (yayin tablosu: sabit test secim kurali, arastirmaciya not, p yaninda test isareti; tek bir
#        uyumsuzluk varsa YAZILMAZ), sonuc.json (tum kontroller), *.xml (SPSS ham ciktisi).
# jamovi motoru (veri temiz.csv): degerler jmv'den (ortak/jmv/cok.R), --dogrula ile Python'la dogrulanir; ceyreklik R type 7.
#   jamovi'de Brown-Forsythe yoktur (tabloda kullanilmaz, dogrulanmaz); Tukey/G-H icin yalniz fark ve p, Dunn icin z ve p karsilastirilir.
# Kullanim: spss_py.sh cok_grup.py veri.sav|temiz.csv cikti_klasoru grup [--say v1,v2] [--kat v3,v4]
# --say / --kat verilmezse olcum duzeyine gore otomatik secilir (scale -> sayisal, nominal/ordinal -> kategorik).
# Bos liste icin deger bos verilir (--kat ""): o turde hic degisken analiz edilmez, otomatik secim yapilmaz.
import sys, os, re, json, math, locale
import xml.etree.ElementTree as ET
BURA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURA)
import motor
from istat import anova, welch, brown_forsythe, levene, tukey, games_howell, kruskal, dunn, rxc, ffh_rxc, ort, var, holm
from normallik import shapiro, pct, pct7  # Royston + HAVERAGE, yan etkisiz ortak modul
ESIK_N = 10  # grup basina n bu degerin altindaysa normallige bakilmadan nonparametrik test (karsilastirma.py ile ayni)

arg = sys.argv[1:]
# Varsayilan: tablo SPSS degerlerinden; --dogrula: Python ile bagimsiz yeniden hesaplanip karsilastirilir.
DOGRULA = '--dogrula' in arg
arg = [x for x in arg if x != '--dogrula']
def secenek(ad):
    if ad in arg:
        i = arg.index(ad)
        if i + 1 >= len(arg) or arg[i + 1].startswith('--'):
            print('DURDURULDU: %s icin deger verilmedi (bos liste icin %s "" yazin)' % (ad, ad)); sys.exit(2)
        d = arg[i + 1]; del arg[i:i + 2]
        return [x.strip() for x in d.split(',') if x.strip()]
    return None
SAY, KAT = secenek('--say'), secenek('--kat')
if len(arg) < 3:
    print('DURDURULDU: ' + 'Kullanim: cok_grup.py veri.sav cikti_klasoru grup [--say ..] [--kat ..]'); sys.exit(2)
SAV, OUT = [os.path.abspath(x) for x in arg[:2]]; G = arg[2]
os.makedirs(OUT, exist_ok=True)
JAMOVI = motor.jamovi_mi(SAV)

if not JAMOVI:
    locale.setlocale(locale.LC_ALL, 'English_United States.1252')
    import spss
    spss.Submit("SET LOCALE='English_United States.1252'.")
    spss.SetOutput('OFF')
    spss.Submit("SET OLANG=ENGLISH DECIMAL=DOT.\nGET FILE='%s'." % SAV.replace(os.sep, '/'))

    # ---------------- degiskenler ----------------
    IDX = {spss.GetVariableName(i): i for i in range(spss.GetVariableCount())}
    if G not in IDX: print('DURDURULDU: ' + 'grup degiskeni bulunamadi: ' + G); sys.exit(2)
    if SAY is None or KAT is None:
        os_, ok_ = [], []
        for ad, i in IDX.items():
            if ad == G or ad.lower() in ('id', 'no', 'sira', 'hasta_no', 'protokol'): continue
            sv = spss.GetVariableMeasurementLevel(i); tip = spss.GetVariableType(i)
            if tip == 0 and sv == 'scale': os_.append(ad)
            elif sv in ('nominal', 'ordinal'): ok_.append(ad)
        SAY = os_ if SAY is None else SAY
        KAT = ok_ if KAT is None else KAT
    eks = [v for v in SAY + KAT if v not in IDX]
    if eks: print('DURDURULDU: ' + 'veri dosyasinda bulunmayan degisken(ler): ' + ', '.join(eks)); sys.exit(2)
    SAY = [v for v in SAY if v != G]; KAT = [v for v in KAT if v != G]
    # Betik sayi kodlu degisken bekler; metin (string) degisken eski/baska yolla uretilmis temiz.sav demektir.
    METIN = [v for v in [G] + SAY + KAT if spss.GetVariableType(IDX[v]) != 0]
    if METIN:
        print('DURDURULDU: metin (string) olarak kayitli degisken(ler): %s. Betik sayi kodlu degisken bekler; temiz.sav eski bir '
              'surumle uretilmis olabilir. /biyoistatistik:veri-temizle yeniden calistirilmali.' % ', '.join(METIN)); sys.exit(2)
    if not SAY and not KAT: print('DURDURULDU: ' + 'analiz edilecek sayisal/kategorik degisken yok'); sys.exit(2)
    import spv
    SPV = spv.baslat(OUT)

    def eksik_fn(i):
        try: m = spss.GetVarMissingValues(i)
        except Exception: return lambda x: False
        t = m[0]
        if t in (-2, -3):
            lo, hi = m[1], m[2]; ayrik = [m[3]] if t == -3 else []
            return lambda x: x is not None and not isinstance(x, str) and (lo <= x <= hi or x in ayrik)
        if t > 0:
            vals = [x for x in m[1:1 + t]]
            return lambda x: x in vals
        return lambda x: False

    def temiz(x):
        if isinstance(x, bytes): x = x.decode('utf-8', 'replace')
        if isinstance(x, str):
            x = x.strip(); return x if x else None
        return x

    TUM = [G] + SAY + KAT
    cur = spss.Cursor([IDX[v] for v in TUM]); SATIR = cur.fetchall(); cur.close()
    VERI = {}
    for j, v in enumerate(TUM):
        f = eksik_fn(IDX[v]); VERI[v] = []
        for r in SATIR:
            x = temiz(r[j]); VERI[v].append(None if (x is None or f(x)) else x)
    N = len(SATIR)

    def deger_etiketleri(ad):
        try:
            spss.StartDataStep(); ds = spss.Dataset(); d = dict(ds.varlist[ad].valueLabels.data); spss.EndDataStep()
            return d
        except Exception:
            try: spss.EndDataStep()
            except Exception: pass
            return {}
    def etiket_v(ad, kod, LAB):
        if kod in LAB: return LAB[kod].strip()
        if isinstance(kod, str): return kod
        f = spss.GetVariableFormat(IDX[ad]); dec = int(re.sub(r'\D', '', f.split('.')[1]) or 0) if '.' in f else 0
        return '%.*f' % (dec, kod) if isinstance(kod, float) else str(kod)
    GLAB = deger_etiketleri(G)
    # kategorik degiskenlerin deger etiketleri bastan bir kez okunur (analiz komutlarindan sonra veri adimi acilmaz)
    KLAB = {v: {(k.strip() if isinstance(k, str) else k): l for k, l in deger_etiketleri(v).items()} for v in KAT}
    def etiket(kod): return etiket_v(G, kod, GLAB)

else:
    try:
        KOL, META = motor.veri_oku(SAV)
    except motor.MotorHatasi as e:
        print('DURDURULDU: ' + str(e)); sys.exit(2)
    TIP = {x['ad']: x.get('tip') for x in META.get('degiskenler', [])}
    if G not in KOL: print('DURDURULDU: ' + 'grup degiskeni bulunamadi: ' + G); sys.exit(2)
    if SAY is None or KAT is None:
        os_ = [a_ for a_ in KOL if a_ != G and TIP.get(a_) == 'sayisal']
        ok_ = [a_ for a_ in KOL if a_ != G and TIP.get(a_) == 'kategorik']
        SAY = os_ if SAY is None else SAY
        KAT = ok_ if KAT is None else KAT
    eks = [v for v in SAY + KAT if v not in KOL]
    if eks: print('DURDURULDU: ' + 'veri dosyasinda bulunmayan degisken(ler): ' + ', '.join(eks)); sys.exit(2)
    SAY = [v for v in SAY if v != G]; KAT = [v for v in KAT if v != G]
    METIN = [v for v in [G] + SAY + KAT if TIP.get(v) not in ('sayisal', 'kategorik')]
    if METIN:
        print('DURDURULDU: sayi kodlu olmayan (tarih/kimlik/metin) degisken(ler): %s. Betik sayi kodlu degisken bekler.' % ', '.join(METIN)); sys.exit(2)
    if not SAY and not KAT: print('DURDURULDU: ' + 'analiz edilecek sayisal/kategorik degisken yok'); sys.exit(2)
    TUM = [G] + SAY + KAT
    VERI = {v: list(KOL[v]) for v in TUM}
    N = len(VERI[G])
    ETJ = motor.etiketler(META)
    def etiket_v(ad, kod, LAB):
        if kod in LAB: return LAB[kod].strip()
        return '%g' % kod
    GLAB = ETJ.get(G, {})
    KLAB = {v: ETJ.get(v, {}) for v in KAT}
    def etiket(kod): return etiket_v(G, kod, GLAB)
    try:
        JC, _ = motor.r_calistir('cok', {'veri': SAV, 'meta': os.path.join(os.path.dirname(SAV), motor.META), 'grup': G,
                                         'sayisal': SAY, 'kategorik': KAT}, os.path.join(OUT, '_motor'), 'cok')
    except motor.MotorHatasi as e:
        print('DURDURULDU: ' + str(e)); sys.exit(2)
    print('motor: jamovi %s (jmv %s, R %s)' % (motor.surum().get('jamovi'), JC['motor']['jmv'], JC['motor']['R']))

# jamovi degeri ile Python degeri karsilastirilir; ikisi de yoksa (or. n<3'te Shapiro-Wilk) uyumlu sayilir.
def jsay(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)): return None
    return None if math.isnan(x) or math.isinf(x) else float(x)
def jk(deg, ad, py, sp, tol=1e-6, mutlak=False, zorunlu=True):
    sp = jsay(sp)
    if isinstance(py, float) and math.isnan(py): py = None
    if sp is None and py is None: durum, fark = 'OK', None
    elif sp is None: durum, fark = ('EKSIK' if zorunlu else 'ATLANDI'), None
    elif py is None: durum, fark = 'PY_YOK', None
    else:
        a, b = (abs(py), abs(sp)) if mutlak else (py, sp)
        fark = abs(a - b); durum = 'OK' if fark <= tol * max(1.0, abs(b)) else 'FARK'
    if DOGRULA or durum == 'EKSIK': KAYIT.append({'degisken': deg, 'kontrol': ad, 'py': py, 'jamovi': sp, 'fark': fark, 'durum': durum})
    if sp is None: return py
    return math.copysign(sp, py) if (mutlak and py is not None) else sp  # dogrulama gecerse tabloya jamovi degeri

def jmv_sayisal(v, kodlar, gr, lab, a, w, lm, lmd, tk, gh, kw, dn):
    J = JC['sayisal'].get(v) or {}
    if not J:
        print('DURDURULDU: jamovi %s degiskeninde sonuc vermedi' % v); sys.exit(2)
    for ad_, h_ in (J.get('hatalar') or {}).items():
        NOTLAR.append('%s jamovi %s calismadi: %s' % (v, ad_, h_))  # eksik kalan deger Python'da varsa asagida EKSIK olur
    kd = ['%g' % c for c in kodlar]
    if J.get('duzeyler') != kd:
        print('DURDURULDU: jamovi grup duzeyleri (%s) Python ile ayni degil (%s)' % (J.get('duzeyler'), kd)); sys.exit(2)
    T = J.get('tanim') or {}
    def t(an, i): return T.get('%s[%s%d]' % (v, an, i + 1))
    ORT, SSL, sw, GS = [], [], [], {}
    for i, g in enumerate(gr):
        sg = sorted(g)
        jk(v, 'N[%s]' % lab[i], len(g), t('n', i))
        ORT.append(jk(v, 'Ort[%s]' % lab[i], ort(g), t('mean', i)))
        SSL.append(jk(v, 'SS[%s]' % lab[i], math.sqrt(var(g)) if len(g) > 1 else None, t('sd', i)))
        r_ = shapiro(g)
        swp = jk(v, 'SW p[%s]' % lab[i], r_ and r_[1], t('sw', i), tol=5e-3)
        jk(v, 'SW W[%s]' % lab[i], r_ and r_[0], t('sww', i), tol=1e-4)
        sw.append(swp)
        med = jk(v, 'Medyan[%s]' % lab[i], pct7(sg, .5), t('median', i))
        mn = jk(v, 'Min[%s]' % lab[i], sg[0], t('min', i)); mx = jk(v, 'Maks[%s]' % lab[i], sg[-1], t('max', i))
        q1 = jk(v, 'P25[%s]' % lab[i], pct7(sg, .25), t('perc1', i)); q3 = jk(v, 'P75[%s]' % lab[i], pct7(sg, .75), t('perc3', i))
        if len(g) < 3: q1 = q3 = None  # SPSS HAVERAGE ile ayni gosterim: n<3 grupta ceyreklik yok, tablo medyan (min-maks) verir
        GS[kodlar[i]] = {'n': len(g), 'ort': ORT[i], 'ss': SSL[i], 'med': med, 'q1': q1, 'q3': q3, 'min': mn, 'max': mx}
    # ANOVA ailesi (Levene, F, eta2, Welch, Tukey, G-H) yalnizca tum gruplarda n>=ESIK_N iken tabloya girer; daha kucuk grupta tablo
    # Kruskal-Wallis kullanir ve jamovi bu degerleri vermeyebilir (n=1 grupta anovaOneW calismaz, n=2'de G-H p yok): zorunlu degil
    zor = min(len(g) for g in gr) >= ESIK_N
    L_, A_, E_, W_ = J.get('levene') or {}, J.get('anova') or {}, J.get('es') or {}, J.get('welch') or {}
    lm['F'] = jk(v, 'Levene ortalama F', lm['F'], L_.get('F'), zorunlu=zor); lm['p'] = jk(v, 'Levene ortalama p', lm['p'], L_.get('p'), zorunlu=zor)
    LM_ = J.get('levene_med') or {}
    lmd['F'] = jk(v, 'Levene medyan F', lmd['F'], LM_.get('F'), zorunlu=zor); lmd['p'] = jk(v, 'Levene medyan p', lmd['p'], LM_.get('p'), zorunlu=zor)
    a['F'] = jk(v, 'F', a['F'], A_.get('F[fisher]'), zorunlu=zor); a['p'] = jk(v, 'ANOVA p', a['p'], A_.get('p[fisher]'), zorunlu=zor)
    a['ssb'] = jk(v, 'KT arasi', a['ssb'], E_.get('ss'), zorunlu=zor)
    a['eta2'] = jk(v, 'eta2', a['eta2'], E_.get('etaSq'), zorunlu=zor); a['omega2'] = jk(v, 'omega2', a['omega2'], E_.get('omegaSq'), zorunlu=zor)
    for k_, an in (('F', 'F[welch]'), ('df2', 'df2[welch]'), ('p', 'p[welch]')):
        x_ = jk(v, 'Welch ' + k_, w and w[k_], W_.get(an), zorunlu=zor)
        if w is not None: w[k_] = x_
    for etk, R, JR in (('Tukey HSD', tk, J.get('tukey') or {}), ('Games-Howell', gh, J.get('gh') or {})):
        for (i, j), d_ in R.items():
            c_ = JR.get('%s %s' % (kd[i], kd[j])) or {}
            cift = '%s-%s' % (lab[i], lab[j])
            d_['fark'] = jk(v, '%s %s fark' % (etk, cift), d_['fark'], c_.get('md'), zorunlu=zor)
            d_['p'] = jk(v, '%s %s p' % (etk, cift), d_['p'], c_.get('p'), tol=1e-4, zorunlu=zor)
    K_ = J.get('kw') or {}
    kw['H'] = jk(v, 'K-W H', kw['H'], K_.get('chiSq')); kw['p'] = jk(v, 'K-W p', kw['p'], K_.get('p'))
    eps2_h = jk(v, 'K-W eps2 = H/(n-1)', kw['eps2'], K_.get('es'))
    DJ = {(x_['p1'], x_['p2']): x_ for x_ in J.get('dunn') or []}
    for (i, j), d_ in dn.items():
        c_ = DJ.get((kd[i], kd[j])) or {}
        cift = '%s-%s' % (lab[i], lab[j])
        d_['z'] = jk(v, 'Dunn %s z' % cift, d_['z'], c_.get('z'), mutlak=True)
        d_['p'] = jk(v, 'Dunn %s p' % cift, d_['p'], c_.get('p'))
        d_['p_adj'] = jk(v, 'Dunn %s Bonferroni p' % cift, d_['p_adj'], c_.get('padj'))
    return ORT, SSL, sw, GS, eps2_h

# ---------------- OXML ----------------
NS = '{http://www.ibm.com/software/analytics/spss/xml/oms}'
def oku(f):
    H = []
    def gez(el, st, yol):
        t = el.tag.replace(NS, '')
        if t == 'pivotTable': st = el.get('subType')
        if t in ('dimension', 'category', 'group'): yol = yol + [(el.get('text') or '').strip()]
        if t == 'cell':
            if st and st != 'Notes' and el.get('number') is not None:
                try: H.append((st, yol, float(el.get('number'))))
                except ValueError: pass
            return
        for ch in el: gez(ch, st, yol)
    gez(ET.parse(f).getroot(), None, [])
    return H

def calistir(ad, komut):
    f = os.path.join(OUT, re.sub(r'\W', '_', ad) + '.xml').replace(os.sep, '/')
    try:
        spss.Submit(["OMS /SELECT ALL /DESTINATION FORMAT=OXML OUTFILE='%s' /TAG='c'." % f, komut, "OMSEND TAG=['c']."])
    except Exception as e:
        try: spss.Submit("OMSEND TAG=['c'].")
        except Exception: pass
        return [], str(e)
    try: return oku(f), None
    except Exception as e: return [], 'OXML okunamadi: %s' % e

# parca sonu '*' ise onek eslesmesi, degilse tam esitlik; sirali=True ise parcalar yolda bu sirayla gecmeli
def esles(p, e): return e.startswith(p[:-1]) if p.endswith('*') else e == p
def bul(H, st, parcalar, sirali=False):
    for s, yol, x in H:
        if s != st: continue
        k, tamam = 0, True
        for p in parcalar:
            j = next((i for i in range((k if sirali else 0), len(yol)) if esles(p, yol[i])), None)
            if j is None: tamam = False; break
            k = j + 1
        if tamam: return x
    return None

KAYIT = []
YEDEK = []  # varsayilan kipte SPSS ciktisinda bulunamayip Python'dan alinan degerler
# Dondurulen deger tabloda kullanilir: varsayilan kipte SPSS degeri (yoksa Python), --dogrula kipinde Python degeri.
def kontrol(deg, ad, py, H, st, parcalar, sirali=False, tol=1e-6, mutlak=False, zorunlu=True, alternatif=None):
    sp = bul(H, st, parcalar, sirali)
    if sp is None and alternatif: sp = bul(H, st, alternatif, sirali)
    if not DOGRULA:
        if sp is None:
            if py is not None and zorunlu: YEDEK.append('%s %s' % (deg, ad))
            return py
        # mutlak: isaret SPSS'te etiket sirasina bagli; Python'un yonu korunur
        return math.copysign(abs(sp), py) if (mutlak and py is not None) else sp
    if sp is None: durum, fark = ('EKSIK' if zorunlu else 'ATLANDI'), None
    elif py is None or (isinstance(py, float) and math.isnan(py)): durum, fark = 'PY_YOK', None
    else:
        a, b = (abs(py), abs(sp)) if mutlak else (py, sp)
        fark = abs(a - b); durum = 'OK' if fark <= tol * max(1.0, abs(b)) else 'FARK'
    KAYIT.append({'degisken': deg, 'kontrol': ad, 'py': py, 'spss': sp, 'fark': fark, 'durum': durum})
    return py if sp is None else sp  # dogrulama gecerse tabloya SPSS degeri

# SPSS'in bos biraktigi hucre (or. n kucukken HAVERAGE ceyreklik): Python da None vermeli; ikisi de bossa OK.
# tablo_var=False: SPSS tabloyu hic uretmedi -> EKSIK
def kontrol_bos(deg, ad, py, H, st, parcalar, tablo_var, tol=1e-6):
    sp = bul(H, st, parcalar)
    if not DOGRULA:
        if tablo_var: return sp
        if py is not None: YEDEK.append('%s %s' % (deg, ad))
        return py
    if not tablo_var: durum, fark = 'EKSIK', None
    elif sp is None and py is None: durum, fark = 'OK', None
    elif sp is None or py is None: durum, fark = 'FARK', None
    else:
        fark = abs(py - sp); durum = 'OK' if fark <= tol * max(1.0, abs(sp)) else 'FARK'
    KAYIT.append({'degisken': deg, 'kontrol': ad, 'py': py, 'spss': sp, 'fark': fark, 'durum': durum})
    return py if sp is None else sp  # dogrulama gecerse tabloya SPSS degeri

# SPSS degeri dogrudan verilir (SPSS ciktisindan turetilen olcutler icin)
def kontrol_d(deg, ad, py, sp, tol=1e-6):
    if not DOGRULA:
        if sp is None and py is not None: YEDEK.append('%s %s' % (deg, ad))
        return py if sp is None else sp
    if sp is None: durum, fark = 'EKSIK', None
    elif py is None: durum, fark = 'PY_YOK', None
    else:
        fark = abs(py - sp); durum = 'OK' if fark <= tol * max(1.0, abs(sp)) else 'FARK'
    KAYIT.append({'degisken': deg, 'kontrol': ad, 'py': py, 'spss': sp, 'fark': fark, 'durum': durum})
    return py if sp is None else sp  # dogrulama gecerse tabloya SPSS degeri

def fp(p):
    if p is None: return '-'
    return '<0.001' if p < 0.001 else '%.3f' % p
def fpt(p): return '–' if p is None else ('<0.001' if p < 0.001 else '%.3f' % p)
def fpn(p): return 'p<0.001' if p < 0.001 else 'p=%.3f' % p
UST = str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹')
def ustsimge(i): return str(i).translate(UST)

# ---------------- sayisal ----------------
SAY_TABLO, KAT_TABLO, NOTLAR = [], [], []
YAYIN_SAY, YAYIN_KAT = [], []
def sayisal(v):
    gecerli = [i for i in range(N) if VERI[G][i] is not None and VERI[v][i] is not None and not isinstance(VERI[v][i], str)]
    kodlar = sorted(set(VERI[G][i] for i in gecerli))
    gr = [[VERI[v][i] for i in gecerli if VERI[G][i] == c] for c in kodlar]
    lab = [etiket(c) for c in kodlar]
    if len(gr) < 3: NOTLAR.append('%s: %d grup, atlandi' % (v, len(gr))); return
    if any(len(g) < 2 for g in gr): NOTLAR.append('%s: n<2 olan grup var (%s)' % (v, [len(g) for g in gr]))
    a = anova(gr); w = welch(gr); bf = brown_forsythe(gr)
    lm = levene(gr, 'ort'); lmd = levene(gr, 'med')
    tk = tukey(gr); gh = games_howell(gr); kw = kruskal(gr); dn = dunn(gr)
    eps2 = (a['ssb'] - a['df1'] * a['msw']) / a['sst'] if a['sst'] > 0 else None
    if JAMOVI:
        ORT, SSL, sw, GS, eps2_h = jmv_sayisal(v, kodlar, gr, lab, a, w, lm, lmd, tk, gh, kw, dn)
    else:
        H1, e1 = calistir(v + '_oneway', 'ONEWAY %s BY %s /ES=OVERALL /STATISTICS DESCRIPTIVES HOMOGENEITY BROWNFORSYTHE WELCH '
                          '/MISSING ANALYSIS /CRITERIA=CILEVEL(0.95) /POSTHOC=TUKEY GH ALPHA(0.05).' % (v, G))
        tamsayi = all(float(c).is_integer() for c in kodlar)
        H2, e2 = calistir(v + '_kw', 'NPAR TESTS /K-W=%s BY %s(%d %d) /MISSING ANALYSIS.' % (v, G, int(min(kodlar)), int(max(kodlar)))) if tamsayi else ([], 'grup kodlari tamsayi degil')
        H3, e3 = calistir(v + '_nptests', 'NPTESTS /INDEPENDENT TEST (%s) GROUP (%s) KRUSKAL_WALLIS(COMPARE=PAIRWISE) '
                          '/MISSING SCOPE=ANALYSIS USERMISSING=EXCLUDE /CRITERIA ALPHA=0.999 CILEVEL=95.' % (v, G))
        # ALPHA=0.999: SPSS ikili Dunn tablosunu yalnizca genel test 'anlamli' ise basar; karsilastirilan
        # sayilar (istatistik, SE, z, p, Adj. p) alfadan bagimsizdir, boylece tablo hemen her zaman uretilir.
        H4, e4 = calistir(v + '_examine', 'EXAMINE VARIABLES=%s BY %s /PLOT NPPLOT /STATISTICS DESCRIPTIVES '
                          '/PERCENTILES(25,50,75) HAVERAGE /MISSING PAIRWISE /NOTOTAL.' % (v, G))
        for ad, e in (('ONEWAY', e1), ('NPAR K-W', e2), ('NPTESTS', e3), ('EXAMINE', e4)):
            if e: NOTLAR.append('%s %s HATA: %s' % (v, ad, e))
        # betimsel
        ORT, SSL = [], []
        for i, g in enumerate(gr):
            kontrol(v, 'N[%s]' % lab[i], len(g), H1, 'Descriptives', [lab[i], 'N'])
            ORT.append(kontrol(v, 'Ort[%s]' % lab[i], ort(g), H1, 'Descriptives', [lab[i], 'Mean']))
            SSL.append(kontrol(v, 'SS[%s]' % lab[i], math.sqrt(var(g)) if len(g) > 1 else None, H1, 'Descriptives', [lab[i], 'Std. Deviation']))
        # Levene
        for etk, L in (('Based on Mean', lm), ('Based on Median', lmd)):
            L['F'] = kontrol(v, 'Levene %s F' % etk, L['F'], H1, 'Test of Homogeneity of Variance', [etk, 'Levene Statistic'])
            L['p'] = kontrol(v, 'Levene %s p' % etk, L['p'], H1, 'Test of Homogeneity of Variance', [etk, 'Sig.'])
        # ANOVA
        a['ssb'] = kontrol(v, 'KT arasi', a['ssb'], H1, 'ANOVA', ['Between Groups', 'Sum of Squares'])
        a['ssw'] = kontrol(v, 'KT ici', a['ssw'], H1, 'ANOVA', ['Within Groups', 'Sum of Squares'])
        a['F'] = kontrol(v, 'F', a['F'], H1, 'ANOVA', ['Between Groups', 'F'])
        a['p'] = kontrol(v, 'ANOVA p', a['p'], H1, 'ANOVA', ['Between Groups', 'Sig.'])
        a['eta2'] = kontrol(v, 'eta2', a['eta2'], H1, 'ANOVA Effect Sizes', ['Eta-squared', 'Point Estimate'])
        eps2 = kontrol(v, 'epsilon2', eps2, H1, 'ANOVA Effect Sizes', ['Epsilon-squared', 'Point Estimate'])
        a['omega2'] = kontrol(v, 'omega2', a['omega2'], H1, 'ANOVA Effect Sizes', ['Omega-squared Fixed-effect', 'Point Estimate'])
        # Welch / Brown-Forsythe
        for etk, R in (('Welch', w), ('Brown-Forsythe', bf)):
            for k_, ust in (('F', 'Statistic'), ('df2', 'df2'), ('p', 'Sig.')):
                x_ = kontrol(v, etk + ' ' + k_, R and R[k_], H1, 'Robust Tests of Equality of Means', [etk, ust])
                if R is not None: R[k_] = x_
        # Tukey / Games-Howell (I-J sirasi korunur)
        for etk, R in (('Tukey HSD', tk), ('Games-Howell', gh)):
            for (i, j), d in R.items():
                cift = '%s-%s' % (lab[i], lab[j])
                for k_, ust, tol in (('fark', 'Mean Difference (I-J)', 1e-6), ('se', 'Std. Error', 1e-6), ('p', 'Sig.', 1e-4),
                                     ('alt', 'Lower Bound', 1e-4), ('ust', 'Upper Bound', 1e-4)):
                    d[k_] = kontrol(v, '%s %s %s' % (etk, cift, ust), d[k_], H1, 'Multiple Comparisons', [etk, lab[i], lab[j], ust], sirali=True, tol=tol)
        # Kruskal-Wallis
        for i in range(len(gr)):
            kw['ort_sira'][i] = kontrol(v, 'Ort sira[%s]' % lab[i], kw['ort_sira'][i], H2, 'Kruskal Wallis Ranks', [lab[i], 'Mean Rank'])
        kw['H'] = kontrol(v, 'K-W H', kw['H'], H2, 'Kruskal Wallis Test Statistics', ['Kruskal-Wallis H'])
        kw['p'] = kontrol(v, 'K-W p', kw['p'], H2, 'Kruskal Wallis Test Statistics', ['Asymp. Sig.'])
        kontrol(v, 'NPTESTS H', kw['H'], H3, 'Independent-Samples Kruskal-Wallis Test Summary', ['Test Statistic'])
        # Dunn: SPSS ciftleri yalnizca genel test anlamliysa gosterir; etiket sirasi ortalama siraya gore degisir
        zor = kw['p'] < 0.999
        for (i, j), d in dn.items():
            c1, c2 = '%s-%s' % (lab[i], lab[j]), '%s-%s' % (lab[j], lab[i])
            for k_, ust, mt in (('stat', 'Test Statistic', True), ('se', 'Std. Error', False), ('z', 'Std. Test Statistic', True),
                                ('p', 'Sig.', False), ('p_adj', 'Adj. Sig.', False)):
                d[k_] = kontrol(v, 'Dunn %s %s' % (c1, ust), d[k_], H3, 'Pairwise Comparisons Table', [c1, ust], mutlak=mt, zorunlu=zor, alternatif=[c2, ust])
        # Shapiro-Wilk (Royston) ve medyan/C1/C3/min/maks (HAVERAGE): Python'da hesaplanir, SPSS EXAMINE ile dogrulanir.
        # Percentiles tablosunda 'Weighted Average' satiri yolda ZORUNLU: yoksa bos hucrede Tukey's Hinges degerine kayar.
        WA = 'Weighted Average*'
        yz_var = any(s_ == 'Percentiles' and any(esles(WA, y_) for y_ in yol) for s_, yol, _ in H4)
        sw, GS = [], {}
        for i, g in enumerate(gr):
            sg = sorted(g); r_ = shapiro(g)
            if r_ is not None:
                r_ = (kontrol(v, 'SW W[%s]' % lab[i], r_[0], H4, 'Tests of Normality', [lab[i], 'Shapiro-Wilk', 'Statistic'], tol=1e-4),
                      kontrol(v, 'SW p[%s]' % lab[i], r_[1], H4, 'Tests of Normality', [lab[i], 'Shapiro-Wilk', 'Sig.'], tol=5e-3))
            sw.append(r_[1] if r_ is not None else None)
            med = pct(sg, .5) if len(sg) > 1 else sg[0]
            q1, q3 = pct(sg, .25), pct(sg, .75)
            med = kontrol(v, 'Medyan[%s]' % lab[i], med, H4, 'Descriptives', [lab[i], 'Median', 'Statistic'])
            mn = kontrol(v, 'Min[%s]' % lab[i], sg[0], H4, 'Descriptives', [lab[i], 'Minimum', 'Statistic'])
            mx = kontrol(v, 'Maks[%s]' % lab[i], sg[-1], H4, 'Descriptives', [lab[i], 'Maximum', 'Statistic'])
            pq = {}
            for yz, py_ in (('25', q1), ('50', pct(sg, .5)), ('75', q3)):
                pq[yz] = kontrol_bos(v, 'P%s[%s]' % (yz, lab[i]), py_, H4, 'Percentiles', [WA, lab[i], yz], yz_var)
            q1, q3 = pq['25'], pq['75']
            GS[kodlar[i]] = {'n': len(g), 'ort': ORT[i], 'ss': SSL[i],
                             'med': med, 'q1': q1, 'q3': q3, 'min': mn, 'max': mx}
    # yayin tablosu icin sabit test secimi (iki grup betigiyle ayni mantik, k>=3'e uyarlanmis)
    # Grup basina n<ESIK_N: Shapiro-Wilk'in gucu cok dusuk oldugundan normallige bakilmadan Kruskal-Wallis
    kucuk_n = min(len(g) for g in gr) < ESIK_N
    n_ok = not kucuk_n and all(p is not None and p >= 0.05 for p in sw)
    nt = sum(len(g) for g in gr)
    # Kruskal-Wallis epsilon-kare = H/(n-1) (Tomczak ve Tomczak 2014); SPSS NPTESTS H degerinden de turetilip karsilastirilir
    if not JAMOVI:
        eps2_h = kw['H'] / (nt - 1) if nt > 1 else None
        hs = bul(H3, 'Independent-Samples Kruskal-Wallis Test Summary', ['Test Statistic'])
        eps2_h = kontrol_d(v, 'K-W eps2 = H/(n-1)', eps2_h, hs / (nt - 1) if (hs is not None and nt > 1) else None)
    swm = 'Shapiro-Wilk ' + ', '.join('%s %s' % (lab[i], fpn(p)) if p is not None else '%s (n=%d) hesaplanamadı' % (lab[i], len(gr[i]))
                                     for i, p in enumerate(sw))
    if n_ok:
        if lm['p'] >= 0.05: test, p_, ph_ad, phR, pk = 'Tek yönlü ANOVA', a['p'], 'Tukey HSD', tk, 'p'
        else: test, p_, ph_ad, phR, pk = 'Welch ANOVA', w and w['p'], 'Games-Howell', gh, 'p'
        eb = ('η²=%.3f' % a['eta2']) if a['eta2'] is not None else ''
        gk = '%s → normallikten anlamlı sapma yok; Levene %s → varyanslar %s → %s; ikili karşılaştırmalar %s' % (
            swm, fpn(lm['p']), 'homojen' if lm['p'] >= 0.05 else 'homojen değil', test, ph_ad)
    else:
        test, p_, ph_ad, phR, pk = 'Kruskal-Wallis', kw['p'], 'Dunn (Bonferroni)', dn, 'p_adj'
        eb = ('ε²=%.3f' % eps2_h) if eps2_h is not None else ''
        if kucuk_n:
            gk = ('grup büyüklüğü ' + ', '.join('%s n=%d' % (lab[i], len(gr[i])) for i in range(len(gr)))
                  + '; en az bir grupta n<%d → normallik testine bakılmadan Kruskal-Wallis (bilgi için: %s); ikili karşılaştırmalar Dunn (Bonferroni düzeltmeli)' % (ESIK_N, swm))
        else:
            gk = swm + (' → en az bir grupta normal dağılım varsayılamadı' if any(p is not None and p < 0.05 for p in sw)
                        else ' → normallik değerlendirilemedi') + ' → Kruskal-Wallis; ikili karşılaştırmalar Dunn (Bonferroni düzeltmeli)'
    if p_ is not None and p_ < 0.05:
        ikili = ', '.join('%s–%s' % (lab[i], lab[j]) for (i, j), d in phR.items() if d[pk] is not None and d[pk] < 0.05) or 'yok'
    else:
        ikili = '–'
    YAYIN_SAY.append({'degisken': v, 'gs': GS, 'sw_p': sw, 'levene_p': lm['p'], 'test': test, 'p': p_,
                      'posthoc': ph_ad, 'ikili': ikili, 'eb': eb, 'gerekce': gk})
    homojen = lm['p'] >= 0.05
    ph = tk if homojen else gh
    k_ok = [r for r in KAYIT if r['degisken'] == v]
    SAY_TABLO.append({
        'degisken': v, 'k': len(gr), 'n': sum(len(g) for g in gr), 'levene_p': lm['p'], 'anova_p': a['p'],
        'welch_p': w and w['p'], 'eta2': a['eta2'], 'kw_p': kw['p'], 'kw_eps2': kw['eps2'],
        'posthoc': ('Tukey' if homojen else 'G-H') + ': ' + (', '.join('%s-%s' % (lab[i], lab[j]) for (i, j), d in ph.items() if d['p'] is not None and d['p'] < 0.05) or '-'),
        'dunn': ', '.join('%s-%s' % (lab[i], lab[j]) for (i, j), d in dn.items() if d['p_adj'] < 0.05) or '-',
        'ok': sum(1 for r in k_ok if r['durum'] == 'OK'), 'toplam': sum(1 for r in k_ok if r['durum'] != 'ATLANDI')})

# ---------------- kategorik ----------------
def kategorik(v):
    gecerli = [i for i in range(N) if VERI[G][i] is not None and VERI[v][i] is not None]
    sir = lambda x: (str(type(x)), x)
    sat = sorted(set(VERI[v][i] for i in gecerli), key=sir); kodlar = sorted(set(VERI[G][i] for i in gecerli))
    if len(sat) < 2 or len(sat) > 10 or len(kodlar) < 3:
        NOTLAR.append('%s: %d duzey x %d grup, atlandi' % (v, len(sat), len(kodlar))); return
    tab = [[sum(1 for i in gecerli if VERI[v][i] == s and VERI[G][i] == c) for c in kodlar] for s in sat]
    r = rxc(tab)
    r['ffh'] = ffh_rxc(tab)
    if JAMOVI:
        JK = JC['kategorik'].get(v) or {}
        if 'hata' in JK or not JK:
            print('DURDURULDU: jamovi %s degiskeninde calismadi: %s' % (v, JK.get('hata', 'sonuc yok'))); sys.exit(2)
        C_, M_ = JK['chi'], JK['nom']
        r['chi2'] = jk(v, 'Pearson ki2', r['chi2'], C_.get('value[chiSq]')); r['df'] = jk(v, 'Pearson df', r['df'], C_.get('df[chiSq]'))
        r['p'] = jk(v, 'Pearson p', r['p'], C_.get('p[chiSq]'))
        r['lr'] = jk(v, 'LR ki2', r['lr'], C_.get('value[likeRat]')); r['lr_p'] = jk(v, 'LR p', r['lr_p'], C_.get('p[likeRat]'))
        r['cramer_v'] = jk(v, 'Cramer V', r['cramer_v'], M_.get('v[cra]'))
        if r['ffh'] is not None:  # Python is limitini astiysa kesin test dogrulanamaz: kullanilmaz
            r['ffh'] = jk(v, 'FFH p', r['ffh'], None if JK.get('fisher_hata') else C_.get('p[fisher]'))
    else:
        H, e = calistir(v + '_ct', 'CROSSTABS /TABLES=%s BY %s /FORMAT=AVALUE TABLES /STATISTICS=CHISQ PHI /CELLS=COUNT /COUNT ROUND CELL /METHOD=EXACT TIMER(60).' % (v, G))
        if e: NOTLAR.append('%s CROSSTABS HATA: %s' % (v, e))
        r['chi2'] = kontrol(v, 'Pearson ki2', r['chi2'], H, 'Chi Square Tests', ['Pearson Chi-Square', 'Value'])
        r['df'] = kontrol(v, 'Pearson df', r['df'], H, 'Chi Square Tests', ['Pearson Chi-Square', 'df'])
        r['p'] = kontrol(v, 'Pearson p', r['p'], H, 'Chi Square Tests', ['Pearson Chi-Square', 'Asymp*'])
        r['lr'] = kontrol(v, 'LR ki2', r['lr'], H, 'Chi Square Tests', ['Likelihood Ratio', 'Value'])
        r['lr_p'] = kontrol(v, 'LR p', r['lr_p'], H, 'Chi Square Tests', ['Likelihood Ratio', 'Asymp*'])
        r['cramer_v'] = kontrol(v, 'Cramer V', r['cramer_v'], H, 'Symmetric Measures', ['Cramer*', 'Value'])
        # Fisher-Freeman-Halton (R x C kesin test); Python is limitini asarsa zorunlu degil
        r['ffh'] = kontrol(v, 'FFH p', r['ffh'], H, 'Chi Square Tests', ['Fisher*', 'Exact Sig*'], zorunlu=r['ffh'] is not None)
    r['oneri'] = 'Pearson ki-kare' if (r['e5_oran'] <= 0.2 and r['emin'] >= 1) else (
        'Fisher-Freeman-Halton' if r['ffh'] is not None else 'kategori birlestirin')
    # yayin tablosu: test secimi (iki grup betigiyle ayni kural) ve gerekce
    em = 'en küçük beklenen değer %.2f' % r['emin']
    b = "%d×%d tablo, %s, beklenen değeri 5'ten küçük hücre oranı %%%.0f" % (len(sat), len(kodlar), em, 100 * r['e5_oran'])
    if r['oneri'].startswith('Pearson'):
        test, p_, gk = 'Pearson ki-kare', r['p'], b + ' → Pearson ki-kare'
    elif r['oneri'].startswith('Fisher'):
        test, p_, gk = 'Fisher-Freeman-Halton kesin testi', r['ffh'], b + ' → ki-kare varsayımları karşılanmadı → Fisher-Freeman-Halton kesin testi'
    else:
        test, p_, gk = 'Ki-kare uygulanamadı', None, b + ' → ki-kare varsayımları karşılanmadı; tablo kesin test için çok büyük olduğundan p verilmedi, kategoriler birleştirilmeli'
    LV = KLAB.get(v, {})
    YAYIN_KAT.append({'degisken': v, 'test': test, 'p': p_, 'v': r['cramer_v'], 'gerekce': gk, 'kodlar': kodlar,
                      'satirlar': [etiket_v(v, s, LV) for s in sat], 'tab': tab})
    k_ok = [x for x in KAYIT if x['degisken'] == v]
    KAT_TABLO.append({'degisken': v, 'boyut': '%dx%d' % (len(sat), len(kodlar)), 'chi2': r['chi2'], 'df': r['df'], 'p': r['p'],
                      'v': r['cramer_v'], 'emin': r['emin'], 'e5': r['e5_oran'], 'ffh': r['ffh'], 'oneri': r['oneri'],
                      'ok': sum(1 for x in k_ok if x['durum'] == 'OK'), 'toplam': sum(1 for x in k_ok if x['durum'] != 'ATLANDI')})

for v in SAY: sayisal(v)
for v in KAT: kategorik(v)

# ---------------- rapor ----------------
print('## grup=%s  N=%d  sayisal=%s  kategorik=%s' % (G, N, SAY, KAT))
for n_ in NOTLAR: print('## NOT', n_)
kotu = [r for r in KAYIT if r['durum'] in ('FARK', 'EKSIK', 'PY_YOK')]
for r in kotu:
    print('## %-6s %-10s %-55s py=%s %s=%s fark=%s' % (r['durum'], r['degisken'], r['kontrol'], r['py'], 'jamovi' if JAMOVI else 'spss',
                                                     r.get('jamovi', r.get('spss')), r['fark']))
print()
if SAY_TABLO:
    print('| Değişken | k | n | Levene p | ANOVA p | Welch p | eta2 | K-W p | eps2 (K-W) | Post-hoc anlamli | Dunn-Bonf. anlamli | SPSS kontrol |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for t in SAY_TABLO:
        print('| %s | %d | %d | %s | %s | %s | %.3f | %s | %.3f | %s | %s | %d/%d |' % (
            t['degisken'], t['k'], t['n'], fp(t['levene_p']), fp(t['anova_p']), fp(t['welch_p']), t['eta2'] or 0,
            fp(t['kw_p']), t['kw_eps2'] or 0, t['posthoc'], t['dunn'], t['ok'], t['toplam']))
    print()
if KAT_TABLO:
    print('| Değişken | Tablo | ki2 | df | p | Cramer V | E min | E<5 orani | FFH p | Oneri | SPSS kontrol |')
    print('|---|---|---|---|---|---|---|---|---|---|---|')
    for t in KAT_TABLO:
        print('| %s | %s | %.3f | %d | %s | %.3f | %.2f | %.0f%% | %s | %s | %d/%d |' % (
            t['degisken'], t['boyut'], t['chi2'], t['df'], fp(t['p']), t['v'] or 0, t['emin'], 100 * t['e5'],
            fp(t['ffh']), t['oneri'], t['ok'], t['toplam']))
    print()
if JAMOVI and any(r['durum'] == 'EKSIK' for r in KAYIT):
    print('DURDURULDU: jamovi ciktisinda beklenen deger(ler) yok (dogrulama uyumsuzlugu degil, motor sorunu): ' +
          '; '.join('%s %s' % (r['degisken'], r['kontrol']) for r in KAYIT if r['durum'] == 'EKSIK')); sys.exit(2)
ok = sum(1 for r in KAYIT if r['durum'] == 'OK'); atl = sum(1 for r in KAYIT if r['durum'] == 'ATLANDI')
if not DOGRULA: print('## OZET: dogrulama kapali (%s degerleri kullanildi; bagimsiz Python kontrolu icin --dogrula)' % ('jamovi' if JAMOVI else 'SPSS')
                      + ('; SPSS ciktisinda bulunamayip Python ile doldurulan: ' + ', '.join(YEDEK) if YEDEK else ''))
if DOGRULA: print('## OZET: %d kontrol, %d OK, %d FARK, %d EKSIK, %d PY_YOK, %d ATLANDI' % (
    len(KAYIT), ok, sum(1 for r in KAYIT if r['durum'] == 'FARK'), sum(1 for r in KAYIT if r['durum'] == 'EKSIK'),
    sum(1 for r in KAYIT if r['durum'] == 'PY_YOK'), atl))

# ---------------- yayin tablosu (tablo.md) ----------------
# karsilastirma.py ile ayni ilke: test sabit kurala gore secilir, NEDEN secildigi dipnotta yazilir;
# tek bir SPSS uyumsuzlugu (FARK/EKSIK/PY_YOK) varsa tablo.md YAZILMAZ.
GKOD = sorted(set(x for x in VERI[G] if x is not None), key=lambda x: (str(type(x)), x))
SUT = [etiket(c) for c in GKOD]
# Tablo duzeni (karsilastirma.py ile ayni): Degisken | gruplar (n baslikta) | Anlamli ikili farklar | Etki buyuklugu | p.
# p yanindaki ust simge harf testi ve gosterim bicimini belirtir; test secim gerekceleri tablonun USTUNE arastirmaciya not olarak yazilir.
# Holm duzeltmesi tabloya yazilmaz; sonuc.json (yayin.holm, p_holm) ve arastirmaciya nota girer.
PH = holm([t['p'] for t in YAYIN_SAY] + [t['p'] for t in YAYIN_KAT])
TUM = YAYIN_SAY + YAYIN_KAT
for t, ph_ in zip(TUM, PH): t['p_holm'] = ph_
NG = [sum(1 for x in VERI[G] if x == c) for c in GKOD]
def hucre(gs, tip):
    # ort: ortalama ± SS; ceyrek: medyan (Ç1–Ç3); minmaks: medyan (min–maks)
    if gs is None: return '–'
    if tip == 'ort':
        if gs['ss'] is None: return '%.2f' % gs['ort']
        return '%.2f ± %.2f' % (gs['ort'], gs['ss'])
    if tip == 'ceyrek': return '%.2f (%.2f–%.2f)' % (gs['med'], gs['q1'], gs['q3'])
    return '%.2f (%.2f–%.2f)' % (gs['med'], gs['min'], gs['max'])
HARF = 'ᵃᵇᶜᵈᵉᶠᵍʰⁱʲ'
GOS = {'ort': 'ortalama ± standart sapma', 'ceyrek': 'medyan (Ç1–Ç3)', 'minmaks': 'medyan (min–maks)', 'kat': 'n (sütun %)'}
IMLER = []  # (test, gosterim) ciftleri, ilk gorulme sirasiyla; her cift kendi harfini alir
def isaret(test, tip):
    if (test, tip) not in IMLER: IMLER.append((test, tip))
    return HARF[IMLER.index((test, tip))]
def test_ad(test):
    if test == 'Pearson ki-kare': return 'Pearson ki-kare testi'
    if test.startswith('Ki-kare uygulanamad'): return 'ki-kare varsayımları karşılanmadığı için p verilmedi (kategoriler birleştirilmeli)'
    if test.startswith('Fisher'): return test
    if test.startswith('Kruskal'): return test + ' (ikili karşılaştırma: Dunn, Bonferroni düzeltmeli)'
    if test.startswith('Welch'): return test + ' (ikili karşılaştırma: Games-Howell)'
    if 'ANOVA' in test: return test + ' (ikili karşılaştırma: Tukey HSD)'
    return test

L = ['| Değişken | %s | Anlamlı ikili farklar | Etki büyüklüğü | p |' % ' | '.join('%s (n=%d)' % (s, n) for s, n in zip(SUT, NG)),
     '|---|' + '---|' * len(SUT) + '---|---|---|']
NOT, MM = [], []
for t in YAYIN_SAY:
    if not t['test'].startswith('Kruskal'): tip = 'ort'
    elif all(g['q1'] is not None and g['q3'] is not None for g in t['gs'].values()): tip = 'ceyrek'
    else: tip = 'minmaks'; MM.append(t['degisken'])
    t['gosterim'] = tip
    NOT.append('%s: %s.' % (t['degisken'], t['gerekce']))
    ns = [t['gs'][c]['n'] if c in t['gs'] else 0 for c in GKOD]
    if ns != NG:
        NOT.append('%s: eksik veri nedeniyle analiz %s gözlemle yapılmıştır.' % (t['degisken'], ', '.join('%s n=%d' % (s, n) for s, n in zip(SUT, ns))))
    t['isaret'] = isaret(t['test'], tip)
    L.append('| %s | %s | %s | %s | %s%s |' % (t['degisken'], ' | '.join(hucre(t['gs'].get(c), tip) for c in GKOD),
             t['ikili'], t['eb'], fpt(t['p']), t['isaret']))
for t in YAYIN_KAT:
    NOT.append('%s: %s.' % (t['degisken'], t['gerekce']))
    t['isaret'] = isaret(t['test'], 'kat')
    L.append('| %s |%s | %s | %s%s |' % (t['degisken'], ' |' * len(SUT), ('V=%.2f' % t['v']) if t['v'] is not None else '',
             fpt(t['p']), t['isaret']))
    top = [sum(s_[j] for s_ in t['tab']) for j in range(len(t['kodlar']))]
    ns = [top[t['kodlar'].index(c)] if c in t['kodlar'] else 0 for c in GKOD]
    if ns != NG:
        NOT.append('%s: eksik veri nedeniyle yüzdeler %s gözlem üzerinden hesaplanmıştır.' % (t['degisken'], ', '.join('%s n=%d' % (s, n) for s, n in zip(SUT, ns))))
    for ad, s_ in zip(t['satirlar'], t['tab']):
        hc = []
        for c in GKOD:
            if c not in t['kodlar']: hc.append('–'); continue
            j = t['kodlar'].index(c)
            hc.append('%d (%.1f%%)' % (s_[j], 100.0 * s_[j] / top[j]) if top[j] else '%d' % s_[j])
        L.append('| &nbsp;&nbsp;%s | %s | | | |' % (ad, ' | '.join(hc)))

# Tablo alti: yalnizca isaretlerin ve kisaltmalarin aciklamasi
ALT = ['%s %s; değerler %s.' % (HARF[i_], test_ad(t_), GOS[g_]) for i_, (t_, g_) in enumerate(IMLER)]
kis = []
if any(not t['test'].startswith('Kruskal') for t in YAYIN_SAY): kis.append('η²: eta kare')
if any(t['test'].startswith('Kruskal') for t in YAYIN_SAY): kis.append('ε²: epsilon kare')
if any(t['v'] is not None for t in YAYIN_KAT): kis.append('V: Cramér V')
if any(g_ == 'ceyrek' for _, g_ in IMLER): kis.append('Ç1–Ç3: birinci–üçüncü çeyreklik')
if kis: ALT.append('Kısaltmalar: ' + '; '.join(kis) + '.')

# Arastirmaciya not (tablonun ustune yazilir, son tabloda silinir)
GN = [('Analizler jamovi %s ile yapılmıştır (jmv %s, R %s). Çeyreklikler jamovi tanımıyla (R type 7, doğrusal interpolasyon) hesaplanmıştır.'
       % (motor.surum().get('jamovi'), JC['motor']['jmv'], JC['motor']['R'])) if JAMOVI else 'Çeyreklikler SPSS HAVERAGE (Definition 1) tanımıyla hesaplanmıştır.',
      'Test seçimi: en az bir grupta n<' + str(ESIK_N) + ' ise normallik testine bakılmadan Kruskal-Wallis (ikili karşılaştırma: Dunn, Bonferroni düzeltmeli); tüm gruplarda n≥' + str(ESIK_N) + ' ve Shapiro-Wilk p≥0.05 ise Levene (ortalamaya dayalı) p≥0.05 için tek yönlü ANOVA (ikili karşılaştırma: Tukey HSD), Levene p<0.05 için Welch ANOVA (ikili karşılaştırma: Games-Howell); aksi halde Kruskal-Wallis (ikili karşılaştırma: Dunn, Bonferroni düzeltmeli). '
      "Kategorik değişkenlerde beklenen değeri 5'ten küçük hücre oranı ≤%20 ve en küçük beklenen değer ≥1 ise Pearson ki-kare, aksi halde Fisher-Freeman-Halton kesin testi.",
      'Anlamlı ikili farklar: yalnızca genel test p<0.05 olduğunda verilmiştir; Tukey HSD ve Games-Howell için p<0.05, Dunn için Bonferroni düzeltmeli p<0.05 ölçüt alınmıştır. "yok": hiçbir çift anlamlı değil; "–": genel test anlamlı olmadığı için ikili karşılaştırma yorumlanmadı. Kategorik değişkenlerde ikili karşılaştırma yapılmamıştır.']
if MM:
    GN.append(', '.join(MM) + (': en az bir grupta n çok küçük olduğu için %s; bu satırda tüm gruplar için medyan (min–maks) verilmiştir.' % ('Ç1/Ç3 verilmedi (n<3 olan grupta çeyreklik anlamlı değildir; SPSS de bu durumda boş bırakır)' if JAMOVI else 'Ç1/Ç3 HAVERAGE tanımıyla hesaplanamadı (SPSS de boş bırakır)')))
GN.append('Etki büyüklüğü: ANOVA ve Welch ANOVA satırlarında η² (gruplar arası kareler toplamı / toplam kareler toplamı; kabaca 0.01 küçük, 0.06 orta, 0.14 büyük etki), Kruskal-Wallis satırlarında ε² = H/(n−1) (Tomczak ve Tomczak, 2014), kategorik satırlarda V = Cramér V verilmiştir.')
nmin = [min(g['n'] for g in t['gs'].values()) for t in YAYIN_SAY]
if nmin and min(nmin) < 30:
    GN.append('Dikkat: en küçük grup n=%d. Küçük örneklemlerde Shapiro-Wilk testinin normallikten sapmayı yakalama gücü düşüktür; "normallikten anlamlı sapma yok" sonucu dağılımın normal olduğunu kanıtlamaz.' % min(nmin))
m_ = sum(1 for x in PH if x is not None)
if m_ > 1:
    kayip = [t['degisken'] for t in TUM if t['p'] is not None and t['p'] < 0.05 and t['p_holm'] is not None and t['p_holm'] >= 0.05]
    s_ = "Çoklu karşılaştırma: tablodaki p değerleri " + ("jamovi'nin" if JAMOVI else "SPSS'in") + " verdiği, düzeltilmemiş p değerleridir. %d değişken test edildiği için en az bir yanlış pozitif sonuç olasılığı tek bir teste göre yüksektir; Holm (1979) yöntemiyle düzeltilmiş p değerleri sonuc.json dosyasında (yayin → holm) yer alır. " % m_
    s_ += ('Holm düzeltmesinden sonra anlamlılığını yitiren: ' + ', '.join(kayip) + '.') if kayip else 'Holm düzeltmesinden sonra anlamlılık kararı değişen değişken yoktur.'
    GN.append(s_)
n_kon = sum(1 for r in KAYIT if r['durum'] != 'ATLANDI')
if DOGRULA:
    GN.append("Doğrulama: tablodaki tüm istatistikler Python'da ve %s birbirinden bağımsız hesaplanmış, %d/%d değer uyumlu bulunmuştur." % ("jamovi'de" if JAMOVI else "SPSS'te", ok, n_kon))
else:
    s_ = 'Kaynak: test istatistikleri, p değerleri, ikili karşılaştırmalar, etki büyüklükleri ve özet değerler %s çıktısından alınmıştır; kategorik frekanslar ve beklenen değerler veri dosyasından sayılmıştır.' % ('jamovi' if JAMOVI else 'SPSS')
    if YEDEK:
        s_ += ' SPSS çıktısında bulunamayan %d değer Python ile hesaplanmıştır: %s.' % (len(YEDEK), ', '.join(YEDEK))
    GN.append(s_)
ARN = ['> **Araştırmacıya not** (yalnızca yorum içindir; son tabloya geçerken bu bölümü silin)', '>'] + ['> - ' + x_ for x_ in NOT + GN]
metin = '\n'.join(ARN) + '\n\n' + '\n'.join(L) + '\n\n' + '\n\n'.join(ALT) + '\n'
tf = os.path.join(OUT, 'tablo.md')
if not kotu and (YAYIN_SAY or YAYIN_KAT):
    with open(tf, 'w', encoding='utf-8') as f: f.write(metin)
elif os.path.exists(tf):
    os.remove(tf)
print(metin)
if kotu: print('DURDURULDU: uyumsuzluk var, tablo.md yazilmadi')
with open(os.path.join(OUT, 'sonuc.json'), 'w', encoding='utf-8') as f:
    json.dump({'kontroller': KAYIT, 'sayisal': SAY_TABLO, 'kategorik': KAT_TABLO, 'notlar': NOTLAR,
               'yayin': {'sayisal': YAYIN_SAY, 'kategorik': YAYIN_KAT, 'holm': PH},
               **({'kip': 'jamovi', 'motor': dict(JC['motor'], jamovi=motor.surum().get('jamovi'))} if JAMOVI else {})}, f, ensure_ascii=False, indent=1, default=str)
sys.exit(1 if kotu else 0)

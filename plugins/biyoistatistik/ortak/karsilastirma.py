# -*- coding: utf-8 -*-
# Iki grup karsilastirmasi: sayisal -> t (Student/Welch) + Mann-Whitney, kategorik -> ki-kare/Fisher.
# Varsayilan: tablodaki degerler SPSS ciktisindan (OXML) alinir; SPSS'in vermedigi degerler Python'dan gelir.
# --dogrula: her sayi Python'da bagimsiz hesaplanir ve SPSS ciktisiyla karsilastirilir (uyumsuzlukta tablo yazilmaz).
# jamovi motoru (veri temiz.csv ise): degerler jamovi'den (jmv, ortak/jmv/kars.R) alinir ; --dogrula ile Python'la
# karsilastirilir. jamovi'nin kurallari: ceyreklik R type 7, Mann-Whitney p R wilcox.test (n<50 ve bag yoksa kesin,
# degilse sureklilik duzeltmeli), etki r_rb (rank-biserial); jamovi'nin vermedigi Hedges g ve r=|Z|/sqrt(N) yazilmaz.
# Kullanim: spss_py.sh karsilastirma.py temiz.sav|temiz.csv plan.json cikti_klasoru [grup_degiskeni] [--dogrula]
# Cikis kodlari: 0 basarili, 1 dogrulama basarisiz, 2 grup/kullanim hatasi ya da jamovi calismadi, 3 Python yok (spss_py.sh),
#                4 grup 3+ duzeyli (analiz yapilmaz; cok_grup.py kullanilir).
import sys, os, io, json, math, locale
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from normallik import shapiro, pct  # Royston + HAVERAGE, yan etkisiz ortak modul
ESIK_N = 10  # grup basina n bu degerin altindaysa normallige bakilmadan nonparametrik test

DOGRULA = '--dogrula' in sys.argv[1:]
ISTENDI = DOGRULA  # --dogrula verildi mi
sys.argv = [sys.argv[0]] + [x for x in sys.argv[1:] if x != '--dogrula']
sav, planf, out = [os.path.abspath(x) for x in sys.argv[1:4]]
GRUP = sys.argv[4] if len(sys.argv) > 4 else None
plan = json.load(io.open(planf, encoding='utf-8'))
import motor
JAMOVI = motor.jamovi_mi(sav)
MAD = 'jamovi' if JAMOVI else 'SPSS'
if JAMOVI:
    DOGRULA = True  # jamovi: degerler hep karsilastirma yolundan gecer (eksik deger denetimi); uyum yalniz --dogrula ile degerlendirilir
else:
    locale.setlocale(locale.LC_ALL, 'English_United States.1252')
    import spss
    try:
        spss.Submit("SET LOCALE='English_United States.1252'.")
    except Exception as e:
        print('locale bootstrap:', e)

def q(s):
    return "'" + str(s).replace("'", "''") + "'"

# ---------------- matematik (SciPy yok) ----------------
# Dagilim fonksiyonlari ortak istat modulunden gelir (istat_birim_test ile sinanir);
# burada yalnizca iki gruba ozgu t kantili ve noncentral t kalir.
from istat import betai, t_p2, f_p, chi2_p, norm_p2, norm_cdf, ort, ffh_rxc, holm

def t_cdf(t, df):
    p = 0.5 * t_p2(t, df)
    return 1 - p if t > 0 else p

def t_kantil(p, df):
    lo, hi = -1e3, 1e3
    for _ in range(200):
        m = (lo + hi) / 2
        if t_cdf(m, df) < p: lo = m
        else: hi = m
    return (lo + hi) / 2

def nct_cdf(t, df, delta):
    # Noncentral t dagilim fonksiyonu (Lenth 1989, AS 243)
    if t < 0: return 1.0 - nct_cdf(-t, df, -delta)
    if t == 0: return norm_cdf(-delta)
    x = t * t / (t * t + df); lam = delta * delta
    p = 0.5 * math.exp(-0.5 * lam); qq = math.sqrt(2 / math.pi) * p * delta
    s = 0.5 - p; a = 0.5; b = 0.5 * df
    rxb = (1 - x) ** b
    albeta = math.log(math.sqrt(math.pi)) + math.lgamma(b) - math.lgamma(0.5 + b)
    xodd = betai(a, b, x); godd = 2 * rxb * math.exp(a * math.log(x) - albeta)
    xeven = 1 - rxb; geven = b * x * rxb
    tnc = p * xodd + qq * xeven
    for en in range(1, 2000):
        a += 1.0
        xodd -= godd; xeven -= geven
        godd *= x * (a + b - 1) / a; geven *= x * (a + b - 0.5) / (a + 0.5)
        p *= lam / (2 * en); qq *= lam / (2 * en + 1); s -= p
        tnc += p * xodd + qq * xeven
        if 2 * s * (xodd - godd) < 1e-13: break
    return min(1.0, max(0.0, tnc + norm_cdf(-delta)))

def ncp_coz(t, df, hedef):
    # nct_cdf(t; df, ncp) = hedef olan ncp (cdf ncp'ye gore azalan)
    lo, hi = t - 40.0, t + 40.0
    for _ in range(200):
        m = (lo + hi) / 2
        if nct_cdf(t, df, m) > hedef: lo = m
        else: hi = m
    return (lo + hi) / 2

Z975 = 1.959963984540054

def ss(v):
    m = ort(v); return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))

def sayisal_test(a, b):
    n1, n2 = len(a), len(b); m1, m2 = ort(a), ort(b); s1, s2 = ss(a), ss(b)
    R = {'n1': n1, 'n2': n2, 'ort1': m1, 'ort2': m2, 'ss1': s1, 'ss2': s2}
    # Levene (ortalama tabanli) = mutlak sapmalarda tek yonlu ANOVA
    za = [abs(x - m1) for x in a]; zb = [abs(x - m2) for x in b]
    zm1, zm2, zm = ort(za), ort(zb), ort(za + zb); N = n1 + n2
    bg = n1 * (zm1 - zm) ** 2 + n2 * (zm2 - zm) ** 2
    wg = sum((x - zm1) ** 2 for x in za) + sum((x - zm2) ** 2 for x in zb)
    R['levene_F'] = bg / (wg / (N - 2)) if wg > 0 else float('nan')
    R['levene_p'] = f_p(R['levene_F'], 1, N - 2) if wg > 0 else float('nan')
    fark = m1 - m2; R['fark'] = fark
    sp2 = ((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / (N - 2)
    se = math.sqrt(sp2 * (1.0 / n1 + 1.0 / n2)); df = N - 2
    R.update(t=fark / se, df=df, p=t_p2(fark / se, df), se=se)
    tc = t_kantil(0.975, df); R['ga_alt'], R['ga_ust'] = fark - tc * se, fark + tc * se
    v1, v2 = s1 ** 2 / n1, s2 ** 2 / n2; sew = math.sqrt(v1 + v2)
    dfw = (v1 + v2) ** 2 / (v1 ** 2 / (n1 - 1) + v2 ** 2 / (n2 - 1))
    R.update(t_w=fark / sew, df_w=dfw, p_w=t_p2(fark / sew, dfw), se_w=sew)
    tc = t_kantil(0.975, dfw); R['gaw_alt'], R['gaw_ust'] = fark - tc * sew, fark + tc * sew
    d = fark / math.sqrt(sp2); J = math.exp(math.lgamma(df / 2.0) - math.log(math.sqrt(df / 2.0)) - math.lgamma((df - 1) / 2.0))
    R['cohen_d'], R['hedges_g'] = d, d * J
    # %95 GA: noncentral t (SPSS ile ayni yontem); Hedges sinirlari = Cohen sinirlari x J
    k = math.sqrt(1.0 / n1 + 1.0 / n2); tt = fark / se
    R['d_alt'], R['d_ust'] = ncp_coz(tt, df, 0.975) * k, ncp_coz(tt, df, 0.025) * k
    R['g_alt'], R['g_ust'] = R['d_alt'] * J, R['d_ust'] * J
    # Mann-Whitney (bag duzeltmeli Z)
    tum = sorted([(x, 0) for x in a] + [(x, 1) for x in b]); rank = [0.0] * N; i = 0; T = 0.0
    while i < N:
        j = i
        while j + 1 < N and tum[j + 1][0] == tum[i][0]: j += 1
        for k in range(i, j + 1): rank[k] = (i + j) / 2.0 + 1
        t_ = j - i + 1; T += t_ ** 3 - t_; i = j + 1
    r1 = sum(r for r, (x, g) in zip(rank, tum) if g == 0)
    U1 = r1 - n1 * (n1 + 1) / 2.0; U = min(U1, n1 * n2 - U1)
    var = n1 * n2 / 12.0 * ((N + 1) - T / (N * (N - 1)))
    R['U'] = U; R['Z'] = (U - n1 * n2 / 2.0) / math.sqrt(var) if var > 0 else float('nan')
    R['mw_p'] = norm_p2(R['Z'])
    # Mann-Whitney etki buyuklugu: Rosenthal r = |Z| / sqrt(N)
    R['mw_r'] = abs(R['Z']) / math.sqrt(N) if R['Z'] == R['Z'] else float('nan')
    return R

def kategorik_test(tab):
    r, c = len(tab), len(tab[0]); sr = [sum(x) for x in tab]; sc = [sum(tab[i][j] for i in range(r)) for j in range(c)]
    N = float(sum(sr)); E = [[sr[i] * sc[j] / N for j in range(c)] for i in range(r)]
    chi = sum((tab[i][j] - E[i][j]) ** 2 / E[i][j] for i in range(r) for j in range(c) if E[i][j] > 0)
    df = (r - 1) * (c - 1)
    R = {'chi2': chi, 'df': df, 'p': chi2_p(chi, df), 'N': N,
         'emin': min(min(x) for x in E), 'e5_oran': sum(1 for x in E for y in x if y < 5) / float(r * c)}
    if r == 2 and c == 2:
        y = sum(max(abs(tab[i][j] - E[i][j]) - 0.5, 0) ** 2 / E[i][j] for i in range(2) for j in range(2))
        R['yates'], R['yates_p'] = y, chi2_p(y, 1)
        a1, n1, m1 = sr[0], sc[0], int(N)
        def hp(x): return math.exp(math.lgamma(a1 + 1) - math.lgamma(x + 1) - math.lgamma(a1 - x + 1) + math.lgamma(m1 - a1 + 1) - math.lgamma(n1 - x + 1) - math.lgamma(m1 - a1 - n1 + x + 1) - (math.lgamma(m1 + 1) - math.lgamma(n1 + 1) - math.lgamma(m1 - n1 + 1)))
        po = hp(tab[0][0]); lo, hi = max(0, n1 - (m1 - a1)), min(a1, n1)
        R['fisher_p'] = min(1.0, sum(hp(x) for x in range(int(lo), int(hi) + 1) if hp(x) <= po * (1 + 1e-7)))
        (n11, n12), (n21, n22) = tab
        if min(n11, n12, n21, n22) > 0:
            # Olasilik orani + Woolf (log) GA, SPSS CROSSTABS RISK ile ayni
            OR = n11 * n22 / float(n12 * n21); se_l = math.sqrt(1.0 / n11 + 1.0 / n12 + 1.0 / n21 + 1.0 / n22)
            R['OR'], R['or_alt'], R['or_ust'] = OR, math.exp(math.log(OR) - Z975 * se_l), math.exp(math.log(OR) + Z975 * se_l)
    elif c == 2 and not (R['e5_oran'] <= 0.2 and R['emin'] >= 1):
        R['ffh_p'] = ffh_rxc(tab)  # istat ortak R x C kesin testi; None: is limiti asildi (SPSS de TIMER ile durur)
    return R

# ---------------- veri ----------------
if JAMOVI:
    try:
        kol_, meta_ = motor.veri_oku(sav)
    except motor.MotorHatasi as e:
        print('DURDURULDU: ' + str(e)); sys.exit(2)
    SAY = [d['spss_ad'] for d in plan['degiskenler'] if d['tip'] == 'sayisal' and d['spss_ad'] in kol_]
    KAT = [d['spss_ad'] for d in plan['degiskenler'] if d['tip'] == 'kategorik' and d['spss_ad'] in kol_]
    TUM = SAY + KAT
    kol = {v: kol_[v] for v in TUM}
else:
    spss.Submit('SET OLANG=ENGLISH DECIMAL=DOT.\nGET FILE=%s.' % q(sav.replace(os.sep, '/')))
    # Konsolu sade tut: tablolar ekrana basilmaz (OXML dosyalarina yazilmaya devam eder), uyarilar gorunur kalir.
    if os.environ.get('BIYO_AYRINTI') != '1':
        spss.SetOutput('OFF')  # OXML dosyalari yazilmaya devam eder; ayrinti icin BIYO_AYRINTI=1
    ADLAR = [spss.GetVariableName(i) for i in range(spss.GetVariableCount())]
    SAY = [d['spss_ad'] for d in plan['degiskenler'] if d['tip'] == 'sayisal' and d['spss_ad'] in ADLAR]
    KAT = [d['spss_ad'] for d in plan['degiskenler'] if d['tip'] == 'kategorik' and d['spss_ad'] in ADLAR]
    TUM = SAY + KAT
    # Betik sayi kodlu degisken bekler; metin (string) degisken eski/baska yolla uretilmis temiz.sav demektir.
    METIN = [v for v in TUM + ([GRUP] if GRUP in ADLAR and GRUP not in TUM else []) if spss.GetVariableType(ADLAR.index(v)) != 0]
    if METIN:
        print('DURDURULDU: metin (string) olarak kayitli degisken(ler): %s. Betik sayi kodlu degisken bekler; temiz.sav eski bir '
              'surumle uretilmis olabilir. /biyoistatistik:veri-temizle yeniden calistirilmali.' % ', '.join(METIN)); sys.exit(2)
    cur = spss.Cursor([ADLAR.index(v) for v in TUM], accessType='r'); rows = cur.fetchall(); cur.close()
    kol = {v: [r[i] for r in rows] for i, v in enumerate(TUM)}
kod = {v: sorted(set(x for x in kol[v] if x is not None)) for v in KAT}
if GRUP is None:
    GRUP = next((v for v in KAT if len(kod[v]) == 2), None)
if GRUP in KAT and len(kod[GRUP]) > 2:
    # Duzey sayisi analizden once belirlenir; 3+ duzeyde hicbir sey yazilmaz, cok grup betigine gecilir.
    print('YONLENDIR: grup degiskeni %s %d duzeyli; cok grup betigi (cok_grup.py) kullanilmali' % (GRUP, len(kod[GRUP]))); sys.exit(4)
if GRUP not in KAT or len(kod[GRUP]) != 2:
    print('DURDURULDU: Iki duzeyli grup degiskeni bulunamadi: %s' % GRUP); sys.exit(2)
c1, c2 = kod[GRUP]
etiket = {}
if JAMOVI:
    etiket = motor.etiketler(meta_)
else:
  try:
    import spssaux
    vd = spssaux.VariableDict()
    for v in KAT:
        etiket[v] = {float(k): s for k, s in vd[v].ValueLabels.items()}
  except Exception as e:
    print('deger etiketleri okunamadi:', e)
def et(v, c): return etiket.get(v, {}).get(float(c), '%g' % c)
print('grup=%s (%s / %s)' % (GRUP, et(GRUP, c1), et(GRUP, c2)))

# ---------------- SPSS calistirma ve OXML okuma ----------------
os.makedirs(out, exist_ok=True)
if not JAMOVI:
    import spv
    SPV = spv.baslat(out)
NS = '{http://www.ibm.com/software/analytics/spss/xml/oms}'
def calistir(ad, komutlar):
    f = os.path.join(out, ad + '.xml').replace(os.sep, '/')
    spss.Submit('\n'.join(["OMS /SELECT TABLES /DESTINATION FORMAT=OXML OUTFILE=%s /TAG='k'." % q(f)] + komutlar + ["OMSEND TAG=['k']."]))
    H = []
    def gez(el, cmd, st, yol):
        t = el.tag.replace(NS, '')
        if t == 'command': cmd = el.get('command')
        if t == 'pivotTable': st = el.get('subType')
        if t in ('dimension', 'category', 'group'):
            yol = yol + [(el.get('text') or '').strip()]
        if t == 'cell':
            n = el.get('number')
            H.append((cmd, st, yol, float(n) if n not in (None, '') else None)); return
        for ch in el: gez(ch, cmd, st, yol)
    gez(ET.parse(f).getroot(), None, None, [])
    return H

def bul(H, st, *parca):
    # her parca: tek metin ya da alternatifler listesi; etiket bu metinle baslamali
    for cmd, s, yol, n in H:
        if st and (s or '').lower() != st.lower(): continue
        ok = True
        for p in parca:
            alts = p if isinstance(p, (list, tuple)) else [p]
            if not any(y.lower().startswith(a.lower()) for y in yol for a in alts): ok = False; break
        if ok and n is not None: return n
    return None

UYUM = []
YEDEK = []  # varsayilan kipte SPSS ciktisinda bulunamayip Python'dan alinan degerler
def kontrol(ne, py, sp, tol=None):
    # Dondurulen deger tabloya yazilir.
    # Varsayilan: SPSS degeri; SPSS vermezse Python degeri (YEDEK'e kaydedilir).
    # --dogrula: Python ile SPSS karsilastirilir, Python degeri dondurulur.
    if not DOGRULA:
        if sp is None and py is not None: YEDEK.append(ne)
        return py if sp is None else sp
    if sp is None:
        UYUM.append((ne, py, None, 'JAMOVI_YOK' if JAMOVI else 'SPSS_YOK')); return py
    t = tol if tol is not None else max(5e-4, 1e-3 * abs(sp))
    ok = abs(py - sp) <= t or (abs(abs(py) - abs(sp)) <= t and ne.endswith(('.t', '.t_w', '.Z', '.fark', 'cohen_d', 'hedges_g')))
    UYUM.append((ne, py, sp, 'OK' if ok else 'UYUMSUZ'))
    return sp  # dogrulama gecerse tabloya yine SPSS degeri yazilir (iki kipte ayni tablo)

def kontrol_bos(ne, py, sp, tablo_var):
    # HAVERAGE'in tanimsiz oldugu hucrede SPSS de bos birakir. Ikisi de bossa uyumlu sayilir,
    # ama SADECE ilgili tablo gercekten okunduysa (tablo_var) - aksi halde sessiz yanlis OK olur.
    if not DOGRULA:
        # Tablo okunduysa SPSS'in bos hucresi bos kalir (None -> dipnot isareti); tablo yoksa Python degeri.
        if tablo_var: return sp
        if py is not None: YEDEK.append(ne)
        return py
    if py is None:
        UYUM.append((ne, None, sp, 'OK' if (sp is None and tablo_var) else 'UYUMSUZ')); return None
    return kontrol(ne, py, sp)

# ---------------- jamovi (jmv) ----------------
def mw_jamovi(a, b):
    # R wilcox.test (jamovi): n<50 ve bag yoksa kesin dagilim; aksi halde sureklilik duzeltmeli normal yaklasim.
    # Doner: (birinci grubun U'su, iki yonlu p)
    n1, n2 = len(a), len(b); N = n1 + n2
    tum = sorted([(x, 0) for x in a] + [(x, 1) for x in b]); rank = [0.0] * N; i = 0; T = 0.0; bag = False
    while i < N:
        j = i
        while j + 1 < N and tum[j + 1][0] == tum[i][0]: j += 1
        for k in range(i, j + 1): rank[k] = (i + j) / 2.0 + 1
        if j > i: bag = True
        t_ = j - i + 1; T += t_ ** 3 - t_; i = j + 1
    W = sum(r for r, (x, g) in zip(rank, tum) if g == 0) - n1 * (n1 + 1) / 2.0
    if n1 < 50 and n2 < 50 and not bag:
        # U dagilimi: Gauss binom katsayisi [N, n1]_q; c[u] = U=u olan dizilis sayisi
        c = [1] + [0] * (n1 * n2)
        for i_ in range(1, n1 + 1):
            for k in range(len(c) - 1, n2 + i_ - 1, -1): c[k] -= c[k - n2 - i_]
            for k in range(i_, len(c)): c[k] += c[k - i_]
        top = float(math.comb(N, n1))
        def pw(q): return sum(c[:int(math.floor(q)) + 1]) / top  # P(U <= q)
        p = 1 - pw(W - 1) if W > n1 * n2 / 2.0 else pw(W)
        return W, min(1.0, 2 * p)
    z = W - n1 * n2 / 2.0
    sig = math.sqrt(n1 * n2 / 12.0 * ((N + 1) - T / (N * (N - 1))))
    z = (z - (0.5 if z > 0 else (-0.5 if z < 0 else 0))) / sig
    return W, norm_p2(z)

def pct7(s_, q_):
    # R quantile type 7 (jamovi Descriptives): h = (n-1)q, dogrusal interpolasyon
    h = (len(s_) - 1) * q_; i = int(math.floor(h))
    return s_[i] if i + 1 >= len(s_) else s_[i] + (h - i) * (s_[i + 1] - s_[i])

def iki(y):
    return ([x for x, g in zip(kol[y], kol[GRUP]) if g == c1 and x is not None],
            [x for x, g in zip(kol[y], kol[GRUP]) if g == c2 and x is not None])

def kat_cift(k):
    cift = [(r_, [sum(1 for x, g in zip(kol[k], kol[GRUP]) if x == r_ and g == c) for c in (c1, c2)]) for r_ in kod[k]]
    return [(r_, t) for r_, t in cift if sum(t) > 0]  # satir adlari ile sayimlar birlikte suzulur (kayma olmasin)

J = None
if JAMOVI:
    try:
        J, _ = motor.r_calistir('kars', {'veri': sav, 'meta': os.path.join(os.path.dirname(sav), motor.META), 'grup': GRUP,
                                         'sayisal': [y for y in SAY if min(len(x) for x in iki(y)) >= 2],
                                         'kategorik': [k for k in KAT if k != GRUP and len(kat_cift(k)) >= 2]},
                                os.path.join(out, '_motor'), 'kars')
    except motor.MotorHatasi as e:
        print('DURDURULDU: ' + str(e)); sys.exit(2)
    for grp in ('sayisal', 'kategorik'):
        if not isinstance(J.get(grp), dict): J[grp] = {}
        for v, x in J[grp].items():
            if 'hata' in x:
                print('DURDURULDU: jamovi %s icin calismadi: %s' % (v, x['hata'])); sys.exit(2)
    print('motor: jamovi %s (jmv %s, R %s)' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R']))

def jmv_sayisal(y, R, a, b):
    T = J['sayisal'][y]['t']; LV = J['sayisal'][y]['levene']; D = J['sayisal'][y]['tanim']
    R['levene_F'] = kontrol(y + '.levene_F', R['levene_F'], LV.get('f'))
    R['levene_p'] = kontrol(y + '.levene_p', R['levene_p'], LV.get('p'))
    for ad, an in (('t', 'stat[stud]'), ('df', 'df[stud]'), ('p', 'p[stud]'), ('fark', 'md[stud]'), ('se', 'sed[stud]'),
                   ('ga_alt', 'cil[stud]'), ('ga_ust', 'ciu[stud]'), ('t_w', 'stat[welc]'), ('df_w', 'df[welc]'),
                   ('p_w', 'p[welc]'), ('gaw_alt', 'cil[welc]'), ('gaw_ust', 'ciu[welc]'), ('cohen_d', 'es[stud]')):
        R[ad] = kontrol(y + '.' + ad, R[ad], T.get(an))
    R['d_alt'] = kontrol(y + '.d_alt', R['d_alt'], T.get('ciles[stud]'), 2e-3)
    R['d_ust'] = kontrol(y + '.d_ust', R['d_ust'], T.get('ciues[stud]'), 2e-3)
    U1, p_mw = mw_jamovi(a, b); nn = float(len(a) * len(b))
    R['U'] = kontrol(y + '.U', min(U1, nn - U1), T.get('stat[mann]'))  # jamovi ve SPSS: kucuk U
    R['mw_p'] = kontrol(y + '.mw_p', p_mw, T.get('p[mann]'))
    R['mw_rb'] = kontrol(y + '.mw_rb', 1 - 2 * U1 / nn, T.get('es[mann]'))
    for k_ in ('Z', 'mw_r', 'hedges_g', 'g_alt', 'g_ust'):
        R.pop(k_, None)  # jamovi vermiyor: iki motorla dogrulanamayan deger tabloya ve JSON'a girmez
    sw, swW = [], []
    for i_, c, x in ((1, c1, a), (2, c2, b)):
        g = et(GRUP, c); r_ = shapiro(x)
        if r_ is None:
            sw.append(None); swW.append(None); continue
        swW.append(kontrol(y + '.sw_W_' + g, r_[0], D.get('%s[sww%d]' % (y, i_)), 1e-4))
        sw.append(kontrol(y + '.sw_p_' + g, r_[1], D.get('%s[sw%d]' % (y, i_)), 5e-3))
    R['sw_W'], R['sw_p'] = swW, sw
    for i_, c, x in ((1, c1, a), (2, c2, b)):
        g = et(GRUP, c); s_ = sorted(x)
        for ad, py, an, ka in (('med', pct7(s_, .5), 'median', 'medyan_'), ('q1_', pct7(s_, .25), 'perc1', 'q1_'),
                               ('q3_', pct7(s_, .75), 'perc3', 'q3_'), ('min', s_[0], 'min', 'min_'), ('max', s_[-1], 'max', 'max_'),
                               ('ort', R['ort%d' % i_], 'mean', 'ort_'), ('ss', R['ss%d' % i_], 'sd', 'ss_')):
            R['%s%d' % (ad, i_)] = kontrol('%s.%s%s' % (y, ka, g), py, D.get('%s[%s%d]' % (y, an, i_)))
        if len(s_) < 3:  # SPSS HAVERAGE ile ayni gosterim: n<3 grupta ceyreklik yok, tablo medyan (min-maks) verir
            R['q1_%d' % i_] = R['q3_%d' % i_] = None
        kontrol('%s.n_%s' % (y, g), R['n%d' % i_], D.get('%s[n%d]' % (y, i_)))

def jmv_kategorik(k, R):
    C = J['kategorik'][k]['chi']; O = J['kategorik'][k].get('odds') or {}
    R['chi2'] = kontrol(k + '.chi2', R['chi2'], C.get('value[chiSq]'))
    R['p'] = kontrol(k + '.p', R['p'], C.get('p[chiSq]'))
    if 'yates' in R:
        R['yates'] = kontrol(k + '.yates', R['yates'], C.get('value[chiSqCorr]'))
        R['fisher_p'] = kontrol(k + '.fisher_p', R['fisher_p'], C.get('p[fisher]'))
        R['oneri'] = 'Pearson ki-kare' if R['emin'] >= 5 else 'Fisher kesin testi'
        if 'OR' in R:
            R['OR'] = kontrol(k + '.OR', R['OR'], O.get('v[o]'))
            R['or_alt'] = kontrol(k + '.or_alt', R['or_alt'], O.get('cil[o]'))
            R['or_ust'] = kontrol(k + '.or_ust', R['or_ust'], O.get('ciu[o]'))
    elif R['e5_oran'] <= 0.2 and R['emin'] >= 1:
        R['oneri'] = 'Pearson ki-kare'
    elif R.get('ffh_p') is not None:
        R['oneri'] = 'Fisher-Freeman-Halton kesin testi'
        if C.get('p[fisher]') is None and J['kategorik'][k].get('fisher_hata'):
            print('%s: jamovi Fisher kesin testini hesaplayamadi: %s' % (k, J['kategorik'][k]['fisher_hata']))
        R['ffh_p'] = kontrol(k + '.ffh_p', R['ffh_p'], C.get('p[fisher]'))
    else:
        R['oneri'] = 'Varsayim ihlali: kategori birlestirin'

SIG2 = ['Sig. (2-tailed)', 'Two-Sided p']
EVA, EVN = 'Equal variances assumed', 'Equal variances not assumed'
sonuc = {'grup': GRUP, 'gruplar': [et(GRUP, c1), et(GRUP, c2)], 'sayisal': {}, 'kategorik': {}}

for y in SAY:
    a = [x for x, g in zip(kol[y], kol[GRUP]) if g == c1 and x is not None]
    b = [x for x, g in zip(kol[y], kol[GRUP]) if g == c2 and x is not None]
    if len(a) < 2 or len(b) < 2:
        print('%s: grup basina en az 2 gozlem gerekli, atlandi' % y); continue
    R = sayisal_test(a, b)
    if JAMOVI:
        jmv_sayisal(y, R, a, b); sw = R['sw_p']
    else:
        H = calistir('k_' + y, [
            'T-TEST GROUPS=%s(%g %g) /VARIABLES=%s /CRITERIA=CI(.95) /MISSING=ANALYSIS.' % (GRUP, c1, c2, y),
            'NPAR TESTS /M-W=%s BY %s(%g %g) /MISSING ANALYSIS.' % (y, GRUP, c1, c2),
            'EXAMINE VARIABLES=%s BY %s /PLOT NPPLOT /STATISTICS DESCRIPTIVES /PERCENTILES(25,50,75) HAVERAGE /MISSING PAIRWISE /NOTOTAL.' % (y, GRUP)])
        ist = 'Independent Samples Test'
        R['levene_F'] = kontrol(y + '.levene_F', R['levene_F'], bul(H, ist, "Levene", EVA, 'F'))
        R['levene_p'] = kontrol(y + '.levene_p', R['levene_p'], bul(H, ist, "Levene", EVA, 'Sig.'))
        R['t'] = kontrol(y + '.t', R['t'], bul(H, ist, EVA, 't-test', 't'))
        R['df'] = kontrol(y + '.df', R['df'], bul(H, ist, EVA, 'df'))
        R['p'] = kontrol(y + '.p', R['p'], bul(H, ist, EVA, SIG2))
        R['fark'] = kontrol(y + '.fark', R['fark'], bul(H, ist, EVA, 'Mean Difference'))
        R['se'] = kontrol(y + '.se', R['se'], bul(H, ist, EVA, 'Std. Error Difference'))
        R['t_w'] = kontrol(y + '.t_w', R['t_w'], bul(H, ist, EVN, 't-test', 't'))
        R['df_w'] = kontrol(y + '.df_w', R['df_w'], bul(H, ist, EVN, 'df'))
        R['p_w'] = kontrol(y + '.p_w', R['p_w'], bul(H, ist, EVN, SIG2))
        R['ga_alt'] = kontrol(y + '.ga_alt', R['ga_alt'], bul(H, ist, EVA, 'Lower'))
        R['ga_ust'] = kontrol(y + '.ga_ust', R['ga_ust'], bul(H, ist, EVA, 'Upper'))
        R['gaw_alt'] = kontrol(y + '.gaw_alt', R['gaw_alt'], bul(H, ist, EVN, 'Lower'))
        R['gaw_ust'] = kontrol(y + '.gaw_ust', R['gaw_ust'], bul(H, ist, EVN, 'Upper'))
        ESN = 'Independent Samples Effect Sizes'
        # Eski SPSS surumlerinde Effect Sizes tablosu yoktur: --dogrula kipinde nokta tahmini o zaman karsilastirilmaz (eski davranis)
        es = bul(H, ESN, "Cohen's d", 'Point Estimate')
        if es is not None or not DOGRULA: R['cohen_d'] = kontrol(y + '.cohen_d', R['cohen_d'], es)
        es = bul(H, ESN, "Hedges' correction", 'Point Estimate')
        if es is not None or not DOGRULA: R['hedges_g'] = kontrol(y + '.hedges_g', R['hedges_g'], es)
        for ad, sat in (('d', "Cohen's d"), ('g', "Hedges' correction")):
            for uc, et_ in (('alt', 'Lower'), ('ust', 'Upper')):
                R['%s_%s' % (ad, uc)] = kontrol('%s.%s_%s' % (y, ad, uc), R['%s_%s' % (ad, uc)], bul(H, ESN, sat, et_), 2e-3)
        R['U'] = kontrol(y + '.U', R['U'], bul(H, 'Mann Whitney Test Statistics', 'Mann-Whitney U'))
        R['Z'] = kontrol(y + '.Z', R['Z'], bul(H, 'Mann Whitney Test Statistics', ['Z']))
        R['mw_p'] = kontrol(y + '.mw_p', R['mw_p'], bul(H, 'Mann Whitney Test Statistics', ['Asymp. Sig.', 'Asymptotic Sig']))
        # r SPSS'te dogrudan yok: SPSS'in kendi Z degerinden turetilir (--dogrula: Python r ile karsilastirilir)
        zs = bul(H, 'Mann Whitney Test Statistics', ['Z'])
        R['mw_r'] = kontrol(y + '.mw_r', R['mw_r'], abs(zs) / math.sqrt(len(a) + len(b)) if zs is not None else None)
        # Shapiro-Wilk: Python'da bagimsiz hesaplanir (Royston), SPSS EXAMINE ile dogrulanir.
        sw, swW = [], []
        for c, x in ((c1, a), (c2, b)):
            g = et(GRUP, c)
            r_ = shapiro(x)
            if r_ is None:
                sw.append(None); swW.append(None); continue
            swW.append(kontrol(y + '.sw_W_' + g, r_[0], bul(H, 'Tests of Normality', g, 'Shapiro-Wilk', 'Statistic'), 1e-4))
            sw.append(kontrol(y + '.sw_p_' + g, r_[1], bul(H, 'Tests of Normality', g, 'Shapiro-Wilk', 'Sig.'), 5e-3))
        R['sw_W'], R['sw_p'] = swW, sw
        # Medyan, Ç1/Ç3 (HAVERAGE) ve min/maks: Python'da hesaplanir, SPSS EXAMINE ile dogrulanir.
        # 'Weighted Average' yolda ZORUNLU: yoksa bos hucrede bul() Tukey's Hinges degerine kayar.
        WA = 'Weighted Average'
        for i_, c, x in ((1, c1, a), (2, c2, b)):
            g = et(GRUP, c); s_ = sorted(x)
            R['med%d' % i_], R['q1_%d' % i_], R['q3_%d' % i_] = pct(s_, .5), pct(s_, .25), pct(s_, .75)
            R['min%d' % i_], R['max%d' % i_] = s_[0], s_[-1]
            R['med%d' % i_] = kontrol('%s.medyan_%s' % (y, g), R['med%d' % i_], bul(H, 'Descriptives', g, 'Median', 'Statistic'))
            R['min%d' % i_] = kontrol('%s.min_%s' % (y, g), R['min%d' % i_], bul(H, 'Descriptives', g, 'Minimum', 'Statistic'))
            R['max%d' % i_] = kontrol('%s.max_%s' % (y, g), R['max%d' % i_], bul(H, 'Descriptives', g, 'Maximum', 'Statistic'))
            var = bul(H, 'Percentiles', WA, g, '50') is not None
            kontrol('%s.p50_%s' % (y, g), R['med%d' % i_], bul(H, 'Percentiles', WA, g, '50'))
            R['q1_%d' % i_] = kontrol_bos('%s.q1_%s' % (y, g), R['q1_%d' % i_], bul(H, 'Percentiles', WA, g, '25'), var)
            R['q3_%d' % i_] = kontrol_bos('%s.q3_%s' % (y, g), R['q3_%d' % i_], bul(H, 'Percentiles', WA, g, '75'), var)
            # Ortalama, SS ve n: T-TEST Group Statistics tablosundan (n tamsayi kalir, yalnizca kontrol edilir)
            GS = 'Group Statistics'
            R['ort%d' % i_] = kontrol('%s.ort_%s' % (y, g), R['ort%d' % i_], bul(H, GS, g, 'Mean'))
            R['ss%d' % i_] = kontrol('%s.ss_%s' % (y, g), R['ss%d' % i_], bul(H, GS, g, 'Std. Deviation'))
            kontrol('%s.n_%s' % (y, g), R['n%d' % i_], bul(H, GS, g, 'N'))
    # Grup basina n<ESIK_N: Shapiro-Wilk'in gucu cok dusuk oldugundan normallige bakilmadan Mann-Whitney U
    R['kucuk_n'] = min(len(a), len(b)) < ESIK_N
    n_ok = not R['kucuk_n'] and all(p is not None and p >= 0.05 for p in sw)
    R['oneri'] = ('Welch t' if R['levene_p'] < 0.05 else 'Student t') if n_ok else 'Mann-Whitney U'
    sonuc['sayisal'][y] = R

for k in KAT:
    if k == GRUP: continue
    satir = [c for c in kod[k]]
    cift = [(r_, [sum(1 for x, g in zip(kol[k], kol[GRUP]) if x == r_ and g == c) for c in (c1, c2)]) for r_ in satir]
    cift = [(r_, t) for r_, t in cift if sum(t) > 0]  # satir adlari ile sayimlar birlikte suzulur (kayma olmasin)
    if len(cift) < 2: continue
    tab = [t for _, t in cift]
    R = kategorik_test(tab); R['tablo'] = tab; R['satirlar'] = [et(k, r_) for r_, _ in cift]
    if JAMOVI:
        jmv_kategorik(k, R)
    else:
        # TIMER cok_grup.py ile ayni: Python ffh_rxc buyuk tablolarda ~30 sn surebilir, SPSS daha erken durmamali
        yontem = ' /METHOD=EXACT TIMER(60)' if R.get('ffh_p') is not None else ''
        H = calistir('k_' + k, ['CROSSTABS /TABLES=%s BY %s /CELLS=COUNT EXPECTED /STATISTICS=CHISQ RISK%s /COUNT ROUND CELL.' % (k, GRUP, yontem)])
        R['chi2'] = kontrol(k + '.chi2', R['chi2'], bul(H, 'Chi Square Tests', 'Pearson Chi-Square', 'Value'))
        R['p'] = kontrol(k + '.p', R['p'], bul(H, 'Chi Square Tests', 'Pearson Chi-Square', ['Asymp', 'Asymptotic']))
        if 'yates' in R:
            R['yates'] = kontrol(k + '.yates', R['yates'], bul(H, 'Chi Square Tests', 'Continuity Correction', 'Value'))
            R['fisher_p'] = kontrol(k + '.fisher_p', R['fisher_p'], bul(H, 'Chi Square Tests', "Fisher's Exact Test", 'Exact Sig. (2-sided)'))
            R['oneri'] = 'Pearson ki-kare' if R['emin'] >= 5 else 'Fisher kesin testi'
            if 'OR' in R:
                R['OR'] = kontrol(k + '.OR', R['OR'], bul(H, 'Risk Estimate', 'Odds Ratio', 'Value'))
                R['or_alt'] = kontrol(k + '.or_alt', R['or_alt'], bul(H, 'Risk Estimate', 'Odds Ratio', 'Lower'))
                R['or_ust'] = kontrol(k + '.or_ust', R['or_ust'], bul(H, 'Risk Estimate', 'Odds Ratio', 'Upper'))
        else:
            if R['e5_oran'] <= 0.2 and R['emin'] >= 1:
                R['oneri'] = 'Pearson ki-kare'
            elif R.get('ffh_p') is not None:
                R['oneri'] = 'Fisher-Freeman-Halton kesin testi'
                R['ffh_p'] = kontrol(k + '.ffh_p', R['ffh_p'], bul(H, 'Chi Square Tests', ['Fisher-Freeman-Halton', "Fisher's Exact"], 'Exact Sig. (2-sided)'))
            else:
                R['oneri'] = 'Varsayim ihlali: kategori birlestirin'
    sonuc['kategorik'][k] = R

# ---------------- cikti ----------------
# Tablo + dipnotlar: her testin yanina, o testin NEDEN secildigi (Shapiro-Wilk, Levene,
# beklenen degerler) yazilir. Tek bir uyumsuzluk varsa tablo.md YAZILMAZ (tanimlayici.py ile ayni ilke).
UST = str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹')
def ust(i): return str(i).translate(UST)
def fp(p): return '–' if p is None else ('<0.001' if p < 0.001 else '%.3f' % p)
def fpn(p): return 'p<0.001' if p < 0.001 else 'p=%.3f' % p
G1, G2 = sonuc['gruplar']
if JAMOVI and not ISTENDI: UYUM[:] = [u for u in UYUM if u[3] == 'JAMOVI_YOK']
kotu = sum(1 for u in UYUM if u[3] != 'OK')

def gerekce_say(R):
    sw = R['sw_p']
    s = 'Shapiro-Wilk ' + ', '.join('%s %s' % (g, fpn(p)) if p is not None else '%s (n=%d) hesaplanamadı' % (g, n)
                                     for g, n, p in zip((G1, G2), (R['n1'], R['n2']), sw))
    if R['oneri'].startswith('Mann'):
        if R.get('kucuk_n'):
            return 'grup büyüklüğü %s n=%d, %s n=%d; en az bir grupta n<%d → normallik testine bakılmadan Mann-Whitney U (bilgi için: %s)' % (G1, R['n1'], G2, R['n2'], ESIK_N, s)
        if any(p is not None and p < 0.05 for p in sw):
            return s + ' → en az bir grupta normal dağılım varsayılamadı → Mann-Whitney U'
        return s + ' → normallik değerlendirilemedi → Mann-Whitney U'
    lv = 'Levene ' + fpn(R['levene_p'])
    if R['oneri'].startswith('Welch'):
        return s + ' → normallikten anlamlı sapma yok; ' + lv + ' → varyanslar homojen değil → Welch t'
    return s + ' → normallikten anlamlı sapma yok; ' + lv + ' → varyanslar homojen → Student t'

def gerekce_kat(R):
    em = 'en küçük beklenen değer %.2f' % R['emin']
    if 'yates' in R:
        s = '2×2 tablo, %s (%s5) → %s' % (em, '≥' if R['emin'] >= 5 else '<', R['oneri'])
        d1 = R['satirlar'][0]
        if 'OR' in R:
            return s + "; OR = %s grubunda '%s' odds'u / %s grubunda '%s' odds'u (OR>1: '%s' %s grubunda daha sık)" % (G1, d1, G2, d1, d1, G1)
        return s + '; hücrelerden biri 0 olduğu için OR hesaplanmadı'
    b = "%d×%d tablo, %s, beklenen değeri 5'ten küçük hücre oranı %%%.0f" % (len(R['tablo']), len(R['tablo'][0]), em, 100 * R['e5_oran'])
    if R['oneri'].startswith('Pearson'):
        return b + ' → Pearson ki-kare'
    if R['oneri'].startswith('Fisher-Freeman'):
        return b + ' → ki-kare varsayımları karşılanmadı → Fisher-Freeman-Halton kesin testi'
    return b + ' → ki-kare varsayımları karşılanmadı; tablo kesin test için çok büyük olduğundan p verilmedi, kategoriler birleştirilmeli'

# Tablo duzeni: Degisken | Grup 1 | Grup 2 | Etki buyuklugu | p (p en sagda).
# p degerinin yanindaki ust simge harf, testi ve o satirdaki gosterim bicimini belirtir; aciklamasi tablonun altindadir.
# Test secim gerekceleri ve yontem aciklamalari tablonun USTUNE 'arastirmaciya not' olarak yazilir (son tabloda silinir).
def ga(v, a, u, f='%.2f'): return (f + ' (' + f + '–' + f + ')') % (v, a, u)
def hucre(R, i, tip):
    # ort: ortalama ± SS; ceyrek: medyan (Ç1–Ç3); minmaks: medyan (min–maks)
    if tip == 'ort': return '%.2f ± %.2f' % (R['ort%d' % i], R['ss%d' % i])
    if tip == 'ceyrek': return '%.2f (%.2f–%.2f)' % (R['med%d' % i], R['q1_%d' % i], R['q3_%d' % i])
    return '%.2f (%.2f–%.2f)' % (R['med%d' % i], R['min%d' % i], R['max%d' % i])
# Tabloya secilen testin SPSS'in verdigi, dogrudan yorumlanan (duzeltilmemis) p degeri yazilir.
def secilen_p_say(R):
    return R['mw_p'] if R['oneri'].startswith('Mann') else (R['p_w'] if R['oneri'].startswith('Welch') else R['p'])
def secilen_p_kat(R):
    if R['oneri'].startswith('Fisher-Freeman'): return R['ffh_p']
    if R['oneri'].startswith('Fisher'): return R['fisher_p']
    if R['oneri'].startswith('Varsayim'): return None  # gecersiz ki-kare p degeri tabloya yazilmaz
    return R['p']
TUM = list(sonuc['sayisal'].items()) + list(sonuc['kategorik'].items())
TUM_R = [R for _, R in TUM]
for R in sonuc['sayisal'].values(): R['p_secilen'] = secilen_p_say(R)
for R in sonuc['kategorik'].values(): R['p_secilen'] = secilen_p_kat(R)
# Holm duzeltmesi tabloya yazilmaz; yalnizca karsilastirma.json'a (p_holm) ve arastirmaciya nota girer.
for R, ph in zip(TUM_R, holm([x['p_secilen'] for x in TUM_R])): R['p_holm'] = ph

HARF = 'ᵃᵇᶜᵈᵉᶠᵍʰⁱʲ'
TEST_AD = {'Student t': 'Student t testi', 'Welch t': 'Welch t testi', 'Mann-Whitney U': 'Mann-Whitney U testi',
           'Pearson ki-kare': 'Pearson ki-kare testi', 'Fisher kesin testi': 'Fisher kesin testi',
           'Fisher-Freeman-Halton kesin testi': 'Fisher-Freeman-Halton kesin testi',
           'Varsayim ihlali: kategori birlestirin': 'ki-kare varsayımları karşılanmadığı için p verilmedi (kategoriler birleştirilmeli)'}
GOS = {'ort': 'ortalama ± standart sapma', 'ceyrek': 'medyan (Ç1–Ç3)', 'minmaks': 'medyan (min–maks)', 'kat': 'n (%)'}
IMLER = []  # (test, gosterim) ciftleri, tabloda ilk gorulme sirasiyla; her cift kendi harfini alir
def isaret(test, tip):
    if (test, tip) not in IMLER: IMLER.append((test, tip))
    return HARF[IMLER.index((test, tip))]

N1 = sum(1 for g in kol[GRUP] if g == c1); N2 = sum(1 for g in kol[GRUP] if g == c2)
L = ['| Değişken | %s (n=%d) | %s (n=%d) | Etki büyüklüğü (%%95 GA) | p |' % (G1, N1, G2, N2), '|---|---|---|---|---|']
NOT = []  # degisken basina test secim gerekcesi (arastirmaciya not)
for y, R in sonuc['sayisal'].items():
    R['gerekce'] = gerekce_say(R); NOT.append('%s: %s.' % (y, R['gerekce']))
    if R['oneri'].startswith('Mann'):
        eb = ('r_rb=%.2f' % R['mw_rb']) if JAMOVI else ('r=%.2f' % R['mw_r'])
        tip = 'ceyrek' if all(R[k_] is not None for k_ in ('q1_1', 'q3_1', 'q1_2', 'q3_2')) else 'minmaks'
    else:
        eb = 'd=%s' % ga(R['cohen_d'], R['d_alt'], R['d_ust'])
        if not JAMOVI: eb += '; g=%s' % ga(R['hedges_g'], R['g_alt'], R['g_ust'])
        tip = 'ort'
    R['gosterim'] = tip
    if (R['n1'], R['n2']) != (N1, N2):
        NOT.append('%s: eksik veri nedeniyle analiz %s n=%d, %s n=%d gözlemle yapılmıştır.' % (y, G1, R['n1'], G2, R['n2']))
    R['isaret'] = isaret(R['oneri'], tip)
    L.append('| %s | %s | %s | %s | %s%s |' % (y, hucre(R, 1, tip), hucre(R, 2, tip), eb, fp(R['p_secilen']), R['isaret']))
for k, R in sonuc['kategorik'].items():
    R['gerekce'] = gerekce_kat(R); NOT.append('%s: %s.' % (k, R['gerekce']))
    eb = ('OR=' + ga(R['OR'], R['or_alt'], R['or_ust'])) if 'OR' in R else ''
    R['isaret'] = isaret(R['oneri'], 'kat')
    L.append('| %s | | | %s | %s%s |' % (k, eb, fp(R['p_secilen']), R['isaret']))
    s1 = sum(t[0] for t in R['tablo']); s2 = sum(t[1] for t in R['tablo'])
    if (s1, s2) != (N1, N2):
        NOT.append('%s: eksik veri nedeniyle yüzdeler %s n=%d, %s n=%d gözlem üzerinden hesaplanmıştır.' % (k, G1, s1, G2, s2))
    for ad, t in zip(R['satirlar'], R['tablo']):
        L.append('| &nbsp;&nbsp;%s | %d (%.1f%%) | %d (%.1f%%) | | |' % (ad, t[0], 100.0 * t[0] / s1, t[1], 100.0 * t[1] / s2))

# Tablo alti: yalnizca isaretlerin ve kisaltmalarin aciklamasi
ALT = ['%s %s; değerler %s.' % (HARF[i_], TEST_AD.get(t_, t_), GOS[g_]) for i_, (t_, g_) in enumerate(IMLER)]
SAY = list(sonuc['sayisal'].values())
kis = []
if any(not R['oneri'].startswith('Mann') for R in SAY): kis += ["d: Cohen's d"] + ([] if JAMOVI else ["g: Hedges' g"])
if any(R['oneri'].startswith('Mann') for R in SAY): kis.append('r_rb: sıra-çift serisel korelasyon' if JAMOVI else 'r: |Z|/√N')
if any('OR' in R for R in sonuc['kategorik'].values()): kis.append('OR: olasılık oranı')
if any(g_ == 'ceyrek' for _, g_ in IMLER): kis.append('Ç1–Ç3: birinci–üçüncü çeyreklik')
kis.append('GA: güven aralığı')
ALT.append('Kısaltmalar: ' + '; '.join(kis) + '.')

# Arastirmaciya not: test secim gerekceleri + yontem aciklamalari (tablonun ustune yazilir)
nler = [min(R['n1'], R['n2']) for R in SAY]
GN = [('Analizler jamovi %s ile yapılmıştır (jmv %s, R %s). Çeyreklikler jamovi tanımıyla (R type 7, doğrusal interpolasyon) '
       'hesaplanmıştır; Mann-Whitney U p değeri jamovi kuralıyla: her grupta n<50 ve eşit değer yoksa kesin, aksi halde '
       'süreklilik düzeltmeli normal yaklaşım.' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R'])) if JAMOVI
      else 'Çeyreklikler SPSS HAVERAGE (Definition 1) tanımıyla hesaplanmıştır.',
      'Test seçimi: en az bir grupta n<' + str(ESIK_N) + ' ise normallik testine bakılmadan Mann-Whitney U; her iki grupta n≥' + str(ESIK_N) + ' ve Shapiro-Wilk p≥0.05 ise Levene p≥0.05 için Student t, Levene p<0.05 için Welch t; aksi halde Mann-Whitney U. '
      "2×2 tablolarda en küçük beklenen değer ≥5 ise Pearson ki-kare, <5 ise Fisher kesin testi; daha büyük tablolarda beklenen değeri 5'ten küçük hücre oranı ≤%20 ve en küçük beklenen değer ≥1 ise Pearson ki-kare, aksi halde Fisher-Freeman-Halton kesin testi."]
MM = [y for y, R in sonuc['sayisal'].items() if R.get('gosterim') == 'minmaks']
if MM:
    GN.append(', '.join(MM) + (': en az bir grupta n çok küçük olduğu için %s; bu satırda her iki grup için medyan (min–maks) verilmiştir.' % ('Ç1/Ç3 verilmedi (n<3 olan grupta çeyreklik anlamlı değildir; SPSS de bu durumda boş bırakır)' if JAMOVI else 'Ç1/Ç3 HAVERAGE tanımıyla hesaplanamadı (SPSS de boş bırakır)')))
if JAMOVI: GN.append("Etki büyüklüğü: t testi seçilen satırlarda d = Cohen's d (birleştirilmiş SS ile), %%95 GA jamovi'nin verdiğidir, fark %s − %s yönündedir. Mann-Whitney U seçilen satırlarda r_rb = sıra-çift serisel korelasyon (rank-biserial; 1 − 2U₁/(n₁·n₂), U₁ ilk grubun U değeri; −1 ile 1 arasında, 0 fark yok). 2×2 tablolarda OR = olasılık oranı (yönü yukarıdaki gerekçede), %%95 GA Woolf (log) yöntemiyle; hücrelerden biri 0 ise OR verilmemiştir." % (G1, G2))
else: GN.append("Etki büyüklüğü: t testi seçilen satırlarda d = Cohen's d (birleştirilmiş SS ile) ve g = Hedges' g (küçük örneklem düzeltmeli); %%95 GA noncentral t dağılımıyla hesaplanmıştır, fark %s − %s yönündedir. Mann-Whitney U seçilen satırlarda r = |Z|/√N (Rosenthal) verilmiştir; kabaca 0.1 küçük, 0.3 orta, 0.5 büyük etki. 2×2 tablolarda OR = olasılık oranı (yönü yukarıdaki gerekçede), %%95 GA Woolf (log) yöntemiyle; hücrelerden biri 0 ise OR verilmemiştir." % (G1, G2))
if nler and min(nler) < 30:
    GN.append('Dikkat: en küçük grup n=%d. Küçük örneklemlerde Shapiro-Wilk testinin normallikten sapmayı yakalama gücü düşüktür; "normallikten anlamlı sapma yok" sonucu dağılımın normal olduğunu kanıtlamaz.' % min(nler))
mh = sum(1 for x in TUM_R if x['p_secilen'] is not None)
if mh > 1:
    kayip = [a for a, R in TUM if R['p_secilen'] is not None and R['p_secilen'] < 0.05 and R['p_holm'] >= 0.05]
    s_ = "Çoklu karşılaştırma: tablodaki p değerleri %s verdiği, düzeltilmemiş p değerleridir. %d değişken test edildiği için en az bir yanlış pozitif sonuç olasılığı tek bir teste göre yüksektir; Holm (1979) yöntemiyle düzeltilmiş p değerleri karsilastirma.json dosyasında (p_holm) yer alır. " % ("jamovi'nin" if JAMOVI else "SPSS'in", mh)
    s_ += ('Holm düzeltmesinden sonra anlamlılığını yitiren: ' + ', '.join(kayip) + '.') if kayip else 'Holm düzeltmesinden sonra anlamlılık kararı değişen değişken yoktur.'
    GN.append(s_)
if ISTENDI:
    GN.append("Doğrulama: tablodaki tüm istatistikler Python'da ve %s birbirinden bağımsız hesaplanmış, %d/%d değer uyumlu bulunmuştur." % ("jamovi'de" if JAMOVI else "SPSS'te", len(UYUM) - kotu, len(UYUM)))
else:
    s_ = 'Kaynak: test istatistikleri, p değerleri, etki büyüklükleri ve özet değerler %s çıktısından alınmıştır; kategorik frekanslar ve beklenen değerler veri dosyasından sayılmıştır.' % ('jamovi' if JAMOVI else 'SPSS')
    if YEDEK:
        s_ += " SPSS çıktısında bulunamayan %d değer Python ile hesaplanmıştır: %s." % (len(YEDEK), ', '.join(YEDEK))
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
if JAMOVI: sonuc['motor'] = dict(motor.surum(), jmv_R=J['motor'])
sonuc['python_yedek'] = YEDEK
sonuc['dogrulama'] = [{'ne': n, 'python': p, 'spss': s, 'durum': d} for n, p, s, d in UYUM]
json.dump(sonuc, io.open(os.path.join(out, 'karsilastirma.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(metin)
if ISTENDI:
    for n, p, s, d in UYUM:
        if d != 'OK': print('%-10s %-22s py=%s %s=%s' % (d, n, p, MAD.lower(), s))
    print('dogrulama: %d/%d OK' % (len(UYUM) - kotu, len(UYUM)))
else:
    print('dogrulama: kapali (%s degerleri kullanildi; bagimsiz Python kontrolu icin --dogrula)' % ('jamovi' if JAMOVI else 'SPSS'))
    if YEDEK: print('SPSS ciktisinda bulunamayip Python ile doldurulan: ' + ', '.join(YEDEK))
if kotu: print('DURDURULDU: uyumsuzluk var, tablo.md yazilmadi')
if any(u[3] == 'JAMOVI_YOK' for u in UYUM):
    print('DURDURULDU: jamovi ciktisinda beklenen deger(ler) yok (dogrulama uyumsuzlugu degil, motor sorunu)'); sys.exit(2)
sys.exit(1 if kotu else 0)

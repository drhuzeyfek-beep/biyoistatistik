# -*- coding: utf-8 -*-
# Ortak istatistik yardimcilari (SciPy yok). Yan etkisiz; SPSS gerektirmez.
# Dagilimlar, ANOVA/Welch/Brown-Forsythe, Levene, Tukey/Games-Howell (ptukey: R portu),
# Kruskal-Wallis + Dunn, r x c ki-kare + Cramer V, Holm coklu karsilastirma duzeltmesi.
import math

# ---------------- dagilimlar ----------------
def betacf(a, b, x):
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300); h = d
    for m in range(1, 500):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d; d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c; c = c if abs(c) > 1e-300 else 1e-300; h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d; d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c; c = c if abs(c) > 1e-300 else 1e-300
        de = d * c; h *= de
        if abs(de - 1.0) < 1e-15: break
    return h

def betai(a, b, x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * betacf(a, b, x) / a
    return 1.0 - math.exp(lb) * betacf(b, a, 1 - x) / b

def t_p2(t, df): return betai(df / 2.0, 0.5, df / (df + t * t))
def f_p(F, d1, d2): return betai(d2 / 2.0, d1 / 2.0, d2 / (d2 + d1 * F)) if F > 0 else 1.0

def gammq(a, x):
    if x <= 0: return 1.0
    gl = math.lgamma(a)
    if x < a + 1:
        s = t = 1.0 / a; ap = a
        for _ in range(1000):
            ap += 1; t *= x / ap; s += t
            if abs(t) < abs(s) * 1e-15: break
        return 1.0 - s * math.exp(-x + a * math.log(x) - gl)
    b = x + 1 - a; c = 1e300; d = 1 / b; h = d
    for i in range(1, 1000):
        an = -i * (i - a); b += 2
        d = an * d + b; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = b + an / c; c = c if abs(c) > 1e-300 else 1e-300
        de = d * c; h *= de
        if abs(de - 1) < 1e-15: break
    return math.exp(-x + a * math.log(x) - gl) * h

def chi2_p(x, df): return gammq(df / 2.0, x / 2.0)
def norm_cdf(z): return 0.5 * math.erfc(-z / math.sqrt(2))
def norm_p2(z): return math.erfc(abs(z) / math.sqrt(2))

# ---------------- studentized range (R ptukey.c portu) ----------------
_XL = [0.981560634246719250690549090149, 0.904117256370474856678465866119, 0.769902674194304687036893833213,
       0.587317954286617447296702418941, 0.367831498998180193752691536644, 0.125233408511468915472441369464]
_AL = [0.047175336386511827194615961485, 0.106939325995318430960254718194, 0.160078328543346226334652529543,
       0.203167426723065921749064455810, 0.233492536538354808760849898925, 0.249147045813402785000562436043]
_XQ = [0.989400934991649932596154173450, 0.944575023073232576077988415535, 0.865631202387831743880467897712,
       0.755404408355003033895101194847, 0.617876244402643748446671764049, 0.458016777657227386342419442984,
       0.281603550779258913230460501460, 0.950125098376374401853193354250e-1]
_AQ = [0.271524594117540948517805724560e-1, 0.622535239386478928628438369944e-1, 0.951585116824927848099251076022e-1,
       0.124628971255533872052476282192, 0.149595988816576732081501730547, 0.169156519395002538189312079030,
       0.182603415044923588866763667969, 0.189450610455068496285396723208]

def wprob(w, rr, cc):
    qsqz = w * 0.5
    if qsqz >= 8.0: return 1.0
    pr = 2 * norm_cdf(qsqz) - 1
    pr = 1.0 if pr >= 1 else pr ** cc
    wincr = 2 if w > 3.0 else 3
    blb = qsqz; binc = (8.0 - qsqz) / wincr; bub = blb + binc; ein = 0.0; cc1 = cc - 1.0
    lim = math.exp(-30.0 / cc1)
    for _ in range(wincr):
        el = 0.0; a = 0.5 * (bub + blb); b = 0.5 * (bub - blb)
        for jj in range(1, 13):
            if 6 < jj: j = 12 - jj + 1; xx = _XL[j - 1]
            else: j = jj; xx = -_XL[j - 1]
            ac = a + b * xx; qe = ac * ac
            if qe > 60.0: break
            rin = norm_cdf(ac) - norm_cdf(ac - w)
            if rin >= lim:
                el += _AL[j - 1] * math.exp(-0.5 * qe) * rin ** cc1
        ein += el * (2 * b) * cc / math.sqrt(2 * math.pi)
        blb = bub; bub += binc
    pr += ein
    if pr <= math.exp(-30.0 / rr): return 0.0
    return min(1.0, pr ** rr)

def ptukey(q, k, df, rr=1):
    if q <= 0: return 0.0
    # R portu df<3'te 1e-3'e kadar hatali (df<2'de R'de tanimsiz); k=2 kesin referansina gore
    # ptukey_s her df'de <=1e-9, R portu df>=25'te <=1e-12 -> kucuk df'de integral yolu.
    if df < 25: return ptukey_s(q, k, df, rr)
    if df > 25000: return wprob(q, rr, k)
    f2 = df * 0.5
    f2lf = f2 * math.log(df) - df * math.log(2) - math.lgamma(f2)
    f21 = f2 - 1.0; ff4 = df * 0.25
    ulen = 1.0 if df <= 100 else 0.5 if df <= 800 else 0.25 if df <= 5000 else 0.125
    f2lf += math.log(ulen)
    ans = 0.0
    for i in range(1, 51):
        ot = 0.0; twa1 = (2 * i - 1) * ulen
        for jj in range(1, 17):
            if 8 < jj:
                j = jj - 9; u = twa1 + _XQ[j] * ulen
                t1 = f2lf + f21 * math.log(u) - u * ff4
            else:
                j = jj - 1; u = twa1 - _XQ[j] * ulen
                t1 = f2lf + f21 * math.log(u) - u * ff4
            if t1 >= -30.0:
                ot += wprob(q * math.sqrt(u * 0.5), rr, k) * _AQ[j] * math.exp(t1)
        if i * ulen >= 1.0 and ot <= 1e-14: break
        ans += ot
    return min(1.0, ans)

def ptukey_s(q, k, df, rr=1, m=60):
    # Kucuk df icin (R ptukey df<2'de tanimsiz): s = sqrt(chi2_df/df) uzerinden integral.
    # f(s) = 2 (df/2)^(df/2) s^(df-1) exp(-df s^2/2) / Gamma(df/2); df>=1 icin s=0'da tekillik yok.
    # wprob(q s) = 1 when q s >= 16, so the tail beyond that point is the closed-form gammq term.
    if q <= 0: return 0.0
    ust = min(16.0 / q, 1.0 + 12.0 / math.sqrt(df))
    lc = math.log(2.0) + 0.5 * df * math.log(0.5 * df) - math.lgamma(0.5 * df)
    h = ust / m; top = 0.0
    for i in range(m):
        orta = (i + 0.5) * h; yar = 0.5 * h
        for j in range(8):
            for x in (-_XQ[j], _XQ[j]):
                s = orta + yar * x
                top += _AQ[j] * yar * wprob(q * s, rr, k) * math.exp(lc + (df - 1) * math.log(s) - 0.5 * df * s * s)
    top += gammq(0.5 * df, 0.5 * df * ust * ust)
    return min(1.0, top)

_QC = {}
def qtukey(p, k, df):
    key = (round(p, 12), k, round(df, 9))
    if key in _QC: return _QC[key]
    lo, hi = 0.0, 100.0
    for _ in range(45):
        m = (lo + hi) / 2
        if ptukey(m, k, df) < p: lo = m
        else: hi = m
    _QC[key] = (lo + hi) / 2
    return _QC[key]

# ---------------- temel ----------------
def ort(v): return sum(v) / len(v)
def var(v):
    m = ort(v); return sum((x - m) ** 2 for x in v) / (len(v) - 1)

def sirala(v):
    # ortalama sira + baglar terimi sum(t^3 - t)
    idx = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); T = 0.0; i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and v[idx[j + 1]] == v[idx[i]]: j += 1
        for k in range(i, j + 1): r[idx[k]] = (i + j) / 2.0 + 1
        t = j - i + 1; T += t ** 3 - t; i = j + 1
    return r, T

# ---------------- varyans homojenligi ----------------
def levene(gr, merkez='ort'):
    z = []
    for g in gr:
        c = ort(g) if merkez == 'ort' else sorted(g)[len(g) // 2] if len(g) % 2 else sum(sorted(g)[len(g) // 2 - 1:len(g) // 2 + 1]) / 2
        z.append([abs(x - c) for x in g])
    a = anova(z)
    return {'F': a['F'], 'df1': a['df1'], 'df2': a['df2'], 'p': a['p']}

# ---------------- ANOVA ailesi ----------------
def anova(gr):
    k = len(gr); N = sum(len(g) for g in gr); G = sum(sum(g) for g in gr) / N
    ssb = sum(len(g) * (ort(g) - G) ** 2 for g in gr)
    ssw = sum(sum((x - ort(g)) ** 2 for x in g) for g in gr)
    df1, df2 = k - 1, N - k
    msb, msw = ssb / df1, (ssw / df2 if df2 > 0 else float('nan'))
    F = msb / msw if msw > 0 else float('inf')
    sst = ssb + ssw
    return {'ssb': ssb, 'ssw': ssw, 'sst': sst, 'df1': df1, 'df2': df2, 'msb': msb, 'msw': msw, 'F': F,
            'p': f_p(F, df1, df2) if math.isfinite(F) else 0.0,
            'eta2': ssb / sst if sst > 0 else None,
            'omega2': (ssb - df1 * msw) / (sst + msw) if sst + msw > 0 else None}

def welch(gr):
    if any(len(g) < 2 for g in gr): return None  # n=1 grubun varyansi tanimsiz
    k = len(gr); n = [len(g) for g in gr]; m = [ort(g) for g in gr]; v = [var(g) for g in gr]
    if any(x <= 0 for x in v): return None
    w = [n[i] / v[i] for i in range(k)]; W = sum(w)
    mw = sum(w[i] * m[i] for i in range(k)) / W
    A = sum(w[i] * (m[i] - mw) ** 2 for i in range(k)) / (k - 1)
    lam = sum((1 - w[i] / W) ** 2 / (n[i] - 1) for i in range(k))
    F = A / (1 + 2 * (k - 2) * lam / (k * k - 1))
    df2 = (k * k - 1) / (3 * lam)
    return {'F': F, 'df1': k - 1, 'df2': df2, 'p': f_p(F, k - 1, df2)}

def brown_forsythe(gr):
    if any(len(g) < 2 for g in gr): return None
    k = len(gr); n = [len(g) for g in gr]; N = sum(n); m = [ort(g) for g in gr]; v = [var(g) for g in gr]
    G = sum(n[i] * m[i] for i in range(k)) / N
    ssb = sum(n[i] * (m[i] - G) ** 2 for i in range(k))
    d = [(1 - n[i] / N) * v[i] for i in range(k)]; D = sum(d)
    if D <= 0: return None
    F = ssb / D
    df2 = 1.0 / sum((d[i] / D) ** 2 / (n[i] - 1) for i in range(k))
    return {'F': F, 'df1': k - 1, 'df2': df2, 'p': f_p(F, k - 1, df2)}

# ---------------- post-hoc ----------------
def tukey(gr):
    a = anova(gr); k = len(gr); R = {}
    for i in range(k):
        for j in range(i + 1, k):
            fark = ort(gr[i]) - ort(gr[j])
            se = math.sqrt(a['msw'] * (1.0 / len(gr[i]) + 1.0 / len(gr[j])))
            qs = abs(fark) / (se / math.sqrt(2))
            qc = qtukey(0.95, k, a['df2']) / math.sqrt(2)
            R[(i, j)] = {'fark': fark, 'se': se, 'p': 1 - ptukey(qs, k, a['df2']),
                         'alt': fark - qc * se, 'ust': fark + qc * se}
    return R

def games_howell(gr):
    k = len(gr); R = {}
    for i in range(k):
        for j in range(i + 1, k):
            ni, nj = len(gr[i]), len(gr[j])
            if ni < 2 or nj < 2 or var(gr[i]) + var(gr[j]) <= 0:  # varyans tanimsiz ya da iki grupta da sifir
                R[(i, j)] = {'fark': ort(gr[i]) - ort(gr[j]), 'se': None, 'df': None, 'p': None, 'alt': None, 'ust': None}; continue
            vi, vj = var(gr[i]) / ni, var(gr[j]) / nj
            fark = ort(gr[i]) - ort(gr[j]); se = math.sqrt(vi + vj)
            df = (vi + vj) ** 2 / (vi * vi / (ni - 1) + vj * vj / (nj - 1))
            qs = abs(fark) / (se / math.sqrt(2))
            qc = qtukey(0.95, k, df) / math.sqrt(2)
            R[(i, j)] = {'fark': fark, 'se': se, 'df': df, 'p': 1 - ptukey(qs, k, df),
                         'alt': fark - qc * se, 'ust': fark + qc * se}
    return R

# ---------------- parametrik olmayan ----------------
def kruskal(gr):
    tum = [x for g in gr for x in g]; N = len(tum); r, T = sirala(tum)
    Rs, s = [], 0
    for g in gr: Rs.append(sum(r[s:s + len(g)])); s += len(g)
    H = 12.0 / (N * (N + 1)) * sum(Rs[i] ** 2 / len(gr[i]) for i in range(len(gr))) - 3 * (N + 1)
    C = 1 - T / (N ** 3 - N)
    H = H / C if C > 0 else float('nan')
    df = len(gr) - 1
    return {'H': H, 'df': df, 'p': chi2_p(H, df), 'ort_sira': [Rs[i] / len(gr[i]) for i in range(len(gr))],
            'N': N, 'T': T, 'eps2': H / (N - 1) if N > 1 else None}

def dunn(gr):
    kw = kruskal(gr); N, T = kw['N'], kw['T']; k = len(gr); m = k * (k - 1) / 2.0; R = {}
    c = N * (N + 1) / 12.0 - T / (12.0 * (N - 1))
    for i in range(k):
        for j in range(i + 1, k):
            st = kw['ort_sira'][i] - kw['ort_sira'][j]
            se = math.sqrt(c * (1.0 / len(gr[i]) + 1.0 / len(gr[j])))
            z = st / se; p = norm_p2(z)
            R[(i, j)] = {'stat': st, 'se': se, 'z': z, 'p': p, 'p_adj': min(1.0, p * m)}
    return R

# ---------------- kategorik r x c ----------------
def rxc(tab):
    # tab: satir listeleri (gozlenen sayilar); bos satir/sutun disarida birakilmali
    r, c = len(tab), len(tab[0])
    rs = [sum(s) for s in tab]; cs = [sum(tab[i][j] for i in range(r)) for j in range(c)]; N = float(sum(rs))
    E = [[rs[i] * cs[j] / N for j in range(c)] for i in range(r)]
    chi2 = sum((tab[i][j] - E[i][j]) ** 2 / E[i][j] for i in range(r) for j in range(c))
    lr = 2 * sum(tab[i][j] * math.log(tab[i][j] / E[i][j]) for i in range(r) for j in range(c) if tab[i][j] > 0)
    df = (r - 1) * (c - 1); el = [E[i][j] for i in range(r) for j in range(c)]
    return {'chi2': chi2, 'df': df, 'p': chi2_p(chi2, df), 'lr': lr, 'lr_p': chi2_p(lr, df),
            'cramer_v': math.sqrt(chi2 / (N * (min(r, c) - 1))) if min(r, c) > 1 else None,
            'emin': min(el), 'e5_oran': sum(1 for e in el if e < 5) / float(len(el)), 'N': N}

def ffh_rxc(tab, limit=30000000):
    # R x C Fisher-Freeman-Halton kesin testi (SPSS CROSSTABS /METHOD=EXACT ile ayni tanim):
    # marjinaller sabit, P(tablo) = prod(r_i!) prod(c_j!) / (N! prod n_ij!);
    # p = olasiligi gozlenen tablonunkinden buyuk olmayan tum tablolarin olasilik toplami.
    # Sutun sutun dinamik programlama: durum = kalan satir toplamlari, her durumda
    # kismi log-agirlik -> yol sayisi tutulur (esit agirlikli yollar birlesir).
    # Satirlar kucuk boyut olacak sekilde cevrilir, en buyuk sutun en sona (belirlenmis) konur.
    # Is miktari limiti asarsa None (SPSS de TIMER ile durur).
    tab = [[int(x) for x in s] for s in tab]
    tab = [s for s in tab if sum(s) > 0]
    if not tab: return None
    tab = [list(k) for k in zip(*tab)]; tab = [s for s in tab if sum(s) > 0]
    tab = [list(k) for k in zip(*tab)]
    if len(tab) < 2 or len(tab[0]) < 2: return 1.0
    if len(tab) > len(tab[0]): tab = [list(k) for k in zip(*tab)]
    r = len(tab); rs = [sum(s) for s in tab]
    cols = sorted(([tab[i][j] for i in range(r)] for j in range(len(tab[0]))), key=sum)
    cs = [sum(c) for c in cols]; N = sum(rs)
    lf = [math.lgamma(k + 1) for k in range(N + 1)]
    sabit = sum(lf[x] for x in rs) + sum(lf[x] for x in cs) - lf[N]
    esik = sabit - sum(lf[x] for c in cols for x in c) + math.log1p(1e-7)
    def bolus(t, ust):
        kalan = [sum(ust[i:]) for i in range(len(ust))] + [0]; out = []
        def g(i, t, xs):
            if i == len(ust) - 1:
                if t <= ust[i]: out.append(xs + [t])
                return
            for x in range(max(0, t - kalan[i + 1]), min(ust[i], t) + 1): g(i + 1, t - x, xs + [x])
        g(0, t, []); return out
    durum = {tuple(rs): {0.0: 1.0}}; is_ = 0
    for t in cs[:-1]:
        yeni = {}
        for kal, d in durum.items():
            for xs in bolus(t, kal):
                is_ += len(d)
                if is_ > limit: return None
                kal2 = tuple(a - b for a, b in zip(kal, xs)); w = -sum(lf[x] for x in xs)
                h = yeni.setdefault(kal2, {})
                for v, n in d.items():
                    k = round(v + w, 9); h[k] = h.get(k, 0.0) + n
        durum = yeni
    top = 0.0
    for kal, d in durum.items():
        w = sabit - sum(lf[x] for x in kal)
        for v, n in d.items():
            if v + w <= esik: top += n * math.exp(v + w)
    return min(1.0, top)

# ---------------- coklu karsilastirma ----------------
def holm(p):
    # Holm (1979) adim adim azalan Bonferroni, R p.adjust(method='holm') ile ayni.
    # None degerler (p verilmeyen satirlar) sayilmaz ve None kalir; giris sirasi korunur.
    idx = sorted((i for i, x in enumerate(p) if x is not None), key=lambda i: p[i])
    m = len(idx); out = [None] * len(p); en = 0.0
    for r, i in enumerate(idx):
        en = max(en, min(1.0, (m - r) * p[i])); out[i] = en
    return out


# ---------------- Spearman p (R cor.test kurali; jamovi kipi) ----------------
# R: baglar yoksa ve n<1290 ise S = sum d^2 istatistiginin kesin dagilimi (AS 89, Best ve Roberts 1975): n<=9 tam sayim,
# daha buyuk n'de Edgeworth serisi. Bag varsa t yaklasimi (SPSS ile ayni). SPSS her zaman t yaklasimini kullanir.
_PRHO = {}
def _prho_dagilim(n):
    if n not in _PRHO:
        import itertools
        say = {}
        for p in itertools.permutations(range(n)):
            s = sum((i - p[i]) ** 2 for i in range(n)); say[s] = say.get(s, 0) + 1
        _PRHO[n] = say
    return _PRHO[n]

def prho(n, is_, alt):
    # alt=True: P[S < is], alt=False: P[S >= is]
    pv = 0.0 if alt else 1.0
    if n <= 1 or is_ <= 0: return pv
    if is_ > n * (n * n - 1) / 3.0: return 1 - pv
    if n <= 9:
        D = _prho_dagilim(n); top = float(sum(D.values()))
        ust = sum(c for s, c in D.items() if s >= is_)
        return (top - ust) / top if alt else ust / top
    c1, c2, c3, c4, c5, c6 = 0.2274, 0.2531, 0.1745, 0.0758, 0.1033, 0.3932
    c7, c8, c9, c10, c11, c12 = 0.0879, 0.0151, 0.0072, 0.0831, 0.0131, 4.6e-4
    js = is_ + (is_ % 2)  # S hep cift: R (prho.c) tek is'i bir ustteki cifte yuvarlar
    b = 1.0 / n
    x = (6 * (js - 1) * b / (n * n - 1) - 1) * math.sqrt(1 / b - 1)
    y = x * x
    u = x * b * (c1 + b * (c2 + c3 * b) + y * (-c4 + b * (c5 + c6 * b) - y * b * (c7 + c8 * b - y * (c9 - c10 * b + y * b * (c11 - c12 * y)))))
    y = u / math.exp(y / 2)
    pv = (-y if alt else y) + (norm_cdf(x) if alt else 1 - norm_cdf(x))
    return min(1.0, max(0.0, pv))

def spearman_p_r(rho, n, bag):
    """R cor.test(method='spearman') iki yonlu p. rho: siralarda Pearson; bag: x ya da y'de bag var mi."""
    if bag or n >= 1290:
        if abs(rho) >= 1: return 0.0
        return t_p2(rho * math.sqrt((n - 2) / (1 - rho * rho)), n - 2)
    q = (n ** 3 - n) * (1 - rho) / 6.0
    if q > (n ** 3 - n) / 6.0:
        p = prho(n, round(q - 1), False)
    else:
        p = prho(n, round(q) + 2, True)
    return min(2 * p, 1.0)

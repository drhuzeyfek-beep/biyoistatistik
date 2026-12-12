# -*- coding: utf-8 -*-
# Sagkalim analizi icin saf Python hesaplari (SPSS gerektirmez). sagkalim.py --dogrula bunlarla SPSS'i denetler.
#   km        : Kaplan-Meier (olay zamaninda risk altindaki n, olay sayisi, S(t), Greenwood standart hatasi)
#   medyan    : S(t) <= 0.5 olan ilk olay zamani; standart hata SPSS KM ile ayni yaklasim (asagida)
#   s_zamanda : belirli bir zamandaki S(t) ve standart hata; log(-log) donusumlu %95 GA
#   logrank   : k grup icin log-rank (Mantel-Cox) ki-kare testi
#   cox       : Cox orantili hazard modeli, baglarda Breslow yaklasimi (SPSS COXREG ile ayni), Newton-Raphson;
#               istenirse secilen sutunlar icin zamana bagli x*ln(t) terimi (orantili hazard varsayimi sinamasi)
# Olay: olay=1, sansur=0. Zaman > 0.
import math
from istat import chi2_p, norm_p2

Z975 = 1.959963984540054


def km(t, e):
    """Doner: [{'t','n','d','c','S','se'}] her farkli zaman icin (olaysiz zamanlar da, sansur sayisiyla)."""
    zam = sorted(set(t))
    S, gw = 1.0, 0.0
    out = []
    for z in zam:
        n = sum(1 for x in t if x >= z)
        d = sum(1 for x, y in zip(t, e) if x == z and y == 1)
        c = sum(1 for x, y in zip(t, e) if x == z and y == 0)
        if d:
            S *= 1.0 - d / float(n)
            gw += d / float(n * (n - d)) if n > d else float('inf')
        se = S * math.sqrt(gw) if S > 0 and gw != float('inf') else 0.0
        out.append({'t': z, 'n': n, 'd': d, 'c': c, 'S': S, 'se': se})
    return out


def s_zamanda(tablo, z):
    """z anindaki S ve SE (z'den kucuk/esit son zamanin degeri); z ilk zamandan onceyse S=1."""
    S, se = 1.0, 0.0
    for r in tablo:
        if r['t'] <= z:
            S, se = r['S'], r['se']
        else:
            break
    return S, se


def loglog_ga(S, se):
    """log(-log S) donusumlu %95 GA (Kalbfleisch-Prentice); S 0 ya da 1 ise tanimsiz."""
    if not (0 < S < 1) or se <= 0:
        return None, None
    v = se / (S * abs(math.log(S)))
    a = math.log(-math.log(S))
    return math.exp(-math.exp(a + Z975 * v)), math.exp(-math.exp(a - Z975 * v))


def medyan(tablo, kural='<='):
    """S(t) <= 0.5 olan ilk zaman (kural '<' ise S < 0.5). Ulasilmadiysa None."""
    for r in tablo:
        if r['d'] and (r['S'] <= 0.5 + 1e-12 if kural == '<=' else r['S'] < 0.5 - 1e-12):
            return r['t']
    return None



# ---- R survival (jamovi) kurali: medyan ve %95 GA ----
# survival 3.8 print/summary(survfit)$table (survmean icindeki minmin): medyan, S'nin 0.5'e (tolerans sqrt(eps)) inip
# altinda kaldigi ilk zaman; S tam 0.5'e esitse ve sonra daha da dusuyorsa o zaman ile S'nin 0.5'in altina indigi ilk
# zamanin ortasi. GA: log(-log) guven bantlarina (alt ve ust S) ayni kural (Brookmeyer-Crowley turu). Ulasilmayan sinir None.
R_TOL = math.sqrt(2.220446049250313e-16)


def _minmin(y, x):
    k = [(a, b) for a, b in zip(x, y) if b is not None and b < 0.5 + R_TOL]
    if not k:
        return None
    if abs(k[0][1] - 0.5) < R_TOL:
        alt = [a for a, b in k if b < k[0][1]]
        if alt:
            return (k[0][0] + alt[0]) / 2.0
    return k[0][0]


def medyan_r(tablo):
    """km() tablosundan R kuraliyla (medyan, GA alt, GA ust)."""
    x = [r['t'] for r in tablo]
    alt, ust = [], []
    for r in tablo:
        if r['S'] >= 1.0 or r['S'] <= 0.0:
            a = u = None
        else:
            a, u = loglog_ga(r['S'], r['se'])
        alt.append(a); ust.append(u)
    return _minmin([r['S'] for r in tablo], x), _minmin(alt, x), _minmin(ust, x)


def medyan_se(tablo, med):
    """SPSS KM medyan standart hatasi: se(S(med)) / f(med), f yerel yogunluk tahmini
    (S'nin 0.5+0.05 ve 0.5-0.05 seviyelerini gectigi zamanlar arasindaki egim). Tanimsizsa None.
    SPSS 27 KM ciktisiyla birebir ayni oldugu goruldu (Freireich 6-MP: 5.2554, plasebo: 1.6690)."""
    if med is None:
        return None
    S_m, se_m = s_zamanda(tablo, med)
    olay = [r for r in tablo if r['d']]
    u = [r['t'] for r in olay if r['S'] >= 0.55 - 1e-12]
    l = [r['t'] for r in olay if r['S'] <= 0.45 + 1e-12]
    if not u or not l:
        return None
    uu, ll = max(u), min(l)
    Su, Sl = s_zamanda(tablo, uu)[0], s_zamanda(tablo, ll)[0]
    if ll == uu or Su == Sl:
        return None
    f = (Su - Sl) / (ll - uu)
    return se_m / f if f > 0 else None


def logrank(t, e, g):
    """g: grup kodlari. Doner {'ki2','df','p','O':{g:..},'E':{g:..}}"""
    gr = sorted(set(g))
    k = len(gr)
    O = [0.0] * k; E = [0.0] * k
    V = [[0.0] * k for _ in range(k)]
    for z in sorted(set(x for x, y in zip(t, e) if y == 1)):
        n_g = [sum(1 for x, h in zip(t, g) if x >= z and h == c) for c in gr]
        d_g = [sum(1 for x, y, h in zip(t, e, g) if x == z and y == 1 and h == c) for c in gr]
        n, d = float(sum(n_g)), float(sum(d_g))
        for i in range(k):
            O[i] += d_g[i]; E[i] += d * n_g[i] / n
            if n > 1:
                for j in range(k):
                    V[i][j] += d * (n - d) / (n - 1) * (n_g[i] / n) * ((1.0 if i == j else 0.0) - n_g[j] / n)
    m = k - 1
    u = [O[i] - E[i] for i in range(m)]
    Vi = ters([r[:m] for r in V[:m]])
    ki2 = sum(u[i] * Vi[i][j] * u[j] for i in range(m) for j in range(m))
    return {'ki2': ki2, 'df': m, 'p': chi2_p(ki2, m), 'O': dict(zip(gr, O)), 'E': dict(zip(gr, E))}


def ters(A):
    n = len(A)
    M = [list(map(float, r)) + [1.0 if i == j else 0.0 for j in range(n)] for i, r in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-14:
            raise ValueError('tekil matris')
        M[c], M[p] = M[p], M[c]
        pv = M[c][c]
        M[c] = [x / pv for x in M[c]]
        for r in range(n):
            if r != c and M[r][c] != 0:
                f = M[r][c]
                M[r] = [a - f * b for a, b in zip(M[r], M[c])]
    return [r[n:] for r in M]


def cox(t, e, X, td=(), maks_iter=100, tol=1e-10):
    """Breslow baglari. X: [[x1..xp]] (her hasta bir satir). td: x*ln(t) terimi eklenecek X sutunlari.
    Doner {'b','se','z','p','HR','alt','ust','LL0','LL','ki2_lr','iter','yakinsadi'} ya da hata."""
    n = len(t)
    p0 = len(X[0]) if X else 0
    p = p0 + len(td)
    olay_z = sorted(set(x for x, y in zip(t, e) if y == 1))
    # olay zamani basina: risk kumesi indeksleri, olaylilar
    bloklar = []
    for z in olay_z:
        R = [i for i in range(n) if t[i] >= z]
        D = [i for i in range(n) if t[i] == z and e[i] == 1]
        lz = math.log(z) if td else 0.0
        Z = {i: X[i] + [X[i][c] * lz for c in td] for i in R}
        bloklar.append((R, D, Z))

    def degerlendir(b):
        LL = 0.0; U = [0.0] * p; I = [[0.0] * p for _ in range(p)]
        for R, D, Z in bloklar:
            d = len(D)
            eta = {i: sum(bj * zj for bj, zj in zip(b, Z[i])) for i in R}
            mx = max(eta.values())
            w = {i: math.exp(eta[i] - mx) for i in R}
            s0 = sum(w.values())
            s1 = [sum(w[i] * Z[i][a] for i in R) for a in range(p)]
            s2 = [[sum(w[i] * Z[i][a] * Z[i][c] for i in R) for c in range(p)] for a in range(p)]
            LL += sum(eta[i] for i in D) - d * (math.log(s0) + mx)
            for a in range(p):
                U[a] += sum(Z[i][a] for i in D) - d * s1[a] / s0
                for c in range(p):
                    I[a][c] += d * (s2[a][c] / s0 - s1[a] * s1[c] / (s0 * s0))
        return LL, U, I

    b = [0.0] * p
    LL0, U, I = degerlendir(b)
    LL = LL0
    yak = False
    it = 0
    for it in range(1, maks_iter + 1):
        Ii = ters(I)
        adim = [sum(Ii[a][c] * U[c] for c in range(p)) for a in range(p)]
        yarim = 1.0
        while True:
            yb = [bi + yarim * s for bi, s in zip(b, adim)]
            LLy, Uy, Iy = degerlendir(yb)
            if LLy >= LL - 1e-12 or yarim < 1e-6:
                break
            yarim /= 2
        degisim = max(abs(x - y) for x, y in zip(yb, b))
        b, LL, U, I = yb, LLy, Uy, Iy
        if degisim < tol and abs(LLy - LL) < 1e-12 or degisim < tol:
            yak = True
            break
    Ii = ters(I)
    se = [math.sqrt(Ii[a][a]) if Ii[a][a] > 0 else float('nan') for a in range(p)]
    z = [bi / s if s == s and s > 0 else float('nan') for bi, s in zip(b, se)]
    return {'b': b, 'se': se, 'wald': [x * x for x in z], 'p': [norm_p2(x) for x in z],
            'HR': [math.exp(x) for x in b], 'alt': [math.exp(x - Z975 * s) for x, s in zip(b, se)],
            'ust': [math.exp(x + Z975 * s) for x, s in zip(b, se)],
            'LL0': LL0, 'LL': LL, 'ki2_lr': 2 * (LL - LL0), 'iter': it, 'yakinsadi': yak, 'kovaryans': Ii}


def skor_testi(t, e, X):
    """Genel skor (log-rank benzeri) ki-kare testi, b=0'da: U' I^-1 U (SPSS 'Overall (score)')."""
    n = len(t); p = len(X[0])
    U = [0.0] * p; I = [[0.0] * p for _ in range(p)]
    for z in sorted(set(x for x, y in zip(t, e) if y == 1)):
        R = [i for i in range(n) if t[i] >= z]
        D = [i for i in range(n) if t[i] == z and e[i] == 1]
        d = len(D); s0 = float(len(R))
        s1 = [sum(X[i][a] for i in R) for a in range(p)]
        for a in range(p):
            U[a] += sum(X[i][a] for i in D) - d * s1[a] / s0
            for c in range(p):
                I[a][c] += d * (sum(X[i][a] * X[i][c] for i in R) / s0 - s1[a] * s1[c] / (s0 * s0))
    Ii = ters(I)
    ki2 = sum(U[a] * Ii[a][c] * U[c] for a in range(p) for c in range(p))
    return {'ki2': ki2, 'df': p, 'p': chi2_p(ki2, p)}

# -*- coding: utf-8 -*-
# Eslestirilmis (tekrarli olcum) testlerin hesaplari; yan etkisiz, SPSS gerektirmez (eslesik_birim_test ile sinanir).
# eslestirilmis_t, wilcoxon (isaretli sira), mcnemar_kesin, bowker, tekrarli_anova (+Mauchly, Greenhouse-Geisser),
# friedman (+Kendall W, Dunn-Bonferroni), cochran (+Bonferroni ikili).
import math, itertools
from istat import betai, t_p2, f_p, chi2_p, norm_p2, norm_cdf, ort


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
    # Noncentral t dagilim fonksiyonu (Lenth 1989, AS 243); karsilastirma.py ile ayni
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
    lo, hi = t - 40.0, t + 40.0
    for _ in range(200):
        m = (lo + hi) / 2
        if nct_cdf(t, df, m) > hedef: lo = m
        else: hi = m
    return (lo + hi) / 2


def ss(v):
    m = ort(v); return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def sira(v):
    """Ortalama sira (baglar ortalanir) ve bag duzeltme toplami sum(t^3 - t)."""
    o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0; T = 0.0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[o[j + 1]] == v[o[i]]: j += 1
        for k in range(i, j + 1): r[o[k]] = (i + j) / 2.0 + 1
        t = j - i + 1; T += t ** 3 - t; i = j + 1
    return r, T


def eslestirilmis_t(x1, x2):
    """fark = x2 - x1 (sonraki - onceki)."""
    d = [b - a for a, b in zip(x1, x2)]; n = len(d); m = ort(d); s = ss(d); se = s / math.sqrt(n); df = n - 1
    R = {'fark': m, 'fark_ss': s, 'se': se, 'df': df}
    R['t'] = m / se if se > 0 else float('nan')
    R['p'] = t_p2(R['t'], df) if se > 0 else float('nan')
    tc = t_kantil(0.975, df); R['ga_alt'], R['ga_ust'] = m - tc * se, m + tc * se
    if se > 0:
        R['d'] = m / s
        R['d_alt'], R['d_ust'] = ncp_coz(R['t'], df, 0.975) / math.sqrt(n), ncp_coz(R['t'], df, 0.025) / math.sqrt(n)
        # SPSS (27+) eslestirilmis orneklemde Hedges duzeltme carpanini 2(n-1) serbestlik derecesiyle hesaplar
        v = 2.0 * df; J = math.exp(math.lgamma(v / 2.0) - math.log(math.sqrt(v / 2.0)) - math.lgamma((v - 1) / 2.0))
        R['J'] = J; R['g'], R['g_alt'], R['g_ust'] = R['d'] * J, R['d_alt'] * J, R['d_ust'] * J
    return R


def wilcoxon(x1, x2):
    """Wilcoxon isaretli sira: sifir farklar atilir, baglar ortalama sira, bag duzeltmeli Z (SPSS ile ayni)."""
    # farklar 10 ondaliga yuvarlanir: 8.1-7.5 ile 9.3-8.7 kayan noktada farkli cikmasin (SPSS bunlari bag sayar)
    d = [round(b - a, 10) for a, b in zip(x1, x2) if b != a]; n0 = len(d)
    R = {'n_sifir': len(x1) - n0, 'n_neg': sum(1 for v in d if v < 0), 'n_poz': sum(1 for v in d if v > 0)}
    if n0 == 0:
        R.update(Z=float('nan'), p=float('nan')); return R
    r, T = sira([abs(v) for v in d])
    wp = sum(ri for ri, v in zip(r, d) if v > 0); wn = sum(ri for ri, v in zip(r, d) if v < 0)
    mu = n0 * (n0 + 1) / 4.0; var = n0 * (n0 + 1) * (2 * n0 + 1) / 24.0 - T / 48.0
    R.update(W_poz=wp, W_neg=wn)
    R['Z'] = (min(wp, wn) - mu) / math.sqrt(var) if var > 0 else float('nan')
    R['p'] = norm_p2(R['Z']) if var > 0 else float('nan')
    R['r'] = abs(R['Z']) / math.sqrt(len(x1)) if var > 0 else float('nan')
    return R


def mcnemar_kesin(b, c):
    m = b + c
    if m == 0: return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.exp(math.lgamma(m + 1) - math.lgamma(i + 1) - math.lgamma(m - i + 1) - m * math.log(2)) for i in range(k + 1)))


def bowker(tab):
    m = len(tab); chi = 0.0; df = 0
    for i in range(m):
        for j in range(i + 1, m):
            s = tab[i][j] + tab[j][i]
            if s > 0: chi += (tab[i][j] - tab[j][i]) ** 2 / float(s); df += 1
    return chi, df, (chi2_p(chi, df) if df > 0 else None)


# --- kucuk dogrusal cebir (Mauchly) ---
def matmul(A_, B_): return [[sum(A_[i][k] * B_[k][j] for k in range(len(B_))) for j in range(len(B_[0]))] for i in range(len(A_))]
def tr(A_): return [list(r) for r in zip(*A_)]


def det(M):
    M = [list(r) for r in M]; n = len(M); dt = 1.0
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-300: return 0.0
        if p != c: M[c], M[p] = M[p], M[c]; dt = -dt
        dt *= M[c][c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            for k in range(c, n): M[r][k] -= f * M[c][k]
    return dt


def tekrarli_anova(X):
    """X: n x k tam veri. Tek etmenli tekrarli olcumler ANOVA + Mauchly + Greenhouse-Geisser."""
    n, k = len(X), len(X[0]); G = ort([v for r in X for v in r])
    mj = [ort([r[j] for r in X]) for j in range(k)]; mi = [ort(r) for r in X]
    ss_z = n * sum((m - G) ** 2 for m in mj); ss_k = k * sum((m - G) ** 2 for m in mi)
    ss_t = sum((v - G) ** 2 for r in X for v in r); ss_h = ss_t - ss_z - ss_k
    df1, df2 = k - 1, (k - 1) * (n - 1)
    R = {'ss_zaman': ss_z, 'ss_hata': ss_h, 'df1': df1, 'df2': df2}
    R['F'] = (ss_z / df1) / (ss_h / df2) if ss_h > 0 else float('nan')
    R['p_kd'] = f_p(R['F'], df1, df2) if ss_h > 0 else float('nan')
    R['eta2p'] = ss_z / (ss_z + ss_h) if (ss_z + ss_h) > 0 else float('nan')
    # ortonormal Helmert karsitliklari (k x (k-1)) ve S = C' Sigma C
    C = []
    for j in range(1, k):
        v = [1.0] * j + [-float(j)] + [0.0] * (k - j - 1); s = math.sqrt(sum(x * x for x in v)); C.append([x / s for x in v])
    C = tr(C)
    Sig = [[sum((r[a] - mj[a]) * (r[b] - mj[b]) for r in X) / (n - 1) for b in range(k)] for a in range(k)]
    S = matmul(matmul(tr(C), Sig), C); p_ = k - 1
    izS = sum(S[i][i] for i in range(p_)); izS2 = sum(S[i][j] * S[j][i] for i in range(p_) for j in range(p_))
    R['gg'] = izS ** 2 / (p_ * izS2) if izS2 > 0 else float('nan')
    if p_ >= 2 and izS > 0:
        W = det(S) / (izS / p_) ** p_
        R['mauchly_W'] = W
        R['mauchly_chi2'] = -((n - 1) - (2 * p_ * p_ + p_ + 2) / (6.0 * p_)) * math.log(W) if W > 0 else float('inf')
        R['mauchly_df'] = p_ * (p_ + 1) // 2 - 1
        R['mauchly_p'] = chi2_p(R['mauchly_chi2'], R['mauchly_df']) if W > 0 else 0.0
    R['p_gg'] = f_p(R['F'], df1 * R['gg'], df2 * R['gg']) if ss_h > 0 else float('nan')
    # ikili: eslestirilmis t, Bonferroni (SPSS EMMEANS COMPARE ADJ(BONFERRONI) ile ayni)
    m = k * (k - 1) // 2; R['ikili'] = {}
    for a, b in itertools.combinations(range(k), 2):
        d = [r[a] - r[b] for r in X]; sd = ss(d); se = sd / math.sqrt(n)
        p = t_p2(ort(d) / se, n - 1) if se > 0 else 1.0
        R['ikili'][(a, b)] = {'fark': ort(d), 'p_bonf': min(1.0, p * m)}
    return R


def friedman(X):
    n, k = len(X), len(X[0]); Rs = [0.0] * k; Ttop = 0.0
    for r in X:
        rr, T = sira(r); Ttop += T
        for j in range(k): Rs[j] += rr[j]
    chi = (12.0 / (n * k * (k + 1)) * sum(x * x for x in Rs) - 3.0 * n * (k + 1))
    pay = 1 - Ttop / (n * (k ** 3 - k))
    chi = chi / pay if pay > 0 else float('nan')
    R = {'chi2': chi, 'df': k - 1, 'p': chi2_p(chi, k - 1) if pay > 0 else float('nan'),
         'ort_sira': [x / n for x in Rs], 'W': chi / (n * (k - 1)) if pay > 0 else float('nan')}
    se = math.sqrt(k * (k + 1) / (6.0 * n)); m = k * (k - 1) // 2; R['ikili'] = {}
    for a, b in itertools.combinations(range(k), 2):
        z = (R['ort_sira'][a] - R['ort_sira'][b]) / se
        R['ikili'][(a, b)] = {'fark': R['ort_sira'][a] - R['ort_sira'][b], 'p_bonf': min(1.0, norm_p2(z) * m)}
    return R


def cochran(B):
    """B: n x k, 1 = basari (ilk duzey), 0 = degil."""
    n, k = len(B), len(B[0]); Cj = [sum(r[j] for r in B) for j in range(k)]; L = [sum(r) for r in B]; N = sum(L)
    pay = k * N - sum(x * x for x in L)
    Q = (k - 1) * (k * sum(c * c for c in Cj) - N * N) / float(pay) if pay > 0 else float('nan')
    R = {'Q': Q, 'df': k - 1, 'p': chi2_p(Q, k - 1) if pay > 0 else float('nan'), 'basari': Cj}
    se = math.sqrt(2.0 * pay / (n * n * k * (k - 1))) if pay > 0 else float('nan'); m = k * (k - 1) // 2; R['ikili'] = {}
    for a, b in itertools.combinations(range(k), 2):
        dfr = (Cj[a] - Cj[b]) / float(n)
        R['ikili'][(a, b)] = {'fark': dfr, 'p_bonf': min(1.0, norm_p2(dfr / se) * m) if pay > 0 else 1.0}
    return R


# ---------------- jamovi (R) kurallari: jamovi kipinde kullanilir ----------------
def _sira(v):
    s = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); T = []
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and v[s[j + 1]] == v[s[i]]: j += 1
        for k in range(i, j + 1): r[s[k]] = (i + j) / 2 + 1
        if j > i: T.append(j - i + 1)
        i = j + 1
    return r, T


def psignrank_alt(x, n):
    """P(V <= x), V: n gozlemli isaretli sira istatistigi (R psignrank)."""
    x = int(math.floor(x + 1e-7))
    if x < 0: return 0.0
    m = n * (n + 1) // 2
    if x >= m: return 1.0
    c = [0] * (m + 1); c[0] = 1
    for k in range(1, n + 1):
        for s in range(m, k - 1, -1): c[s] += c[s - k]
    return sum(c[:x + 1]) / 2.0 ** n


def wilcoxon_r(x1, x2):
    """jamovi ttestPS Wilcoxon: d = x1 - x2; sifir farklar cikarilir; n<50, sifir yok ve bag yoksa kesin (psignrank),
    degilse bag duzeltmeli normal yaklasim + sureklilik duzeltmesi (R wilcox.test). V = pozitif farklarin sira toplami."""
    d = [a - b for a, b in zip(x1, x2)]
    dd = [v for v in d if v != 0]
    n = len(dd)
    R = {'n_sifir': len(d) - n, 'n': n}
    if n == 0:
        R.update(V=None, p=None, kesin=False); return R  # tum farklar sifir: jamovi de V ve p vermez
    r, T = _sira([abs(v) for v in dd])
    V = sum(ri for ri, v in zip(r, dd) if v > 0)
    kesin = n < 50 and n == len(d) and not T
    if kesin:
        if V > n * (n + 1) / 4: p = 1 - psignrank_alt(V - 1, n)
        else: p = psignrank_alt(V, n)
        p = min(1.0, 2 * p)
    else:
        z = V - n * (n + 1) / 4
        sig = math.sqrt(n * (n + 1) * (2 * n + 1) / 24 - sum(t ** 3 - t for t in T) / 48)
        if sig == 0:
            p = None
        else:
            z = (z - (0.5 if z > 0 else (-0.5 if z < 0 else 0.0))) / sig
            p = 2 * min(norm_cdf(z), 1 - norm_cdf(z))
    R.update(V=V, p=p, kesin=kesin); return R


def durbin_conover(X):
    """jamovi anovaRMNP ikili karsilastirma (Durbin-Conover, jmv calcDurbin): duzeltmesiz p. X: satir=hasta, sutun=zaman."""
    b = len(X); k = len(X[0])
    Rij = [_sira(x)[0] for x in X]
    Rj = [sum(r[j] for r in Rij) for j in range(k)]
    A1 = sum(v * v for r in Rij for v in r)
    C1 = b * k * (k + 1) ** 2 / 4
    DF = (b - 1) * (k - 1)
    out = {}
    if A1 - C1 <= 0 or DF <= 0:
        for a in range(k):
            for c in range(a + 1, k): out[(a, c)] = {'t': None, 'p': None}
        return out
    T1 = (k - 1) / (A1 - C1) * (sum(v * v for v in Rj) - b * C1)
    ic = (2 * (A1 - C1) * b / DF) * (1 - T1 / (b * (k - 1)))
    DN = math.sqrt(ic) if ic > 0 else 0.0
    for a in range(k):
        for c in range(a + 1, k):
            if DN == 0:
                out[(a, c)] = {'t': None, 'p': None}; continue
            t = abs(Rj[a] - Rj[c]) / DN
            out[(a, c)] = {'t': t, 'p': 2 * (1 - t_cdf(t, DF))}
    return out

# -*- coding: utf-8 -*-
"""Yan etkisiz saf Python normallik fonksiyonlari.

tanimlayici.py ve karsilastirma.py bu modulu ortak kullanir.
Shapiro-Wilk: Royston (1992/1995), SPSS EXAMINE ile ayni yaklasim.
Hicbir dis kutuphane gerektirmez; import edildiginde hicbir sey calistirmaz.
"""
import math


def Phi(z):
    return 0.5 * math.erfc(-z / math.sqrt(2))


def ppf(p):  # Acklam + bir Halley duzeltmesi
    A = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    B = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01]
    C = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    D = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]

    def kuy(q):
        return (((((C[0]*q+C[1])*q+C[2])*q+C[3])*q+C[4])*q+C[5]) / ((((D[0]*q+D[1])*q+D[2])*q+D[3])*q+1)
    if p < 0.02425:
        x = kuy(math.sqrt(-2 * math.log(p)))
    elif p > 1 - 0.02425:
        x = -kuy(math.sqrt(-2 * math.log(1 - p)))
    else:
        q = p - 0.5; r = q * q
        x = (((((A[0]*r+A[1])*r+A[2])*r+A[3])*r+A[4])*r+A[5])*q / (((((B[0]*r+B[1])*r+B[2])*r+B[3])*r+B[4])*r+1)
    e = Phi(x) - p
    u = e * math.sqrt(2 * math.pi) * math.exp(x * x / 2)
    return x - u / (1 + x * u / 2)


def poly(c, u):
    return sum(ci * u ** i for i, ci in enumerate(c))


def shapiro(x):  # Royston (1992/1995), SPSS ile ayni yaklasim. Doner: (W, p) ya da None
    n = len(x)
    if n < 3 or n > 5000:
        return None
    x = sorted(x); mn = sum(x) / n
    ss = sum((v - mn) ** 2 for v in x)
    if ss <= 0:
        return None
    m = [ppf((i - 0.375) / (n + 0.25)) for i in range(1, n + 1)]
    mm = sum(v * v for v in m)
    if n == 3:
        aa = [-math.sqrt(0.5), 0.0, math.sqrt(0.5)]
    else:
        u = 1 / math.sqrt(n)
        aa = [0.0] * n
        an = m[-1] / math.sqrt(mm) + poly([0, .221157, -.147981, -2.071190, 4.434685, -2.706056], u)
        if n > 5:
            an1 = m[-2] / math.sqrt(mm) + poly([0, .042981, -.293762, -1.752461, 5.682633, -3.582633], u)
            phi = (mm - 2 * m[-1] ** 2 - 2 * m[-2] ** 2) / (1 - 2 * an ** 2 - 2 * an1 ** 2)
            aa[-1], aa[-2], k = an, an1, 2
        else:
            phi = (mm - 2 * m[-1] ** 2) / (1 - 2 * an ** 2)
            aa[-1], k = an, 1
        for i in range(k, n - k):
            aa[i] = m[i] / math.sqrt(phi)
        for i in range(k):
            aa[i] = -aa[n - 1 - i]
    W = min(1.0, sum(ai * xi for ai, xi in zip(aa, x)) ** 2 / ss)
    if W >= 1.0:
        return W, 1.0
    if n == 3:
        p = max(0.0, 6 / math.pi * (math.asin(math.sqrt(W)) - math.asin(math.sqrt(0.75))))
        return W, p
    if n <= 11:
        g = 0.459 * n - 2.273
        w = -math.log(g - math.log(1 - W))
        mu = 0.5440 - 0.39978 * n + 0.025054 * n ** 2 - 0.0006714 * n ** 3
        sg = math.exp(1.3822 - 0.77857 * n + 0.062767 * n ** 2 - 0.0020322 * n ** 3)
    else:
        L = math.log(n)
        w = math.log(1 - W)
        mu = -1.5861 - 0.31082 * L - 0.083751 * L ** 2 + 0.0038915 * L ** 3
        sg = math.exp(-0.4803 - 0.082676 * L + 0.0030302 * L ** 2)
    return W, 1 - Phi((w - mu) / sg)


def lilliefors_p(D, n):
    # Lilliefors (KS, ortalama ve SS tahminli) p degeri: Dallal-Wilkinson (1986) yaklasimi.
    # SPSS EXAMINE p<0.10 icin bu degeri birebir verir (55 yapay ornekte denendi).
    # p>=0.10 bolgesinde SPSS farkli bir enterpolasyon / .200 alt siniri kullanir:
    # orada bu deger yalnizca 'p>=0.10' karari icin kullanilmalidir.
    if n <= 100: Kd, nd = D, n
    else: Kd, nd = D * (n / 100.0) ** 0.49, 100
    return math.exp(-7.01256 * Kd ** 2 * (nd + 2.78019) + 2.99587 * Kd * math.sqrt(nd + 2.78019)
                    - 0.122119 + 0.974598 / math.sqrt(nd) + 1.67997 / nd)


def pct(x, p):  # SPSS HAVERAGE (EXAMINE varsayilani, Definition 1). x SIRALI olmali.
    # j>=n ise SPSS deger vermez (bos hucre) -> None.
    # j=0 (w<1, or. n=2'de C1) ise SPSS x(0)=x(1) kabul eder ve en kucuk degeri verir
    # (EXAMINE OXML ile n=2, p=.25 icin dogrulandi; onceki surum burada yanlislikla None donuyordu).
    n = len(x); w = (n + 1) * p; j = int(math.floor(w + 1e-9)); g = max(0.0, w - j)
    if n == 0 or j >= n: return None
    if j < 1: return x[0]
    return (1 - g) * x[j - 1] + g * x[j]


def pct7(s, q):
    """R quantile type 7 (jamovi'nin varsayilani): h = (n-1)q, dogrusal interpolasyon. s sirali olmali."""
    if not s:
        return None
    h = (len(s) - 1) * q; i = int(math.floor(h))
    return s[i] if i + 1 >= len(s) else s[i] + (h - i) * (s[i + 1] - s[i])

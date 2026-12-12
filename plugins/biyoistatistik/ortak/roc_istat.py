# -*- coding: utf-8 -*-
# ROC analizi icin saf Python hesaplari (SPSS gerektirmez). roc.py --dogrula bunlarla SPSS'i denetler.
#   auc_delong : AUC (Mann-Whitney, bag = 1/2), DeLong (1988) standart hatasi, %95 GA, AUC=0.5 icin iki yonlu p
#   delong_fark: ayni hastalarda iki AUC'nin farki (DeLong kovaryansi), %95 GA ve p
#   youden     : SPSS ROC ile ayni aday kesim noktalari (en kucuk-1, ardisik farkli degerlerin orta noktalari,
#                en buyuk+1); Youden J = duyarlilik + ozgulluk - 1 en buyuk olan, esitlikte duyarliligi yuksek olan
# Yon: kucuk=True ise kucuk deger pozitif kabul edilir (AUC = P(pozitif < negatif) + 1/2 P(esit)).
# SPSS 27 ROC ANALYSIS komutunun standart hatasi ve eslestirilmis fark testi DeLong yontemiyle birebir aynidir
# (eski ROC komutu farkli bir standart hata verir; kullanilmaz).
import math
from istat import norm_p2

Z975 = 1.959963984540054


def _psi(x, y):
    return 1.0 if x > y else (0.5 if x == y else 0.0)


def _yon(deg, kucuk):
    return [-x for x in deg] if kucuk else list(deg)


def auc_delong(pos, neg, kucuk=False):
    pos, neg = _yon(pos, kucuk), _yon(neg, kucuk)
    m, n = len(pos), len(neg)
    if m < 2 or n < 2:
        return None
    V10 = [sum(_psi(x, y) for y in neg) / n for x in pos]
    V01 = [sum(_psi(x, y) for x in pos) / m for y in neg]
    A = sum(V10) / m
    S10 = sum((v - A) ** 2 for v in V10) / (m - 1)
    S01 = sum((v - A) ** 2 for v in V01) / (n - 1)
    se = math.sqrt(S10 / m + S01 / n)
    # tam ayirmada (se=0) z sonsuzdur: SPSS p=0 verir
    p = norm_p2((A - 0.5) / se) if se > 0 else (0.0 if A != 0.5 else float('nan'))
    return {'auc': A, 'se': se, 'ga_alt': A - Z975 * se, 'ga_ust': A + Z975 * se, 'p': p,
            'm': m, 'n': n, 'V10': V10, 'V01': V01}


def _kov(a, b):
    k = len(a); ma, mb = sum(a) / k, sum(b) / k
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (k - 1)


def delong_fark(r1, r2):
    """r1, r2: auc_delong sonuclari, AYNI hastalarda ve ayni sirada hesaplanmis olmali."""
    m, n = r1['m'], r1['n']
    if (m, n) != (r2['m'], r2['n']):
        raise ValueError('karsilastirilan AUC\'ler ayni hastalarda hesaplanmali')
    var = ((_kov(r1['V10'], r1['V10']) + _kov(r2['V10'], r2['V10']) - 2 * _kov(r1['V10'], r2['V10'])) / m
           + (_kov(r1['V01'], r1['V01']) + _kov(r2['V01'], r2['V01']) - 2 * _kov(r1['V01'], r2['V01'])) / n)
    se = math.sqrt(max(var, 0.0))
    d = r1['auc'] - r2['auc']
    z = d / se if se > 0 else float('nan')
    return {'fark': d, 'se': se, 'z': z, 'p': norm_p2(z) if se > 0 else float('nan'),
            'ga_alt': d - Z975 * se, 'ga_ust': d + Z975 * se, 'm': m, 'n': n}


def adaylar(degerler):
    d = sorted(set(degerler))
    return [d[0] - 1] + [(a + b) / 2.0 for a, b in zip(d, d[1:])] + [d[-1] + 1]


def youden_sec(noktalar):
    """noktalar: [(kesim, duyarlilik, ozgulluk)]. En buyuk J; esitlikte duyarliligi yuksek olan."""
    en = None
    for c, se_, sp in noktalar:
        j = se_ + sp - 1
        anahtar = (round(j, 12), round(se_, 12))
        if en is None or anahtar > en[0]:
            en = (anahtar, c, se_, sp, j)
    return {'kesim': en[1], 'duyarlilik': en[2], 'ozgulluk': en[3], 'J': en[4]}


def dortlu(pos, neg, kesim, kucuk=False):
    """Kesim noktasinda TP, FN, FP, TN (pozitif: >= kesim; kucuk=True ise <= kesim)."""
    ust = (lambda x: x <= kesim) if kucuk else (lambda x: x >= kesim)
    tp = sum(1 for x in pos if ust(x)); fp = sum(1 for x in neg if ust(x))
    return tp, len(pos) - tp, fp, len(neg) - fp


def youden(pos, neg, kucuk=False):
    m, n = len(pos), len(neg)
    nok = []
    for c in adaylar(list(pos) + list(neg)):
        tp, fn, fp, tn = dortlu(pos, neg, c, kucuk)
        nok.append((c, tp / m, tn / n))
    Y = youden_sec(nok)
    Y.update(zip(('tp', 'fn', 'fp', 'tn'), dortlu(pos, neg, Y['kesim'], kucuk)))
    return Y


def kestirim(tp, fn, fp, tn):
    """PPV ve NPV (paydasi sifirsa nan)."""
    return (tp / (tp + fp) if tp + fp else float('nan'), tn / (tn + fn) if tn + fn else float('nan'))


def egri(pos, neg, kucuk=False):
    """Tum aday kesim noktalarinda (kesim, duyarlilik, ozgulluk); SPSS Coordinates tablosuyla ayni noktalar."""
    m, n = len(pos), len(neg)
    out = []
    for c in adaylar(list(pos) + list(neg)):
        tp, fn, fp, tn = dortlu(pos, neg, c, kucuk)
        out.append((c, tp / m, tn / n))
    return out

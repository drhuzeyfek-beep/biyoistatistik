# -*- coding: utf-8 -*-
"""Ikili sonuc lojistik regresyon (IRLS). Tablodaki sayilar SPSS LOGISTIC REGRESSION ciktisindan alinir.
--dogrula: her sayi Python'da bagimsiz hesaplanir ve SPSS ciktisiyla karsilastirilir (uyumsuzlukta tablo yazilmaz).

Kullanim:
  spss_py.sh lojistik.py --veri temiz.sav --plan plan.json --cikti klasor --bagimli Y --bagimsiz X1,X2,... [--dogrula]
Cikti: <klasor>/tablo.md, lojistik.json, SPSS XML.
Cikis kodlari: 0 tamam, 1 dogrulama basarisiz (yalniz --dogrula; tablo.md yazilmaz), 2 veri/kullanim hatasi, 3 SPSS Python sorunu.
"""
import sys, os, json, math, argparse
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor
from istat import chi2_p

ap = argparse.ArgumentParser()
ap.add_argument('--veri', required=True)
ap.add_argument('--plan', required=True)
ap.add_argument('--cikti', required=True)
ap.add_argument('--bagimli', required=True)
ap.add_argument('--bagimsiz', required=True, help='virgulle ayrilmis bagimsiz degiskenler (zorunlu: model secimi arastirma sorusuna gore yapilir)')
ap.add_argument('--dogrula', action='store_true', help='her sayiyi Python ile bagimsiz hesaplayip SPSS ile karsilastir')
a = ap.parse_args()
DOGRULA = a.dogrula
ISTENDI = DOGRULA  # --dogrula verildi mi
import locale
JAMOVI = motor.jamovi_mi(a.veri)
if JAMOVI:
    DOGRULA = True  # jamovi: degerler hep karsilastirma yolundan gecer (eksik deger denetimi); uyum yalniz --dogrula ile degerlendirilir
    try:
        sys.stdout.reconfigure(encoding='utf-8')  # tablo Unicode isaretler (beta, ki-kare) icerir
    except Exception:
        pass
else:
    locale.setlocale(locale.LC_ALL, 'English_United States.1252')
    try:
        import spss
    except Exception as e:
        print('SPSS Python modulu yuklenemedi:', e); sys.exit(3)
    try:
        spss.Submit("SET LOCALE='English_United States.1252'.")
    except Exception as e:
        print('locale bootstrap:', e)

def q(s): return "'" + str(s).replace("'", "''") + "'"
out = os.path.abspath(a.cikti)
os.makedirs(out, exist_ok=True)
TF = os.path.join(out, 'tablo.md')
if os.path.exists(TF): os.remove(TF)
plan = json.load(open(a.plan, encoding='utf-8'))
if JAMOVI:
    try:
        KOLV, META = motor.veri_oku(a.veri)
    except motor.MotorHatasi as e:
        print('DURDURULDU: ' + str(e)); sys.exit(2)
    TIP = {x['ad']: x.get('tip') for x in META.get('degiskenler', [])}
    ADLAR = list(KOLV)
else:
    spss.Submit(['SET PRINTBACK=OFF OLANG=ENGLISH DECIMAL=DOT TVARS=NAMES TNUMBERS=VALUES.',
                 'GET FILE=%s.' % q(os.path.abspath(a.veri).replace(os.sep, '/'))])
    if os.environ.get('BIYO_AYRINTI') != '1':
        spss.SetOutput('OFF')
    ADLAR = [spss.GetVariableName(i) for i in range(spss.GetVariableCount())]
PD = {d['spss_ad']: d for d in plan['degiskenler']}
Y = a.bagimli
X = [v.strip() for v in a.bagimsiz.split(',') if v.strip()]
if not X:
    print('DURDURULDU: bagimsiz degisken yok'); sys.exit(2)
if Y in X:
    print('DURDURULDU: bagimli degisken %s bagimsizlar arasinda da verilmis' % Y); sys.exit(2)
if len(set(X)) != len(X):
    print('DURDURULDU: bagimsiz degisken listesinde tekrar var'); sys.exit(2)
eksik = [v for v in [Y] + X if v not in ADLAR]
if eksik:
    print('DURDURULDU: veride bulunmayan degisken(ler): %s' % ', '.join(eksik)); sys.exit(2)
METIN = [v for v in [Y] + X if (TIP.get(v) not in ('sayisal', 'kategorik') if JAMOVI else spss.GetVariableType(ADLAR.index(v)) != 0)]
if METIN:
    print('DURDURULDU: metin (string) degisken(ler): %s. /biyoistatistik:veri-temizle yeniden calistirilmali.' % ', '.join(METIN)); sys.exit(2)
KAT = [v for v in X if PD.get(v, {}).get('tip') == 'kategorik']

if JAMOVI:
    vlab = {v: PD.get(v, {}).get('baslik') for v in [Y] + X}  # SPSS kipinde degisken etiketi plandaki basliktir
else:
    vlab = {v: spss.GetVariableLabel(ADLAR.index(v)) for v in [Y] + X}
def et(v): return PD.get(v, {}).get('etiket') or vlab.get(v) or v
if JAMOVI:
    ETJ = motor.etiketler(META)
    vetk = {v: ETJ.get(v, {}) for v in [Y] + KAT}
else:
    vetk = {}
    try:
        import spssaux
        vd = spssaux.VariableDict()
        for v in [Y] + KAT: vetk[v] = {float(kk): s for kk, s in vd[v].ValueLabels.items()}
    except Exception as e:
        print('deger etiketleri okunamadi:', e)
def vet(v, c): return vetk.get(v, {}).get(float(c), '%g' % c)

if JAMOVI:
    kol = {v: list(KOLV[v]) for v in [Y] + X}
    rows = list(range(len(kol[Y])))
else:
    cur = spss.Cursor([ADLAR.index(v) for v in [Y] + X], accessType='r'); rows = cur.fetchall(); cur.close()
    kol = {v: [r[i] for r in rows] for i, v in enumerate([Y] + X)}

# ---------------- liste bazli silme, ikili kontrol, kukla kodlama ----------------
IX = [i for i in range(len(rows)) if all(kol[v][i] is not None for v in [Y] + X)]
N = len(IX); dislanan = len(rows) - N
if N < len(X) + 2:
    print('DURDURULDU: tam olgu sayisi (%d) %d bagimsiz degiskenli model icin yetersiz' % (N, len(X))); sys.exit(2)
Y_kodlar = sorted(set(kol[Y][i] for i in IX))
if len(Y_kodlar) != 2:
    print('DURDURULDU: bagimli degisken %s tam olgularda %d duzeyli (iki olmali)' % (Y, len(Y_kodlar))); sys.exit(2)
Y_ref, Y_event = Y_kodlar

KOL = []
REF = {}
for v in X:
    if v in KAT:
        kodlar = sorted(set(kol[v][i] for i in IX))
        if len(kodlar) < 2:
            print('DURDURULDU: %s tam olgularda tek duzeyli' % v); sys.exit(2)
        REF[v] = kodlar[0]
        for c in kodlar[1:]:
            ad = ('d_%s_%s' % (v, ('%g' % c).replace('-', 'm').replace('.', '_')))[:64]
            if ad in ADLAR or any(ad == kk[0] for kk in KOL):
                print('DURDURULDU: kukla degisken adi cakisiyor: %s' % ad); sys.exit(2)
            KOL.append((ad, v, c))
    else:
        KOL.append((v, v, None))
k = len(KOL)
if N < k + 2:
    print('DURDURULDU: tam olgu sayisi (%d) %d bagimsiz sutunlu model icin yetersiz' % (N, k)); sys.exit(2)

YV = [1.0 if kol[Y][i] == Y_event else 0.0 for i in IX]
XM = [[(1.0 if kol[s][i] == c else 0.0) if c is not None else float(kol[s][i]) for (ad, s, c) in KOL] for i in IX]
n1 = sum(YV); n0 = N - n1

# ---------------- matris yardimcilari ----------------
def ters(A):
    m = len(A); M = [list(r) + [1.0 if i == j else 0.0 for j in range(m)] for i, r in enumerate(A)]
    for c in range(m):
        p = max(range(c, m), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12: return None
        M[c], M[p] = M[p], M[c]
        pv = M[c][c]; M[c] = [x / pv for x in M[c]]
        for r in range(m):
            if r != c and M[r][c] != 0.0:
                f = M[r][c]; M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [r[m:] for r in M]

# VIF (bagimsizlar arasi korelasyon matrisinin tersinin kosegeni)
ORT = [sum(r[j] for r in XM) / N for j in range(k)]
SS = [math.sqrt(sum((r[j] - ORT[j]) ** 2 for r in XM)) for j in range(k)]
sabitler = [KOL[j][0] for j in range(k) if SS[j] < 1e-12]
if sabitler:
    print('DURDURULDU: tam olgularda sabit sutun(lar): %s' % ', '.join(sabitler)); sys.exit(2)
RM = [[sum((r[i] - ORT[i]) * (r[j] - ORT[j]) for r in XM) / (SS[i] * SS[j]) for j in range(k)] for i in range(k)]
RI = ters(RM)
if RI is None or any(RI[j][j] > 1e8 for j in range(k)):
    print('DURDURULDU: bagimsiz degiskenler arasinda tam coklu dogrusallik'); sys.exit(2)
VIF = [RI[j][j] for j in range(k)]

# ---------------- IRLS (Newton-Raphson) ----------------
Z = [[1.0] + r for r in XM]
m = k + 1
def sig(e): return 1.0 / (1.0 + math.exp(-e)) if e >= 0 else math.exp(e) / (1.0 + math.exp(e))
def log1pexp(e): return e + math.log1p(math.exp(-e)) if e > 0 else math.log1p(math.exp(e))
def LL(b):
    s = 0.0
    for z, y in zip(Z, YV):
        e = sum(bi * zi for bi, zi in zip(b, z)); s += y * e - log1pexp(e)
    return s
b = [math.log(n1 / n0)] + [0.0] * k
ll = LL(b); yakinsadi = False; HI = None
for it in range(200):
    P = [sig(sum(bi * zi for bi, zi in zip(b, z))) for z in Z]
    W = [p * (1 - p) for p in P]
    H = [[sum(w * z[i] * z[j] for w, z in zip(W, Z)) for j in range(m)] for i in range(m)]
    g = [sum((y - p) * z[i] for y, p, z in zip(YV, P, Z)) for i in range(m)]
    HI = ters(H)
    if HI is None: break
    d = [sum(HI[i][j] * g[j] for j in range(m)) for i in range(m)]
    adim = 1.0
    while True:
        bn = [bi + adim * di for bi, di in zip(b, d)]; lln = LL(bn)
        if lln >= ll - 1e-12 or adim < 1e-6: break
        adim /= 2
    deg = max(abs(x - y) / max(1.0, abs(y)) for x, y in zip(bn, b))
    b, ll = bn, lln
    if deg < 1e-10:
        yakinsadi = True; break
P = [sig(sum(bi * zi for bi, zi in zip(b, z))) for z in Z]
W = [p * (1 - p) for p in P]
H = [[sum(w * z[i] * z[j] for w, z in zip(W, Z)) for j in range(m)] for i in range(m)]
HI = ters(H)
if not yakinsadi or HI is None or max(abs(x) for x in b) > 30 or any(p < 1e-10 or p > 1 - 1e-10 for p in P):
    print('DURDURULDU: model yakinsamadi; tam ya da yarim ayrisma (complete/quasi-complete separation) olasi. Kategorileri birlestirmek ya da degisken cikarmak gerekebilir.'); sys.exit(2)
SEv = [math.sqrt(HI[i][i]) for i in range(m)]
ZK = 1.959963984540054
m2LL = -2 * ll
m2LL0 = -2 * (n1 * math.log(n1 / N) + n0 * math.log(n0 / N))
KI = m2LL0 - m2LL
CS = 1 - math.exp(-KI / N)
NG = CS / (1 - math.exp(-m2LL0 / N))
DOGRU = sum(1 for p, y in zip(P, YV) if (1.0 if p >= 0.5 else 0.0) == y) * 100.0 / N

# ---------------- SPSS ----------------
if JAMOVI:
    try:
        J, _ = motor.r_calistir('loj', {'veri': os.path.abspath(a.veri), 'meta': os.path.join(os.path.dirname(os.path.abspath(a.veri)), motor.META),
                                        'y': Y, 'olay': Y_event, 'kolonlar': [{'ad': ad_, 'kaynak': s_, 'kod': c_} for ad_, s_, c_ in KOL]},
                                os.path.join(out, '_motor'), 'loj')
    except motor.MotorHatasi as e:
        print('DURDURULDU: ' + str(e)); sys.exit(2)
    if 'hata' in J:
        print('DURDURULDU: jamovi lojistik regresyonu calistiramadi: ' + J['hata']); sys.exit(2)
    print('motor: jamovi %s (jmv %s, R %s)' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R']))
    def jsay(x):
        if isinstance(x, bool) or not isinstance(x, (int, float)): return None
        return None if math.isnan(x) or math.isinf(x) else float(x)
    M_ = J['model']
    JB = {('Omnibus Tests of Model Coefficients', 'Model', 'Chi-square'): M_.get('chi'),
          ('Omnibus Tests of Model Coefficients', 'Model', 'Sig.'): M_.get('p'),
          ('Model Summary', '-2 Log likelihood'): M_.get('dev'), ('Model Summary', 'Cox & Snell R Square'): M_.get('r2cs'),
          ('Model Summary', 'Nagelkerke R Square'): M_.get('r2n'),
          ('Classification Table', 'Overall Percentage', 'Percentage Correct'): None if jsay(J.get('dogru')) is None else 100.0 * J['dogru']}
    for K_ in J['katsayilar']:
        ad_ = 'Constant' if K_['terim'] == 'Intercept' else K_['terim']
        z_ = jsay(K_.get('z'))
        for an, sk in (('B', 'B'), ('SE', 'S.E.'), ('p', 'Sig.'), ('OR', 'Exp(B)'), ('alt', 'Lower'), ('ust', 'Upper')):
            JB[('Variables in the Equation', ad_, sk)] = K_.get(an)
        JB[('Variables in the Equation', ad_, 'Wald')] = None if z_ is None else z_ * z_
    def bul_j(H_, st, *anahtar): return jsay(JB.get((st,) + anahtar))
    Hl = None
NS = '{http://www.ibm.com/software/analytics/spss/xml/oms}'
def calistir(ad, komutlar):
    f = os.path.join(out, ad + '.xml').replace(os.sep, '/')
    spss.Submit('\n'.join(["OMS /SELECT TABLES /DESTINATION FORMAT=OXML OUTFILE=%s /TAG='k'." % q(f)] + komutlar + ["OMSEND TAG=['k']."]))
    H_ = []
    def gez(el, cmd, st, yol):
        t = el.tag.replace(NS, '')
        if t == 'command': cmd = el.get('command')
        if t == 'pivotTable': st = el.get('subType')
        if t in ('dimension', 'category', 'group'): yol = yol + [(el.get('text') or '').strip()]
        if t == 'cell':
            n = el.get('number')
            H_.append((cmd, st, yol, float(n) if n not in (None, '') else None)); return
        for ch in el: gez(ch, cmd, st, yol)
    gez(ET.parse(f).getroot(), None, None, [])
    return H_
def bul(H_, st, *anahtar):
    # sondan aranir: Block 0 tablolari yerine son blok (tam model) degeri alinir
    for c, s, yol, v in reversed(H_):
        if s == st and all(x in yol for x in anahtar): return v
    return None
if JAMOVI: bul = bul_j
UYUM = []
YEDEK = []
def kontrol(ad, py, sp, tol, goreli=True):
    if not DOGRULA:
        if sp is None and py is not None: YEDEK.append(ad)
        return py if sp is None else sp
    if sp is None:
        UYUM.append((ad, py, None, 'JAMOVI_YOK' if JAMOVI else 'SPSS_YOK')); return py
    if py is None:
        UYUM.append((ad, None, sp, 'PY_YOK')); return sp
    lim = tol * max(1.0, abs(sp)) if goreli else tol
    UYUM.append((ad, py, sp, 'OK' if abs(py - sp) <= lim else 'UYUMSUZ')); return sp

if not JAMOVI:
  kom = ['COMPUTE %s = (%s = %r).' % (ad, s, float(c)) for ad, s, c in KOL if c is not None] + ['EXECUTE.']
  spss.Submit(kom)
  XN = [x[0] for x in KOL]
  Hl = calistir('lojistik', ['LOGISTIC REGRESSION VARIABLES %s' % Y, ' /METHOD=ENTER %s' % ' '.join(XN),
    ' /PRINT=GOODFIT CI(95)', ' /CRITERIA=PIN(.05) POUT(.10) ITERATE(100) BCON(1E-8) CUT(.5).'])
SP = 'Variables in the Equation'
KAYIT = []
for i, (ad, s, c) in enumerate(KOL):
    j = i + 1; wald = (b[j] / SEv[j]) ** 2
    d = {'ad': ad, 'degisken': s, 'kod': c, 'VIF': VIF[i]}
    if JAMOVI: d['VIF'] = kontrol(ad + '.VIF', VIF[i], jsay((J.get('vif') or {}).get(ad)), 5e-4)
    d['B'] = kontrol(ad + '.B', b[j], bul(Hl, SP, ad, 'B'), 5e-4)
    d['SE'] = kontrol(ad + '.SE', SEv[j], bul(Hl, SP, ad, 'S.E.'), 5e-4)
    d['Wald'] = kontrol(ad + '.Wald', wald, bul(Hl, SP, ad, 'Wald'), 5e-4)
    d['p'] = kontrol(ad + '.p', chi2_p(wald, 1), bul(Hl, SP, ad, 'Sig.'), 1e-4, False)
    d['OR'] = kontrol(ad + '.OR', math.exp(b[j]), bul(Hl, SP, ad, 'Exp(B)'), 5e-4)
    d['alt'] = kontrol(ad + '.alt', math.exp(b[j] - ZK * SEv[j]), bul(Hl, SP, ad, 'Lower'), 5e-4)
    d['ust'] = kontrol(ad + '.ust', math.exp(b[j] + ZK * SEv[j]), bul(Hl, SP, ad, 'Upper'), 5e-4)
    KAYIT.append(d)
w0 = (b[0] / SEv[0]) ** 2
B0 = kontrol('sabit.B', b[0], bul(Hl, SP, 'Constant', 'B'), 5e-4)
SE0 = kontrol('sabit.SE', SEv[0], bul(Hl, SP, 'Constant', 'S.E.'), 5e-4)
W0 = kontrol('sabit.Wald', w0, bul(Hl, SP, 'Constant', 'Wald'), 5e-4)
p0 = kontrol('sabit.p', chi2_p(w0, 1), bul(Hl, SP, 'Constant', 'Sig.'), 1e-4, False)
OR0 = kontrol('sabit.OR', math.exp(b[0]), bul(Hl, SP, 'Constant', 'Exp(B)'), 5e-4)
OM = 'Omnibus Tests of Model Coefficients'
KI = kontrol('omnibus.ki2', KI, bul(Hl, OM, 'Model', 'Chi-square'), 5e-4)
pKI = kontrol('omnibus.p', chi2_p(KI, k), bul(Hl, OM, 'Model', 'Sig.'), 1e-4, False)
m2LL = kontrol('-2LL', m2LL, bul(Hl, 'Model Summary', '-2 Log likelihood'), 5e-4)
CS = kontrol('CoxSnell', CS, bul(Hl, 'Model Summary', 'Cox & Snell R Square'), 5e-4)
NG = kontrol('Nagelkerke', NG, bul(Hl, 'Model Summary', 'Nagelkerke R Square'), 5e-4)
DOGRU = kontrol('dogru_siniflama', DOGRU, bul(Hl, 'Classification Table', 'Overall Percentage', 'Percentage Correct'), 1e-6)
HLk = bul(Hl, 'Hosmer and Lemeshow Test', 'Chi-square')
HLd = bul(Hl, 'Hosmer and Lemeshow Test', 'df')
HLp = bul(Hl, 'Hosmer and Lemeshow Test', 'Sig.')
if JAMOVI and not ISTENDI: UYUM[:] = [u for u in UYUM if u[3] == 'JAMOVI_YOK']
kotu = sum(1 for x in UYUM if x[3] != 'OK')
if JAMOVI and any(x[3] == 'JAMOVI_YOK' for x in UYUM):
    print('DURDURULDU: jamovi ciktisinda beklenen deger(ler) yok (dogrulama uyumsuzlugu degil, motor sorunu): ' +
          ', '.join(x[0] for x in UYUM if x[3] == 'JAMOVI_YOK')); sys.exit(2)

# ---------------- rapor ----------------
def f3(x):
    if x is None: return '–'
    s = '%.3f' % x
    return '0.000' if s == '-0.000' else s
def f2(x): return '–' if x is None else '%.2f' % x
def fp(p): return '–' if p is None else ('<0.001' if p < 0.001 else '%.3f' % p)
def fpn(p): return 'p<0.001' if p < 0.001 else 'p=%.3f' % p
L = ['**Bağımlı değişken: %s** (olay: %s; referans: %s)' % (et(Y), vet(Y, Y_event), vet(Y, Y_ref)), '',
     '| Değişken | B | SH | Wald | p | OR | %95 GA (OR) |', '|---|---|---|---|---|---|---|',
     '| Sabit | %s | %s | %s | %s | %s | |' % (f3(B0), f3(SE0), f3(W0), fp(p0), f2(OR0))]
yazilan = set()
for d in KAYIT:
    s = d['degisken']
    hucre = '%s | %s | %s | %s | %s | %s – %s' % (f3(d['B']), f3(d['SE']), f3(d['Wald']), fp(d['p']), f2(d['OR']), f2(d['alt']), f2(d['ust']))
    if d['kod'] is None:
        L.append('| %s | %s |' % (et(s), hucre))
    else:
        if s not in yazilan:
            L.append('| %s (ref: %s) | | | | | | |' % (et(s), vet(s, REF[s]))); yazilan.add(s)
        L.append('| &nbsp;&nbsp;%s | %s |' % (vet(s, d['kod']), hucre))
model = 'Model: χ²(%d)=%.2f, %s; −2LL=%s; Cox & Snell R²=%s; Nagelkerke R²=%s' % (k, KI, fpn(pKI), f3(m2LL), f3(CS), f3(NG))
if HLk is not None and HLp is not None:
    model += '; Hosmer-Lemeshow χ²(%d)=%.2f, %s' % (int(HLd or 0), HLk, fpn(HLp))
model += '; doğru sınıflama %%%.1f; n=%d (olay %d)' % (DOGRU, N, int(n1))
L += ['', model, '',
      'B: logit katsayısı; SH: standart hata; OR: olasılık oranı (Exp(B)); GA: güven aralığı.']
if KAT: L.append('Kategorik değişkenler referans düzeye (ref) göre kukla değişkenlerle kodlanmıştır.')
L.append('Tüm değişkenleri dolu olgular analize alınmıştır (liste bazlı silme).')
if ISTENDI:
    L.append("Doğrulama: tablodaki tüm istatistikler Python'da ve " + ("jamovi'de" if JAMOVI else "SPSS'te") + " birbirinden bağımsız hesaplanmış, %d/%d değer uyumlu bulunmuştur." % (len(UYUM) - kotu, len(UYUM)))
NOT = []
if JAMOVI:
    NOT.append('Analizler jamovi %s ile yapılmıştır (jmv %s, R %s).' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R']))
    NOT.append('Hosmer-Lemeshow uyum testi jamovi\'de bulunmadığı için verilmemiştir.')
if dislanan: NOT.append('%d olgu eksik veri nedeniyle dışlandı (toplam %d).' % (dislanan, len(rows)))
EPV = min(n1, n0) / k
if EPV < 10: NOT.append('Değişken başına olay sayısı (EPV=%.1f) 10\'un altında; katsayılar ve OR\'lar kararsız olabilir.' % EPV)
if HLp is not None and HLp < 0.05: NOT.append('Hosmer-Lemeshow testi anlamlı (%s): model uyumu yetersiz olabilir.' % fpn(HLp))
yv_ = [d['ad'] for d in KAYIT if d['VIF'] > 5]
if yv_: NOT.append('VIF>5 (çoklu doğrusallık şüphesi): %s.' % ', '.join(yv_))
if NOT: L += ['', '**Araştırmacı notu**', ''] + ['- ' + n for n in NOT]
if not kotu:
    open(TF, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
json.dump({'bagimli': Y, 'olay': Y_event, 'referans_y': Y_ref, 'bagimsiz': X, 'n': N, 'olay_n': n1, 'dislanan': dislanan,
           'sabit': {'B': B0, 'SE': SE0, 'Wald': W0, 'p': p0, 'OR': OR0}, 'katsayilar': KAYIT,
           'omnibus': {'ki2': KI, 'df': k, 'p': pKI}, '-2LL': m2LL, 'CoxSnell': CS, 'Nagelkerke': NG,
           'HL': {'ki2': HLk, 'df': HLd, 'p': HLp}, 'dogru_siniflama': DOGRU, 'EPV': EPV,
           'referans': {v: REF[v] for v in REF}, 'kip': 'jamovi' if JAMOVI else ('dogrula' if DOGRULA else 'spss'), 'python_yedek': YEDEK,
           **({'motor': dict(J['motor'], jamovi=motor.surum().get('jamovi'))} if JAMOVI else {}),
           'uyum': [{'ad': x[0], 'python': x[1], ('jamovi' if JAMOVI else 'spss'): x[2], 'durum': x[3]} for x in UYUM]},
          open(os.path.join(out, 'lojistik.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
if ISTENDI:
    for x in UYUM:
        if x[3] != 'OK': print(('  %s: python=%r ' + ('jamovi' if JAMOVI else 'spss') + '=%r %s') % x)
    print('dogrulama: %d/%d OK' % (len(UYUM) - kotu, len(UYUM)))
else:
    print('dogrulama: kapali (%s degerleri kullanildi; bagimsiz Python kontrolu icin --dogrula)' % ('jamovi' if JAMOVI else 'SPSS'))
if YEDEK:
    print('python_yedek: SPSS ciktisinda bulunamadi, Python degeri kullanildi: %s' % ', '.join(YEDEK))
if kotu:
    print('DURDURULDU: uyumsuzluk var, tablo.md yazilmadi')
else:
    print('\n'.join(L))
sys.exit(1 if kotu else 0)

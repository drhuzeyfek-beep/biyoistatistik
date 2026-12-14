# -*- coding: utf-8 -*-
"""Coklu dogrusal regresyon (OLS). Tablodaki sayilar SPSS REGRESSION ciktisindan alinir.
--dogrula: her sayi Python'da bagimsiz hesaplanir ve SPSS ciktisiyla karsilastirilir (uyumsuzlukta tablo yazilmaz).

Kullanim:
  spss_py.sh regresyon.py --veri temiz.sav --plan plan.json --cikti klasor --bagimli Y --bagimsiz X1,X2,... [--dogrula]
Cikti: <klasor>/tablo.md, regresyon.json, SPSS XML/SPV.
Cikis kodlari: 0 tamam, 1 dogrulama basarisiz (yalniz --dogrula; tablo.md yazilmaz), 2 veri/kullanim hatasi, 3 SPSS Python sorunu.
"""
import sys, os, json, math, argparse
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor
from istat import t_p2, f_p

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
    # Turkce Windows yerel ayar adi (0xfc) SPSS'in GetCLocale cagrisini bozar; diger betiklerle ayni onyukleme.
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
TF = os.path.join(out, 'tablo.md')
# Onceki calismadan kalan tablo, bu calisma durursa guncelmis gibi okunmasin.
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
    # Konsolu sade tut: tablolar ekrana basilmaz (OXML/SPV dosyalarina yazilmaya devam eder).
    if os.environ.get('BIYO_AYRINTI') != '1':
        spss.SetOutput('OFF')  # ayrinti icin BIYO_AYRINTI=1
    ADLAR = [spss.GetVariableName(i) for i in range(spss.GetVariableCount())]
PD = {d['spss_ad']: d for d in plan['degiskenler']}
Y = a.bagimli
X = [v.strip() for v in a.bagimsiz.split(',') if v.strip()]
if Y in X:
    print('DURDURULDU: bagimli degisken %s bagimsizlar arasinda da verilmis' % Y); sys.exit(2)
if len(set(X)) != len(X):
    print('DURDURULDU: bagimsiz degisken listesinde tekrar var'); sys.exit(2)
eksik = [v for v in [Y] + X if v not in ADLAR]
if eksik:
    print('DURDURULDU: veride bulunmayan degisken(ler): %s' % ', '.join(eksik)); sys.exit(2)
if PD.get(Y, {}).get('tip') != 'sayisal':
    print('DURDURULDU: bagimli degisken %s planda sayisal degil' % Y); sys.exit(2)
if not X:
    print('DURDURULDU: bagimsiz degisken yok'); sys.exit(2)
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
    vetk = {v: ETJ.get(v, {}) for v in KAT}
else:
    vetk = {}
    try:
        import spssaux
        vd = spssaux.VariableDict()
        for v in KAT: vetk[v] = {float(k): s for k, s in vd[v].ValueLabels.items()}
    except Exception as e:
        print('deger etiketleri okunamadi:', e)
def vet(v, c): return vetk.get(v, {}).get(float(c), '%g' % c)

if JAMOVI:
    kol = {v: list(KOLV[v]) for v in [Y] + X}
    rows = list(range(len(kol[Y])))
else:
    cur = spss.Cursor([ADLAR.index(v) for v in [Y] + X], accessType='r'); rows = cur.fetchall(); cur.close()
    kol = {v: [r[i] for r in rows] for i, v in enumerate([Y] + X)}

# ---------------- liste bazli silme ve kukla kodlama ----------------
IX = [i for i in range(len(rows)) if all(kol[v][i] is not None for v in [Y] + X)]
N = len(IX); dislanan = len(rows) - N
KOL = []   # (sutun adi, kaynak degisken, kod veya None)
REF = {}
for v in X:
    if v in KAT:
        kodlar = sorted(set(kol[v][i] for i in IX))
        if len(kodlar) < 2:
            print('DURDURULDU: %s tam olgularda tek duzeyli' % v); sys.exit(2)
        REF[v] = kodlar[0]
        for c in kodlar[1:]:
            ad = ('d_%s_%s' % (v, ('%g' % c).replace('-', 'm').replace('.', '_')))[:64]
            if ad in ADLAR or any(ad == k[0] for k in KOL):
                print('DURDURULDU: kukla degisken adi cakisiyor: %s' % ad); sys.exit(2)
            KOL.append((ad, v, c))
    else:
        KOL.append((v, v, None))
if 'rg_art' in ADLAR:
    print('DURDURULDU: veride rg_art adli degisken var (artik icin ayrilmis ad)'); sys.exit(2)
k = len(KOL)
if N < k + 2:
    print('DURDURULDU: tam olgu sayisi (%d) parametre sayisi icin yetersiz (%d)' % (N, k + 1)); sys.exit(2)
yv = [kol[Y][i] for i in IX]
XM = [[(1.0 if kol[s][i] == c else 0.0) if c is not None else kol[s][i] for (ad, s, c) in KOL] for i in IX]

# ---------------- OLS (merkezlenmis capraz carpim, korelasyon olcekli ters) ----------------
def ort(v): return sum(v) / len(v)
mx = [ort([r[j] for r in XM]) for j in range(k)]; my = ort(yv)
Sxx = [[sum((r[i] - mx[i]) * (r[j] - mx[j]) for r in XM) for j in range(k)] for i in range(k)]
Sxy = [sum((XM[t][i] - mx[i]) * (yv[t] - my) for t in range(N)) for i in range(k)]
Syy = sum((y - my) ** 2 for y in yv)
sd = [math.sqrt(Sxx[i][i]) for i in range(k)]
sabit = [KOL[i][0] for i in range(k) if sd[i] == 0]
if sabit:
    print('DURDURULDU: tam olgularda sabit sutun(lar): %s' % ', '.join(sabit)); sys.exit(2)
R = [[Sxx[i][j] / (sd[i] * sd[j]) for j in range(k)] for i in range(k)]
def ters(M):
    n = len(M); A = [list(r) + [1.0 if i == j else 0.0 for j in range(n)] for i, r in enumerate(M)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(A[r][c]))
        if abs(A[p][c]) < 1e-12: return None
        A[c], A[p] = A[p], A[c]; pv = A[c][c]
        A[c] = [x / pv for x in A[c]]
        for r in range(n):
            if r != c and A[r][c] != 0:
                f = A[r][c]; A[r] = [x - f * y for x, y in zip(A[r], A[c])]
    return [r[n:] for r in A]
Ri = ters(R)
if Ri is None:
    print('DURDURULDU: tam coklu dogrusallik (matris tekil)'); sys.exit(2)
VIF = [Ri[i][i] for i in range(k)]
if max(VIF) > 1e4:
    print('DURDURULDU: asiri coklu dogrusallik (VIF>10000): %s' % ', '.join(KOL[i][0] for i in range(k) if VIF[i] > 1e4)); sys.exit(2)
B = [sum(Ri[i][j] * Sxy[j] / sd[j] for j in range(k)) / sd[i] for i in range(k)]
B0 = my - sum(B[i] * mx[i] for i in range(k))
fit = [B0 + sum(B[i] * r[i] for i in range(k)) for r in XM]
art = [y - f for y, f in zip(yv, fit)]
SSE = sum(e * e for e in art); SSR = Syy - SSE
dfr, dfe = k, N - k - 1
MSE = SSE / dfe
F = (SSR / dfr) / MSE if MSE > 0 else float('inf')
R2 = SSR / Syy if Syy > 0 else 0.0
R2a = 1 - (1 - R2) * (N - 1) / dfe
SE = [math.sqrt(MSE * Ri[i][i] / Sxx[i][i]) for i in range(k)]
SE0 = math.sqrt(MSE * (1.0 / N + sum(mx[i] * mx[j] * Ri[i][j] / (sd[i] * sd[j]) for i in range(k) for j in range(k))))
sy = math.sqrt(Syy / (N - 1))
BETA = [B[i] * sd[i] / math.sqrt(Syy) for i in range(k)]
def tq(df, alfa=0.05):
    lo, hi = 0.0, 1e4
    for _ in range(200):
        m = (lo + hi) / 2
        if t_p2(m, df) > alfa: lo = m
        else: hi = m
    return (lo + hi) / 2
tk = tq(dfe)
DW = sum((art[t] - art[t - 1]) ** 2 for t in range(1, N)) / SSE if SSE > 0 else None

# ---------------- SPSS calistirma ve OXML ----------------
os.makedirs(out, exist_ok=True)
if JAMOVI:
    try:
        J, _ = motor.r_calistir('reg', {'veri': os.path.abspath(a.veri), 'meta': os.path.join(os.path.dirname(os.path.abspath(a.veri)), motor.META),
                                        'y': Y, 'kolonlar': [{'ad': ad_, 'kaynak': s_, 'kod': c_} for ad_, s_, c_ in KOL]},
                                os.path.join(out, '_motor'), 'reg')
    except motor.MotorHatasi as e:
        print('DURDURULDU: ' + str(e)); sys.exit(2)
    if 'hata' in J:
        print('DURDURULDU: jamovi regresyonu calistiramadi: ' + J['hata']); sys.exit(2)
    print('motor: jamovi %s (jmv %s, R %s)' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R']))
    def jsay(x):
        if isinstance(x, bool) or not isinstance(x, (int, float)): return None
        return None if math.isnan(x) or math.isinf(x) else float(x)
    # SPSS tablo/etiket anahtarlari jamovi degerlerine eslenir; asagidaki kontrol satirlari iki motorda aynidir
    JB = {('Model Summary', 'R Square'): J['model'].get('r2'), ('Model Summary', 'Adjusted R Square'): J['model'].get('r2Adj'),
          ('Model Summary', 'Durbin-Watson'): J.get('dw'), ('ANOVA', 'Regression', 'F'): J['model'].get('f'),
          ('ANOVA', 'Regression', 'Sig.'): J['model'].get('p'),
          ('Tests of Normality', 'Shapiro-Wilk', 'Statistic'): (J.get('sw') or {}).get('s[sw]'),
          ('Tests of Normality', 'Shapiro-Wilk', 'Sig.'): (J.get('sw') or {}).get('p[sw]')}
    for K_ in J['katsayilar']:
        ad_ = '(Constant)' if K_['terim'] == 'Intercept' else K_['terim']
        for an, sk in (('B', 'B'), ('SE', 'Std. Error'), ('beta', 'Beta'), ('t', 't'), ('p', 'Sig.'), ('alt', 'Lower Bound'), ('ust', 'Upper Bound')):
            JB[('Coefficients', ad_, sk)] = K_.get(an)
        if ad_ in (J.get('vif') or {}): JB[('Coefficients', ad_, 'VIF')] = J['vif'][ad_]
    def bul_j(H, st, *anahtar): return jsay(JB.get((st,) + anahtar))
    Hr = He = None
else:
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
        if t in ('dimension', 'category', 'group'): yol = yol + [(el.get('text') or '').strip()]
        if t == 'cell':
            n = el.get('number')
            H.append((cmd, st, yol, float(n) if n not in (None, '') else None)); return
        for ch in el: gez(ch, cmd, st, yol)
    gez(ET.parse(f).getroot(), None, None, [])
    return H
def bul(H, st, *anahtar):
    for c, s, yol, v in H:
        if s == st and all(x in yol for x in anahtar): return v
    return None
if JAMOVI: bul = bul_j
UYUM = []
YEDEK = []  # varsayilan kipte SPSS ciktisinda bulunamayip Python'dan alinan degerler
def kontrol(ad, py, sp, tol, goreli=True):
    # Varsayilan: SPSS degeri; SPSS vermezse Python degeri (YEDEK'e kaydedilir).
    # --dogrula: Python ile SPSS karsilastirilir; tabloya yine SPSS degeri yazilir (iki kipte ayni tablo).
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
  kom = []
  for ad, s, c in KOL:
    if c is not None: kom.append('COMPUTE %s = (%s = %r).' % (ad, s, float(c)))
  kom.append('EXECUTE.')
  spss.Submit(kom)
  XN = [x[0] for x in KOL]
  Hr = calistir('regresyon', ['REGRESSION /MISSING LISTWISE /STATISTICS COEFF OUTS CI(95) R ANOVA COLLIN TOL',
    ' /CRITERIA=PIN(.05) POUT(.10) TOLERANCE(.0001) /NOORIGIN /DEPENDENT %s /METHOD=ENTER %s' % (Y, ' '.join(XN)),
    ' /RESIDUALS DURBIN /SAVE RESID(rg_art).'])
  He = calistir('artik_normallik', ['EXAMINE VARIABLES=rg_art /PLOT NPPLOT /STATISTICS NONE /MISSING LISTWISE /NOTOTAL.'])
SP = 'Coefficients'
B0 = kontrol('sabit.B', B0, bul(Hr, SP, '(Constant)', 'B'), 5e-4)
SE0 = kontrol('sabit.SE', SE0, bul(Hr, SP, '(Constant)', 'Std. Error'), 5e-4)
KAYIT = []
for i, (ad, s, c) in enumerate(KOL):
    t = B[i] / SE[i]; p = t_p2(abs(t), dfe)
    d = {'ad': ad, 'degisken': s, 'kod': c}
    d['B'] = kontrol(ad + '.B', B[i], bul(Hr, SP, ad, 'B'), 5e-4)
    d['SE'] = kontrol(ad + '.SE', SE[i], bul(Hr, SP, ad, 'Std. Error'), 5e-4)
    d['beta'] = kontrol(ad + '.beta', BETA[i], bul(Hr, SP, ad, 'Beta'), 5e-4)
    d['t'] = kontrol(ad + '.t', t, bul(Hr, SP, ad, 't'), 5e-4)
    d['p'] = kontrol(ad + '.p', p, bul(Hr, SP, ad, 'Sig.'), 1e-4, False)
    d['alt'] = kontrol(ad + '.alt', B[i] - tk * SE[i], bul(Hr, SP, ad, 'Lower Bound'), 5e-4)
    d['ust'] = kontrol(ad + '.ust', B[i] + tk * SE[i], bul(Hr, SP, ad, 'Upper Bound'), 5e-4)
    d['VIF'] = kontrol(ad + '.VIF', VIF[i], bul(Hr, SP, ad, 'VIF'), 5e-4)
    KAYIT.append(d)
t0 = B0 / SE0; p0 = t_p2(abs(t0), dfe)
R2 = kontrol('R2', R2, bul(Hr, 'Model Summary', 'R Square'), 5e-4)
R2a = kontrol('R2a', R2a, bul(Hr, 'Model Summary', 'Adjusted R Square'), 5e-4)
DW = kontrol('DW', DW, bul(Hr, 'Model Summary', 'Durbin-Watson'), 5e-4)
F = kontrol('F', F, bul(Hr, 'ANOVA', 'Regression', 'F'), 5e-4)
pF = kontrol('F.p', f_p(F, dfr, dfe), bul(Hr, 'ANOVA', 'Regression', 'Sig.'), 1e-4, False)
swW = bul(He, 'Tests of Normality', 'Shapiro-Wilk', 'Statistic')
swp = bul(He, 'Tests of Normality', 'Shapiro-Wilk', 'Sig.')
if JAMOVI:
    from normallik import shapiro
    sw_ = shapiro(art) if len(art) >= 3 else None
    swW = kontrol('artik_SW.W', sw_ and sw_[0], swW, 5e-4, False)
    swp = kontrol('artik_SW.p', sw_ and sw_[1], swp, 1e-3, False)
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
def fp(p): return '–' if p is None else ('<0.001' if p < 0.001 else '%.3f' % p)
def fpn(p): return 'p<0.001' if p < 0.001 else 'p=%.3f' % p
L = ['**Bağımlı değişken: %s**' % et(Y), '',
     '| Değişken | B | SH | β | %95 GA | p | VIF |', '|---|---|---|---|---|---|---|',
     '| Sabit | %s | %s | | | %s | |' % (f3(B0), f3(SE0), fp(p0))]
yazilan = set()
for d in KAYIT:
    s = d['degisken']
    if d['kod'] is None:
        L.append('| %s | %s | %s | %s | %s – %s | %s | %.2f |' % (et(s), f3(d['B']), f3(d['SE']), f3(d['beta']), f3(d['alt']), f3(d['ust']), fp(d['p']), d['VIF']))
    else:
        if s not in yazilan:
            L.append('| %s (ref: %s) | | | | | | |' % (et(s), vet(s, REF[s]))); yazilan.add(s)
        L.append('| &nbsp;&nbsp;%s | %s | %s | %s | %s – %s | %s | %.2f |' % (vet(s, d['kod']), f3(d['B']), f3(d['SE']), f3(d['beta']), f3(d['alt']), f3(d['ust']), fp(d['p']), d['VIF']))
L += ['', 'Model: R²=%s, düzeltilmiş R²=%s, F(%d, %d)=%.2f, %s, n=%d' % (f3(R2), f3(R2a), dfr, dfe, F, fpn(pF), N), '',
      'B: standartlaştırılmamış katsayı; SH: standart hata; β: standartlaştırılmış katsayı; GA: güven aralığı; VIF: varyans şişirme faktörü.']
if KAT: L.append('Kategorik değişkenler referans düzeye (ref) göre kukla değişkenlerle kodlanmıştır.')
L.append('Tüm değişkenleri dolu olgular analize alınmıştır (liste bazlı silme).')
if ISTENDI:
    L.append("Doğrulama: tablodaki tüm istatistikler Python'da ve " + ("jamovi'de" if JAMOVI else "SPSS'te") + " birbirinden bağımsız hesaplanmış, %d/%d değer uyumlu bulunmuştur."
             % (len(UYUM) - kotu, len(UYUM)))
NOT = []
if JAMOVI: NOT.append('Analizler jamovi %s ile yapılmıştır (jmv %s, R %s).' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R']))
if dislanan: NOT.append('%d olgu eksik veri nedeniyle dışlandı (toplam %d).' % (dislanan, len(rows)))
if swW is not None and swp is not None:
    NOT.append('Artıkların normalliği: Shapiro-Wilk W=%.3f, %s%s.' % (swW, fpn(swp), ' — normallik varsayımı sağlanmıyor olabilir' if swp < 0.05 else ''))
if DW is not None:
    NOT.append('Durbin-Watson=%.2f%s.' % (DW, ' — artıklarda otokorelasyon olasılığı' if DW < 1.5 or DW > 2.5 else ''))
yv_ = [d['ad'] for d in KAYIT if d['VIF'] is not None and d['VIF'] > 5]
if yv_: NOT.append('VIF>5 (çoklu doğrusallık şüphesi): %s.' % ', '.join(yv_))
if N < 10 * k: NOT.append('Olgu sayısı parametre başına 10\'un altında (n=%d, %d bağımsız sütun); katsayılar kararsız olabilir.' % (N, k))
if NOT: L += ['', '**Araştırmacı notu**', ''] + ['- ' + n for n in NOT]
if not kotu:
    open(TF, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
json.dump({'bagimli': Y, 'bagimsiz': X, 'n': N, 'dislanan': dislanan, 'sabit': {'B': B0, 'SE': SE0, 't': t0, 'p': p0},
           'katsayilar': KAYIT, 'R2': R2, 'R2_duz': R2a, 'F': F, 'df': [dfr, dfe], 'F_p': pF, 'DW': DW,
           'artik_SW': {'W': swW, 'p': swp}, 'referans': {v: REF[v] for v in REF},
           'kip': 'jamovi' if JAMOVI else ('dogrula' if DOGRULA else 'spss'), 'python_yedek': YEDEK,
           **({'motor': dict(J['motor'], jamovi=motor.surum().get('jamovi'))} if JAMOVI else {}),
           'uyum': [{'ad': x[0], 'python': x[1], ('jamovi' if JAMOVI else 'spss'): x[2], 'durum': x[3]} for x in UYUM]},
          open(os.path.join(out, 'regresyon.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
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

# -*- coding: utf-8 -*-
# Sayisal degisken ciftleri arasi korelasyon: Pearson (ciftteki iki degisken de normal ve n>=ESIK_N) ya da Spearman.
# Varsayilan: tablodaki degerler SPSS ciktisindan (OXML) alinir; SPSS'in vermedigi degerler Python'dan gelir.
# --dogrula: her sayi Python'da bagimsiz hesaplanir ve SPSS ciktisiyla karsilastirilir (uyumsuzlukta tablo yazilmaz).
# Eksik veri: korelasyonlar her ciftte iki degiskenin de dolu oldugu olgularla (PAIRWISE);
#             Shapiro-Wilk her degiskenin kendi dolu olgulariyla (EXAMINE /MISSING PAIRWISE).
# jamovi motoru (veri temiz.csv): degerler jmv'den (ortak/jmv/kor.R; descriptives, corrMatrix), --dogrula ile Python'la dogrulanir.
#   Spearman p jamovi (R cor.test) kuraliyla: bag yoksa ve n<1290 ise kesin dagilim (n<=9 tam sayim, ustunde Edgeworth, AS 89),
#   bag varsa t yaklasimi. SPSS her zaman t yaklasimi kullanir; Python ikisini de hesaplar (istat.spearman_p_r).
# Kullanim: spss_py.sh korelasyon.py temiz.sav|temiz.csv plan.json cikti_klasoru [--degiskenler a,b,c] [--dogrula]
# Cikis kodlari: 0 basarili, 1 dogrulama basarisiz, 2 kullanim/veri hatasi ya da jamovi calismadi, 3 Python yok (spss_py.sh).
import sys, os, io, json, math, locale, argparse, itertools
from collections import Counter
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor
from normallik import shapiro  # Royston, SPSS ile ayni yaklasim
from istat import t_p2, holm, spearman_p_r
ESIK_N = 10   # cift basina n bu degerin altindaysa normallige bakilmadan Spearman
ALFA = 0.05

ap = argparse.ArgumentParser(description='Sayisal degisken ciftleri icin Pearson/Spearman korelasyonu')
ap.add_argument('sav'); ap.add_argument('plan'); ap.add_argument('out')
ap.add_argument('--degiskenler', default=None, help='virgulle ayrilmis SPSS adlari (varsayilan: plandaki tum sayisal degiskenler)')
ap.add_argument('--dogrula', action='store_true')
A = ap.parse_args()  # kullanim hatasinda argparse 2 ile cikar
DOGRULA = A.dogrula
ISTENDI = DOGRULA  # --dogrula verildi mi
sav, planf, out = [os.path.abspath(x) for x in (A.sav, A.plan, A.out)]
plan = json.load(io.open(planf, encoding='utf-8'))
JAMOVI = motor.jamovi_mi(sav)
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
def pearson(x, y):
    # Doner: (r, iki yonlu p) ya da None (n<3 veya sabit degisken). p: t = r*sqrt((n-2)/(1-r^2)), df=n-2
    n = len(x)
    if n < 3: return None
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x); syy = sum((b - my) ** 2 for b in y)
    if sxx <= 0 or syy <= 0: return None
    r = sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sxx * syy)
    r = max(-1.0, min(1.0, r))
    if abs(r) >= 1.0: return r, 0.0
    return r, t_p2(r * math.sqrt((n - 2) / (1 - r * r)), n - 2)

def sira(v):
    # ortalama sira (baglar ortalama sira alir); Spearman = siralarda Pearson, SPSS NONPAR CORR ile ayni
    idx = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and v[idx[j + 1]] == v[idx[i]]: j += 1
        for k in range(i, j + 1): r[idx[k]] = (i + j) / 2.0 + 1
        i = j + 1
    return r

def degisken_var(v): return len(v) >= 2 and max(v) > min(v)

# ---------------- veri ----------------
if JAMOVI:
    try:
        KOL, META = motor.veri_oku(sav)
    except motor.MotorHatasi as e:
        print('DURDURULDU: ' + str(e)); sys.exit(2)
    TIP = {x['ad']: x.get('tip') for x in META.get('degiskenler', [])}
    ADLAR = list(KOL)
else:
    spss.Submit('SET OLANG=ENGLISH DECIMAL=DOT TVARS=NAMES TNUMBERS=VALUES.\nGET FILE=%s.' % q(sav.replace(os.sep, '/')))
    if os.environ.get('BIYO_AYRINTI') != '1':
        spss.SetOutput('OFF')  # OXML dosyalari yazilmaya devam eder; ayrinti icin BIYO_AYRINTI=1
    ADLAR = [spss.GetVariableName(i) for i in range(spss.GetVariableCount())]
PD = {d['spss_ad']: d for d in plan.get('degiskenler', []) if isinstance(d, dict) and d.get('spss_ad')}
if A.degiskenler:
    DEG = list(dict.fromkeys(x.strip() for x in A.degiskenler.split(',') if x.strip()))
    yok = [v for v in DEG if v not in ADLAR]
    if yok:
        print('DURDURULDU: veri dosyasinda bulunamayan degisken(ler): %s' % ', '.join(yok)); sys.exit(2)
else:
    DEG = [v for v, d in PD.items() if d.get('tip') == 'sayisal' and v in ADLAR]
if len(DEG) < 2:
    print('DURDURULDU: korelasyon icin en az iki sayisal degisken gerekir (bulunan: %s)' % (', '.join(DEG) or 'yok')); sys.exit(2)
METIN = [v for v in DEG if (TIP.get(v) not in ('sayisal', 'kategorik') if JAMOVI else spss.GetVariableType(ADLAR.index(v)) != 0)]
if METIN:
    print('DURDURULDU: metin (string) olarak kayitli degisken(ler): %s. Korelasyon sayisal degisken bekler; temiz.sav eski bir '
          'surumle uretilmis olabilir. /biyoistatistik:veri-temizle yeniden calistirilmali.' % ', '.join(METIN)); sys.exit(2)
kat = [v for v in DEG if PD.get(v, {}).get('tip') == 'kategorik']
if kat:
    print('Not: planda kategorik olarak isaretli degisken(ler) korelasyona alindi: %s' % ', '.join(kat))

def et(v):
    d = PD.get(v, {})
    return next((d[k].strip() for k in ('etiket', 'baslik', 'label') if isinstance(d.get(k), str) and d[k].strip()), v)

if JAMOVI:
    kol = {v: list(KOL[v]) for v in DEG}
    rows = list(range(len(kol[DEG[0]])))
else:
    cur = spss.Cursor([ADLAR.index(v) for v in DEG], accessType='r'); rows = cur.fetchall(); cur.close()
    kol = {v: [r[i] for r in rows] for i, v in enumerate(DEG)}

# ---------------- SPSS calistirma ve OXML okuma ----------------
os.makedirs(out, exist_ok=True)
if JAMOVI:
    try:
        J, _ = motor.r_calistir('kor', {'veri': sav, 'meta': os.path.join(os.path.dirname(sav), motor.META), 'degiskenler': DEG},
                                os.path.join(out, '_motor'), 'kor')
    except motor.MotorHatasi as e:
        print('DURDURULDU: ' + str(e)); sys.exit(2)
    print('motor: jamovi %s (jmv %s, R %s)' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R']))
    def jsay(x):
        if isinstance(x, bool) or not isinstance(x, (int, float)): return None
        return None if math.isnan(x) or math.isinf(x) else float(x)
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
        if t in ('dimension', 'category', 'group'):
            yol = yol + [(el.get('text') or '').strip()]
        if t == 'cell':
            n = el.get('number')
            H.append((cmd, st, yol, float(n) if n not in (None, '') else None)); return
        for ch in el: gez(ch, cmd, st, yol)
    gez(ET.parse(f).getroot(), None, None, [])
    return H

def bul_tam(H, st, *metin):
    # Hucre yolundaki etiketler metinleri TAM olarak (tekrar sayisiyla) icermeli. Tekrar sayimi,
    # degisken adi istatistik etiketiyle ayni oldugunda (or. degisken 'N') yanlis hucreyi onler.
    ist = Counter(metin)
    for cmd, s, yol, n in H:
        if st and (s or '').lower() != st.lower(): continue
        c = Counter(yol)
        if n is not None and all(c[m] >= k for m, k in ist.items()): return n
    return None

UYUM = []
YEDEK = []  # varsayilan kipte SPSS ciktisinda bulunamayip Python'dan alinan degerler
def kontrol(ne, py, sp, tol):
    # Varsayilan: SPSS degeri; SPSS vermezse Python degeri (YEDEK'e kaydedilir).
    # --dogrula: Python ile SPSS karsilastirilir; tabloya yine SPSS degeri yazilir (iki kipte ayni tablo).
    if not DOGRULA:
        if sp is None and py is not None: YEDEK.append(ne)
        return py if sp is None else sp
    if sp is None and py is None: return None
    if sp is None:
        UYUM.append((ne, py, None, 'JAMOVI_YOK' if JAMOVI else 'SPSS_YOK')); return py
    if py is None:
        UYUM.append((ne, None, sp, 'PY_YOK')); return sp
    UYUM.append((ne, py, sp, 'OK' if abs(py - sp) <= tol else 'UYUMSUZ'))
    return sp

# ---------------- normallik (Shapiro-Wilk) ----------------
if JAMOVI:
    def sw_deger(v, k):
        S_ = J['sw'].get(v) or {}
        return jsay(S_.get('W' if k == 'Statistic' else 'p'))
else:
    Hn = calistir('normallik', ['EXAMINE VARIABLES=%s /PLOT NPPLOT /STATISTICS NONE /MISSING PAIRWISE.' % ' '.join(DEG)])
    def sw_deger(v, k): return bul_tam(Hn, 'Tests of Normality', v, 'Shapiro-Wilk', k)
SW = {}
for v in DEG:
    x = [a for a in kol[v] if a is not None]
    py = shapiro(x) if len(x) >= 3 and degisken_var(x) else None
    W = kontrol(v + '.sw_W', py[0] if py else None, sw_deger(v, 'Statistic'), 5e-4)
    p = kontrol(v + '.sw_p', py[1] if py else None, sw_deger(v, 'Sig.'), 1e-3)
    SW[v] = {'etiket': et(v), 'n': len(x), 'W': W, 'p': p, 'sabit': len(x) >= 2 and not degisken_var(x)}
def normal(v): return SW[v]['p'] is not None and SW[v]['p'] >= ALFA

# ---------------- korelasyonlar ----------------
if JAMOVI:
    JK = {'P': {'r': 'r', 'p': 'rp'}, 'S': {'r': 'rho', 'p': 'rhop'}}
    def kor_deger(a, b, test, k):
        C_ = J['ciftler'].get('%s~%s' % (a, b)) or {}
        return jsay(C_.get('n' if k == 'n' else JK[test][k]))
else:
    Hp = calistir('pearson', ['CORRELATIONS /VARIABLES=%s /PRINT=TWOTAIL NOSIG /MISSING=PAIRWISE.' % ' '.join(DEG)])
    Hs = calistir('spearman', ['NONPAR CORR /VARIABLES=%s /PRINT=SPEARMAN TWOTAIL NOSIG /MISSING=PAIRWISE.' % ' '.join(DEG)])
    def kor_deger(a, b, test, k):
        H, lab = (Hp, 'Pearson Correlation') if test == 'P' else (Hs, 'Correlation Coefficient')
        return bul_tam(H, 'Correlations', a, b, {'r': lab, 'p': 'Sig. (2-tailed)', 'n': 'N'}[k])
CIFT = []
for a, b in itertools.combinations(DEG, 2):
    ix = [i for i in range(len(rows)) if kol[a][i] is not None and kol[b][i] is not None]
    x = [kol[a][i] for i in ix]; y = [kol[b][i] for i in ix]; n = len(ix)
    R = {'a': a, 'b': b, 'etiket': et(a) + ' – ' + et(b), 'n': n}
    R['gecerli'] = n >= 3 and degisken_var(x) and degisken_var(y)
    if not R['gecerli']:
        R.update(test=None, r=None, p=None, neden='n<3' if n < 3 else 'sabit degisken')
        CIFT.append(R); continue
    R['test'] = 'P' if n >= ESIK_N and normal(a) and normal(b) else 'S'
    R['neden'] = ('n<%d' % ESIK_N) if n < ESIK_N else (None if R['test'] == 'P' else 'normal dagilim yok')
    py = pearson(x, y) if R['test'] == 'P' else pearson(sira(x), sira(y))
    if JAMOVI and R['test'] == 'S' and py:  # jamovi (R cor.test) kurali: bag yoksa kesin dagilim
        py = (py[0], spearman_p_r(py[0], n, len(set(x)) < n or len(set(y)) < n))
    k = '%s~%s' % (a, b)
    R['r'] = kontrol(k + '.r', py[0] if py else None, kor_deger(a, b, R['test'], 'r'), 5e-4)
    R['p'] = kontrol(k + '.p', py[1] if py else None, kor_deger(a, b, R['test'], 'p'), 1e-3)
    nn = kontrol(k + '.n', float(n), kor_deger(a, b, R['test'], 'n'), 0.5)
    R['n'] = int(round(nn)) if nn is not None else n
    CIFT.append(R)
ph = holm([R['p'] if R['test'] else None for R in CIFT])
for R, h in zip(CIFT, ph): R['p_holm'] = h
if JAMOVI and not ISTENDI: UYUM[:] = [u for u in UYUM if u[3] == 'JAMOVI_YOK']
kotu = sum(1 for x in UYUM if x[3] != 'OK')
if JAMOVI and any(x[3] == 'JAMOVI_YOK' for x in UYUM):
    hata_ = ['%s: %s' % (k_, v_['hata']) for k_, v_ in list(J['sw'].items()) + list(J['ciftler'].items()) if isinstance(v_, dict) and 'hata' in v_]
    print('DURDURULDU: jamovi ciktisinda beklenen deger(ler) yok (dogrulama uyumsuzlugu degil, motor sorunu): ' +
          ', '.join(x[0] for x in UYUM if x[3] == 'JAMOVI_YOK') + ('; jamovi hatalari: ' + '; '.join(hata_) if hata_ else '')); sys.exit(2)

# ---------------- tablo ----------------
def fp(p): return '–' if p is None else ('<0.001' if p < 0.001 else '%.3f' % p)
def fpn(p): return 'p<0.001' if p < 0.001 else 'p=%.3f' % p
ISA = {'P': 'ᵃ', 'S': 'ᵇ'}
L = ['| Değişken çifti | n | Katsayı | p |', '|---|---|---|---|']
for R in CIFT:
    if R['test'] is None or R['r'] is None:
        L.append('| %s | %d | – | – |' % (R['etiket'], R['n']))
    else:
        L.append('| %s | %d | %.3f | %s%s |' % (R['etiket'], R['n'], R['r'], fp(R['p']), ISA[R['test']]))
ALT = []
if any(R['test'] == 'P' for R in CIFT): ALT.append('ᵃ Pearson korelasyon analizi (katsayı: r).')
if any(R['test'] == 'S' for R in CIFT): ALT.append('ᵇ Spearman sıra korelasyon analizi (katsayı: ρ).')
ALT.append('Korelasyonlar her değişken çiftinde iki değişkenin de dolu olduğu olgularla hesaplanmıştır (n). '
           'p değerleri iki yönlüdür ve çoklu karşılaştırma için düzeltilmemiştir.')
if any(R['test'] is None or R['r'] is None for R in CIFT):
    ALT.append('–: hesaplanamadı (çiftte 3\'ten az olgu ya da sabit değerli değişken).')

# ---------------- arastirmaci notu ----------------
NOT = []
sw_ = []
for v in DEG:
    s = SW[v]
    if s['W'] is not None and s['p'] is not None:
        sw_.append('%s W=%.3f, %s (n=%d)' % (s['etiket'], s['W'], fpn(s['p']), s['n']))
    else:
        sw_.append('%s hesaplanamadı (n=%d%s)' % (s['etiket'], s['n'], ', sabit değer' if s['sabit'] else ''))
NOT.append('Shapiro-Wilk normallik testi (her değişken kendi dolu olgularıyla): ' + '; '.join(sw_) + '.')
NOT.append('Test seçimi: çiftteki iki değişken de normal dağılıyorsa (Shapiro-Wilk p≥0.05) ve çiftte en az %d olgu varsa '
           'Pearson, aksi halde Spearman kullanılmıştır.' % ESIK_N)
kucuk = [R for R in CIFT if R['gecerli'] and R['n'] < ESIK_N]
if kucuk:
    NOT.append('Olgu sayısı %d\'un altında olduğu için normalliğe bakılmadan Spearman kullanılan çiftler: %s.'
               % (ESIK_N, ', '.join('%s (n=%d)' % (R['etiket'], R['n']) for R in kucuk)))
hesapsiz = [R for R in CIFT if not R['gecerli']]
if hesapsiz:
    NOT.append('Korelasyonu hesaplanamayan çiftler: %s.' % ', '.join('%s (%s)' % (R['etiket'], R['neden']) for R in hesapsiz))
GN = []
if JAMOVI:
    GN.append('Analizler jamovi %s ile yapılmıştır (jmv %s, R %s).' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R']))
    if any(R['test'] == 'S' for R in CIFT):
        GN.append('Spearman p değerleri jamovi kuralıyla hesaplanmıştır: çiftte bağlı değer yoksa kesin dağılımdan (n≤9 tam sayım, '
                  'daha büyük n\'de Edgeworth yaklaşımı), bağlı değer varsa t yaklaşımıyla. SPSS her zaman t yaklaşımını kullandığı için '
                  'özellikle küçük örneklemde p değeri SPSS\'ten farklı olabilir; katsayılar aynıdır.')
nler = [SW[v]['n'] for v in DEG if SW[v]['W'] is not None]
if nler and min(nler) < 30:
    GN.append('Dikkat: en küçük değişken n=%d. Küçük örneklemlerde Shapiro-Wilk testinin normallikten sapmayı yakalama gücü '
              'düşüktür; "normallikten anlamlı sapma yok" sonucu dağılımın normal olduğunu kanıtlamaz.' % min(nler))
mh = sum(1 for R in CIFT if R['p'] is not None)
if mh > 1:
    kayip = [R['etiket'] for R in CIFT if R['p'] is not None and R['p'] < ALFA and R['p_holm'] >= ALFA]
    s_ = ("Çoklu karşılaştırma: tablodaki p değerleri " + ("jamovi'nin" if JAMOVI else "SPSS'in") + " verdiği, düzeltilmemiş p değerleridir. %d değişken çifti test "
          "edildiği için en az bir yanlış pozitif sonuç olasılığı tek bir teste göre yüksektir; Holm (1979) yöntemiyle "
          "düzeltilmiş p değerleri korelasyon.json dosyasında (p_holm) yer alır. " % mh)
    s_ += ('Holm düzeltmesinden sonra anlamlılığını yitiren: ' + ', '.join(kayip) + '.') if kayip else \
          'Holm düzeltmesinden sonra anlamlılık kararı değişen çift yoktur.'
    GN.append(s_)
GN.append('Korelasyon iki değişken arasındaki doğrusal (Pearson) ya da monoton (Spearman) ilişkinin gücünü gösterir; neden-sonuç ilişkisi göstermez.')
if ISTENDI:
    GN.append("Doğrulama: tablodaki tüm istatistikler Python'da ve " + ("jamovi'de" if JAMOVI else "SPSS'te") + " birbirinden bağımsız hesaplanmış, %d/%d değer uyumlu bulunmuştur."
              % (len(UYUM) - kotu, len(UYUM)))
else:
    s_ = 'Kaynak: korelasyon katsayıları, p değerleri, n ve Shapiro-Wilk sonuçları %s çıktısından alınmıştır.' % ('jamovi' if JAMOVI else 'SPSS')
    if YEDEK:
        s_ += " SPSS çıktısında bulunamayan %d değer Python ile hesaplanmıştır: %s." % (len(YEDEK), ', '.join(YEDEK))
    GN.append(s_)
NOTLAR = ['> **Araştırmacıya not** (yalnızca yorum içindir; son tabloya geçerken bu bölümü silin)', '>'] + ['> - ' + x_ for x_ in NOT + GN]
metin = '\n'.join(NOTLAR) + '\n\n' + '\n'.join(L) + '\n\n' + '\n\n'.join(ALT) + '\n'

# ---------------- cikti ----------------
tf = os.path.join(out, 'tablo.md')
if kotu == 0:
    io.open(tf, 'w', encoding='utf-8').write(metin)
elif os.path.exists(tf):
    os.remove(tf)
sonuc = {'esik_n': ESIK_N, 'alfa': ALFA, 'normallik': SW,
         'ciftler': [{k: R.get(k) for k in ('a', 'b', 'etiket', 'n', 'test', 'r', 'p', 'p_holm', 'neden')} for R in CIFT],
         'arastirmaci_notu': NOT + GN, 'tablo_alti': ALT,
         'kip': 'jamovi' if JAMOVI else ('dogrula' if DOGRULA else 'spss'), 'python_yedek': YEDEK,
         # sacilim grafigi icin: analiz edilen degerler (degisken basina, olgu sirasiyla; eksik None).
         # Sekil cift bazinda suzer ve n'yi tablodaki n ile denetler. Bu dosya sonuc/ klasorune kopyalanmaz.
         'veri_surum': 1, 'etiketler': {v: et(v) for v in DEG}, 'veri': {v: kol[v] for v in DEG},
         'dogrulama': [{'ne': n_, 'python': p_, ('jamovi' if JAMOVI else 'spss'): s_, 'durum': d_} for n_, p_, s_, d_ in UYUM]}
if JAMOVI:
    sonuc['motor'] = dict(J['motor'], jamovi=motor.surum().get('jamovi'))
json.dump(sonuc, io.open(os.path.join(out, 'korelasyon.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(metin)
if ISTENDI:
    for n_, p_, s_, d_ in UYUM:
        if d_ != 'OK': print('%-10s %-30s py=%s %s=%s' % (d_, n_, p_, 'jamovi' if JAMOVI else 'spss', s_))
    print('dogrulama: %d/%d OK' % (len(UYUM) - kotu, len(UYUM)))
else:
    print('dogrulama: kapali (%s degerleri kullanildi; bagimsiz Python kontrolu icin --dogrula)' % ('jamovi' if JAMOVI else 'SPSS'))
    if YEDEK: print('SPSS ciktisinda bulunamayip Python ile doldurulan: ' + ', '.join(YEDEK))
if kotu: print('DURDURULDU: uyumsuzluk var, tablo.md yazilmadi')
sys.exit(1 if kotu else 0)

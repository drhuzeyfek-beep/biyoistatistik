# -*- coding: utf-8 -*-
# Kutu grafigi verisi: sayisal degiskenlerin (istenirse gruplara gore) medyan, C1, C3 (SPSS HAVERAGE, tablolarla
# ayni tanim), min/maks, biyik uclari (C1 - 1.5 x CAA ve C3 + 1.5 x CAA icindeki en uc gozlem) ve bu araligin
# disindaki gozlemler. Medyan, C1, C3, min ve maks SPSS EXAMINE ciktisindan alinir; --dogrula ile Python'da
# bagimsiz hesaplanip karsilastirilir. Biyik uclari ve uc degerler gozlemlerin kendisidir (veriden secilir).
# Cizim: sekil.py kutu <cikti>  (bu betik sonunda kendisi de cagirir; --cizme ile atlanir).
#
# Kullanim: spss_py.sh kutu.py temiz.sav plan.json cikti --degiskenler "crp,yas" [--grup grup] [--dogrula]
#           [--noktalar] [--dil tr|en] [--ondalik virgul|nokta] [--gri] [--cizme]
# Cikis kodlari: 0 basarili, 1 dogrulama basarisiz, 2 kullanim/veri hatasi, 3 SPSS Python yok, 4 sekil cizilemedi.
import sys, os, io, json, locale, argparse, subprocess
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor
from normallik import pct, pct7

ap = argparse.ArgumentParser()
ap.add_argument('sav'); ap.add_argument('plan'); ap.add_argument('cikti')
ap.add_argument('--degiskenler', required=True); ap.add_argument('--grup')
ap.add_argument('--dogrula', action='store_true'); ap.add_argument('--cizme', action='store_true')
ap.add_argument('--noktalar', action='store_true'); ap.add_argument('--gri', action='store_true')
ap.add_argument('--dil', choices=['tr', 'en'], default='tr'); ap.add_argument('--ondalik', choices=['virgul', 'nokta'], default='virgul')
A = ap.parse_args()
DOGRULA = A.dogrula
ISTENDI = DOGRULA  # --dogrula verildi mi
sav, out = os.path.abspath(A.sav), os.path.abspath(A.cikti)
JAMOVI = motor.jamovi_mi(sav)
if JAMOVI: DOGRULA = True  # jamovi: degerler hep karsilastirma yolundan gecer (eksik deger denetimi); uyum yalniz --dogrula ile degerlendirilir
plan = json.load(io.open(A.plan, encoding='utf-8'))
PD = {d['spss_ad']: d for d in plan['degiskenler']}


def dur(msj):
    print('DURDURULDU: ' + msj); sys.exit(2)


DEG = [x.strip() for x in A.degiskenler.split(',') if x.strip()]
if not DEG: dur('--degiskenler bos')
if len(set(DEG)) != len(DEG): dur('ayni degisken birden fazla verilmis')
GR = A.grup.strip() if A.grup else None
if GR and GR in DEG: dur('grup degiskeni ayni zamanda cizilecek degisken olamaz')

if not JAMOVI:
    locale.setlocale(locale.LC_ALL, 'English_United States.1252')
    import spss
    try:
        spss.Submit("SET LOCALE='English_United States.1252'.")
    except Exception as e:
        print('locale bootstrap:', e)


def q(s):
    return "'" + str(s).replace("'", "''") + "'"


if JAMOVI:
    try:
        KOLV, META = motor.veri_oku(sav)
    except motor.MotorHatasi as e:
        dur(str(e))
    ADLAR = list(KOLV)
    TIPM = {x['ad']: x.get('tip') for x in META.get('degiskenler', [])}
    _et = motor.etiketler(META)
    etiket = {v: _et.get(v, {}) for v in ADLAR}
else:
    spss.Submit('SET OLANG=ENGLISH DECIMAL=DOT TVARS=NAMES TNUMBERS=LABELS.\nGET FILE=%s.' % q(sav.replace(os.sep, '/')))
    if os.environ.get('BIYO_AYRINTI') != '1':
        spss.SetOutput('OFF')
    ADLAR = [spss.GetVariableName(i) for i in range(spss.GetVariableCount())]
    etiket = {}
    try:
        import spssaux
        vd = spssaux.VariableDict()
        for v in ADLAR:
            try:
                etiket[v] = {float(k_): s for k_, s in vd[v].ValueLabels.items()}
            except Exception:
                etiket[v] = {}
    except Exception as e:
        print('deger etiketleri okunamadi:', e)


def plan_tip(v):
    if v not in PD: dur('%s plan.json icinde yok' % v)
    if v not in ADLAR: dur('%s veri dosyasinda (%s) yok' % (v, os.path.basename(sav)))
    if (TIPM.get(v) not in ('sayisal', 'kategorik')) if JAMOVI else spss.GetVariableType(ADLAR.index(v)) != 0:
        dur('%s metin (string) olarak kayitli; betik sayi kodlu degisken bekler. /biyoistatistik:veri-temizle yeniden calistirilmali.' % v)
    return PD[v]['tip']


for v in DEG:
    if plan_tip(v) != 'sayisal': dur('%s plan.json icinde sayisal olmali (tip: %s)' % (v, PD[v]['tip']))
if GR and plan_tip(GR) != 'kategorik': dur('grup degiskeni %s plan.json icinde kategorik olmali' % GR)
tum = DEG + ([GR] if GR else [])
if JAMOVI:
    rows = list(zip(*[KOLV[v] for v in tum]))
else:
    cur = spss.Cursor([ADLAR.index(v) for v in tum], accessType='r'); rows = cur.fetchall(); cur.close()
if GR:
    gi = len(DEG)
    kodlar = sorted(set(r[gi] for r in rows if r[gi] is not None))
    if len(kodlar) < 2: dur('grup degiskeni %s veride en az iki duzeyli olmali' % GR)
    if len(kodlar) > 8: dur('grup degiskeni %s %d duzeyli; kutu grafigi en cok 8 grup icin cizilir' % (GR, len(kodlar)))
else:
    kodlar = [None]
glab = etiket.get(GR, {}) if GR else {}
def gad(c): return str(glab.get(float(c), '%g' % c)).strip() if c is not None else ''

os.makedirs(out, exist_ok=True)
if JAMOVI:
    try:
        J, _ = motor.r_calistir('kutu', {'veri': sav, 'meta': os.path.join(os.path.dirname(sav), motor.META), 'degiskenler': DEG,
                                         'grup': GR, 'kodlar': kodlar if GR else []}, os.path.join(out, '_motor'), 'kutu')
    except motor.MotorHatasi as e:
        dur(str(e))
    print('motor: jamovi %s (jmv %s, R %s)' % (motor.surum().get('jamovi'), J['motor']['jmv'], J['motor']['R']))
else:
    import spv
    spv.baslat(out)
NS = '{http://www.ibm.com/software/analytics/spss/xml/oms}'


def calistir(ad, komutlar):
    f = os.path.join(out, ad + '.xml').replace(os.sep, '/')
    spss.Submit('\n'.join(["OMS /SELECT TABLES /DESTINATION FORMAT=OXML OUTFILE=%s /TAG='k'." % q(f)] + komutlar + ["OMSEND TAG=['k']."]))
    H = []
    def gez(el, st, yol):
        t = el.tag.replace(NS, '')
        if t == 'pivotTable': st = el.get('subType')
        if t in ('dimension', 'category', 'group'):
            yol = yol + [(el.get('text') or '').strip()]
        if t == 'cell':
            n = el.get('number')
            H.append((st, yol, float(n) if n not in (None, '') else None)); return
        for ch in el: gez(ch, st, yol)
    gez(ET.parse(f).getroot(), None, [])
    return H


def bul(H, st, *parca):
    def esit(y, a): return y.lower().startswith(a.lower()) if a == WA else y.lower() == a.lower()
    for s, yol, n in H:
        if n is None or (st and (s or '').lower() != st.lower()): continue
        i = 0
        for p in parca:
            while i < len(yol) and not esit(yol[i], p): i += 1
            if i == len(yol): break
            i += 1
        else:
            return n
    return None


UYUM, YEDEK = [], []


def kontrol(ne, py, sp, tol=None):
    if not DOGRULA:
        if sp is None and py is not None: YEDEK.append(ne)
        return py if sp is None else sp
    if py is None:
        UYUM.append((ne, py, sp, 'OK' if sp is None else 'UYUMSUZ')); return sp
    if sp is None:
        UYUM.append((ne, py, None, 'JAMOVI_YOK' if JAMOVI else 'SPSS_YOK')); return py
    t = tol if tol is not None else max(5e-4, 1e-6 * abs(sp))
    UYUM.append((ne, py, sp, 'OK' if abs(py - sp) <= t else 'UYUMSUZ'))
    return sp


WA = 'Weighted Average'
sonuc = {'grup': GR, 'grup_baslik': (PD[GR].get('baslik') or GR) if GR else None, 'degiskenler': []}
NOT = []
for j, v in enumerate(DEG):
    bas = PD[v].get('baslik') or v
    by = (' BY %s' % GR) if GR else ''
    if JAMOVI:
        JV = (J.get('degiskenler') or {}).get(v) or {}
    else:
      H = calistir('k_' + v, ['EXAMINE VARIABLES=%s%s /PLOT NONE /STATISTICS DESCRIPTIVES /PERCENTILES(25,50,75) HAVERAGE /MISSING PAIRWISE /NOTOTAL.' % (v, by)])
    V = {'ad': v, 'baslik': bas, 'gruplar': []}
    eksik = 0
    for c in kodlar:
        x = sorted(r[j] for r in rows if r[j] is not None and (c is None or r[gi] == c))
        eksik += sum(1 for r in rows if r[j] is None and (c is None or r[gi] == c))
        g = gad(c)
        yol = [g] if c is not None else []
        if not x:
            NOT.append('%s: %s grubunda gözlem yok; bu grup çizilmedi.' % (bas, g)); continue
        Gr = {'kod': c, 'etiket': g, 'n': len(x)}
        if JAMOVI:
            D_ = JV.get('tum' if c is None else '%g' % c) or {}
            if 'hata' in D_: NOT.append('%s: %s grubunda jamovi uyarısı: %s' % (bas, g, D_['hata']))
            js = lambda k: (lambda y: None if not isinstance(y, (int, float)) or isinstance(y, bool) or y != y else float(y))(D_.get('%s[%s]' % (v, k)))
            Gr['med'] = kontrol('%s.medyan_%s' % (v, g), pct7(x, .5), js('median'))
            if len(x) >= 3:  # n<3: ceyreklik verilmez, grup cizilmez (tablolarla ayni kural)
                Gr['q1'] = kontrol('%s.q1_%s' % (v, g), pct7(x, .25), js('perc1'))
                Gr['q3'] = kontrol('%s.q3_%s' % (v, g), pct7(x, .75), js('perc2'))
            else:
                Gr['q1'] = Gr['q3'] = None
            Gr['min'] = kontrol('%s.min_%s' % (v, g), x[0], js('min'))
            Gr['max'] = kontrol('%s.max_%s' % (v, g), x[-1], js('max'))
            kontrol('%s.n_%s' % (v, g), float(len(x)), js('n'), 0)
        if not JAMOVI:
          Gr['med'] = kontrol('%s.medyan_%s' % (v, g), pct(x, .5), bul(H, 'Percentiles', WA, *(yol + ['50'])))
          q1, q3 = pct(x, .25), pct(x, .75)
          var = bul(H, 'Percentiles', WA, *(yol + ['50'])) is not None
          sq1, sq3 = bul(H, 'Percentiles', WA, *(yol + ['25'])), bul(H, 'Percentiles', WA, *(yol + ['75']))
          Gr['q1'] = kontrol('%s.q1_%s' % (v, g), q1, sq1) if (q1 is not None or sq1 is not None) else None
          Gr['q3'] = kontrol('%s.q3_%s' % (v, g), q3, sq3) if (q3 is not None or sq3 is not None) else None
          Gr['min'] = kontrol('%s.min_%s' % (v, g), x[0], bul(H, 'Descriptives', *(yol + ['Minimum', 'Statistic'])))
          Gr['max'] = kontrol('%s.max_%s' % (v, g), x[-1], bul(H, 'Descriptives', *(yol + ['Maximum', 'Statistic'])))
          kontrol('%s.n_%s' % (v, g), float(len(x)), bul(H, 'Case Processing Summary', *(yol + ['Valid', 'N'])), 0)
        if Gr['q1'] is None or Gr['q3'] is None:
            NOT.append(('%s: %s grubunda n=%d; n<3 olan grupta çeyreklik verilmediği için bu grup çizilmedi.' if JAMOVI else
                        '%s: %s grubunda n=%d; çeyreklikler HAVERAGE tanımıyla hesaplanamadı, bu grup çizilmedi.') % (bas, g, len(x)))
            V['gruplar'].append(Gr); continue
        caa = Gr['q3'] - Gr['q1']
        alt_s, ust_s = Gr['q1'] - 1.5 * caa, Gr['q3'] + 1.5 * caa
        ic = [y for y in x if alt_s - 1e-12 <= y <= ust_s + 1e-12]
        Gr['alt_biyik'] = min(ic) if ic else Gr['q1']
        Gr['ust_biyik'] = max(ic) if ic else Gr['q3']
        Gr['uc'] = [y for y in x if y < alt_s - 1e-12 or y > ust_s + 1e-12]
        Gr['degerler'] = x
        V['gruplar'].append(Gr)
    if eksik:
        NOT.append('%s: değeri eksik %d gözlem şekle alınmamıştır.' % (bas, eksik))
    if GR:
        eg = sum(1 for r in rows if r[gi] is None and r[j] is not None)
        if eg: NOT.append('%s: grup değeri eksik %d gözlem şekle alınmamıştır.' % (bas, eg))
    sonuc['degiskenler'].append(V)

if JAMOVI and not ISTENDI: UYUM[:] = [u for u in UYUM if u[3] == 'JAMOVI_YOK']
kotu = sum(1 for u in UYUM if u[3] != 'OK')
sonuc['kip'] = 'jamovi' if JAMOVI else ('dogrula' if DOGRULA else 'spss')
if JAMOVI: sonuc['motor'] = dict(J['motor'], jamovi=motor.surum().get('jamovi'))
sonuc['python_yedek'] = YEDEK
sonuc['arastirmaci_notu'] = NOT
sonuc['dogrulama'] = [{'ne': n_, 'python': p_, ('jamovi' if JAMOVI else 'spss'): s_, 'durum': d_} for n_, p_, s_, d_ in UYUM]
json.dump(sonuc, io.open(os.path.join(out, 'kutu.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for x_ in NOT: print('NOT: ' + x_)
for V in sonuc['degiskenler']:
    for g in V['gruplar']:
        if g.get('q1') is not None:
            print('%s | %s | n=%d medyan=%g C1=%g C3=%g biyik=%g..%g uc=%d' % (V['baslik'], g['etiket'] or 'tum', g['n'], g['med'], g['q1'], g['q3'], g['alt_biyik'], g['ust_biyik'], len(g['uc'])))
if ISTENDI:
    for n_, p_, s_, d_ in UYUM:
        if d_ != 'OK': print('%-10s %-28s py=%s ' % (d_, n_, p_) + ('jamovi' if JAMOVI else 'spss') + '=%s' % (s_,))
    print('dogrulama: %d/%d OK' % (len(UYUM) - kotu, len(UYUM)))
else:
    print('dogrulama: kapali (%s degerleri kullanildi; bagimsiz Python kontrolu icin --dogrula)' % ('jamovi' if JAMOVI else 'SPSS'))
if JAMOVI and any(u[3] == 'JAMOVI_YOK' for u in UYUM):
    print('DURDURULDU: jamovi ciktisinda beklenen deger(ler) yok (dogrulama uyumsuzlugu degil, motor sorunu): '
          + ', '.join(u[0] for u in UYUM if u[3] == 'JAMOVI_YOK')); sys.exit(2)
if kotu:
    print('DURDURULDU: uyumsuzluk var, sekil cizilmedi'); sys.exit(1)
if A.cizme:
    sys.exit(0)
if not JAMOVI: spv.bitir()
arg = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sekil.py'), 'kutu', out, '--dil', A.dil, '--ondalik', A.ondalik]
if A.gri: arg.append('--gri')
if A.noktalar: arg.append('--noktalar')
r = subprocess.run(arg)
sys.exit(r.returncode)

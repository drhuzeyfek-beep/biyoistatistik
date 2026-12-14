# -*- coding: utf-8 -*-
# Sagkalim analizi: Kaplan-Meier (gruplara gore), log-rank testi ve istenirse Cox orantili hazard modeli.
#   - KM: her grupta n, olay sayisi (%), medyan sagkalim (%95 GA; SPSS KM: medyan +- 1.96 x SE) ve istenen
#     zamanlarda (--zamanlar) S(t) (%95 GA, log(-log) donusumu). Gruplar log-rank (Mantel-Cox) ile karsilastirilir.
#   - Cox: ENTER, baglarda Breslow (SPSS COXREG); kategorik degiskende en kucuk kod referans (kukla degiskenler
#     betik tarafindan olusturulur), eksik veri liste bazinda dislanir. Orantili hazard varsayimi her parametre
#     icin zamana bagli x*ln(t) terimiyle sinanir (SPSS TIME PROGRAM); sonuc arastirmaci notunda.
#   - Olay: --olay degiskeninin buyuk kodlu duzeyi (--olay-kod ile degisir); digerleri sansurlu.
# Sayilar SPSS KM ve COXREG ciktisindan alinir; --dogrula ile her sayi Python'da (sagkalim_istat.py)
# bagimsiz hesaplanir, tek uyumsuzlukta tablo.md yazilmaz.
#
# SPSS KM medyan GA'sinda z=1.96 (yuvarlanmis) kullanir; betik de ayni sabiti kullanir.
# Kullanim: spss_py.sh sagkalim.py temiz.sav plan.json cikti --sure <v> --olay <v> [--olay-kod <kod|etiket>]
#           [--grup <v>] [--cox "x1,x2"] [--zamanlar "12,24"] [--dogrula]
# Cikis kodlari: 0 basarili, 1 dogrulama basarisiz, 2 kullanim/veri hatasi, 3 SPSS Python yok (spss_py.sh).
import sys, os, io, json, math, locale, argparse
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor
from istat import holm, chi2_p
from sagkalim_istat import km, medyan, medyan_r, medyan_se, s_zamanda, loglog_ga, logrank, cox, skor_testi, Z975
ESIK_GRUP = 10
ESIK_EPV = 10

ap = argparse.ArgumentParser()
ap.add_argument('sav'); ap.add_argument('plan'); ap.add_argument('cikti')
ap.add_argument('--sure', required=True); ap.add_argument('--olay', required=True); ap.add_argument('--olay-kod', dest='olay_kod')
ap.add_argument('--grup'); ap.add_argument('--cox'); ap.add_argument('--zamanlar')
ap.add_argument('--dogrula', action='store_true')
A = ap.parse_args()
DOGRULA = A.dogrula
ISTENDI = DOGRULA  # --dogrula verildi mi
sav, out = os.path.abspath(A.sav), os.path.abspath(A.cikti)
JAMOVI = motor.jamovi_mi(sav)
if JAMOVI:
    DOGRULA = True  # jamovi: degerler hep karsilastirma yolundan gecer (eksik deger denetimi); uyum yalniz --dogrula ile degerlendirilir
    sys.stdout.reconfigure(encoding='utf-8')
plan = json.load(io.open(A.plan, encoding='utf-8'))
PD = {d['spss_ad']: d for d in plan['degiskenler']}


def dur(msj):
    print('DURDURULDU: ' + msj); sys.exit(2)


COX = [x.strip() for x in (A.cox or '').split(',') if x.strip()]
if len(set(COX)) != len(COX): dur('--cox listesinde ayni degisken birden fazla')
ZAM = []
if A.zamanlar:
    try:
        ZAM = [float(x) for x in A.zamanlar.split(',') if x.strip()]
    except ValueError:
        dur('--zamanlar sayi listesi olmali (or. "12,24,36")')
    if any(z <= 0 for z in ZAM): dur('--zamanlar pozitif olmali')
for v in [A.grup] + COX:
    if v and v in (A.sure, A.olay): dur('%s hem sure/olay hem grup/aciklayici olarak verilemez' % v)
if A.grup and A.grup in COX:
    pass  # grup Cox modelinde aciklayici olabilir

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
    spss.Submit('SET OLANG=ENGLISH DECIMAL=DOT TVARS=NAMES TNUMBERS=VALUES.\nGET FILE=%s.' % q(sav.replace(os.sep, '/')))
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


def bas(v): return PD[v].get('baslik') or v
def vet(v, c): return str(etiket.get(v, {}).get(float(c), '%g' % c)).strip()


if plan_tip(A.sure) != 'sayisal': dur('sure degiskeni %s plan.json icinde sayisal olmali' % A.sure)
if plan_tip(A.olay) != 'kategorik': dur('olay degiskeni %s plan.json icinde kategorik olmali' % A.olay)
GR = A.grup
if GR and plan_tip(GR) != 'kategorik': dur('grup degiskeni %s plan.json icinde kategorik olmali' % GR)
for v in COX:
    if plan_tip(v) not in ('sayisal', 'kategorik'): dur('aciklayici %s sayisal ya da kategorik olmali' % v)
tum = [A.sure, A.olay] + ([GR] if GR else []) + [v for v in COX if v != GR]
idx = {v: i for i, v in enumerate(tum)}
if JAMOVI:
    rows = list(zip(*[KOLV[v] for v in tum]))
else:
    cur = spss.Cursor([ADLAR.index(v) for v in tum], accessType='r'); rows = cur.fetchall(); cur.close()
CAKISAN = [v for v in ADLAR if v.upper() == 'T_COV_' or v.lower().startswith('d_') and any(v.lower().startswith('d_%s_' % c.lower()) for c in COX)]
if CAKISAN and not JAMOVI:  # jamovi kipinde calisma degiskeni olusturulmaz
    dur('veride betigin calisma degiskenleriyle ayni adli degisken var (%s); adi veri-temizle oncesinde degistirilmeli.' % ', '.join(CAKISAN))
neg = [r for r in rows if r[0] is not None and r[0] < 0]
if neg: dur('sure degiskeninde %d negatif deger var; veri kontrolunde duzeltilmeli' % len(neg))
okod = sorted(set(r[1] for r in rows if r[1] is not None))
if len(okod) != 2:
    dur('olay degiskeni %s veride tam iki duzeyli olmali; bulunan: %s' % (A.olay, ', '.join('%g=%s' % (c, vet(A.olay, c)) for c in okod) or 'yok'))
if A.olay_kod:
    es = [c for c in okod if A.olay_kod.strip().casefold() in ('%g' % c, vet(A.olay, c).casefold())]
    if len(es) != 1: dur('--olay-kod %s olay duzeylerinden biri olmali: %s' % (A.olay_kod, ', '.join('%g=%s' % (c, vet(A.olay, c)) for c in okod)))
    OK_ = es[0]; OK_BEL = True
else:
    OK_ = okod[-1]; OK_BEL = False
SK_ = [c for c in okod if c != OK_][0]
if GR:
    gkod = sorted(set(r[idx[GR]] for r in rows if r[idx[GR]] is not None))
    if len(gkod) < 2: dur('grup degiskeni %s veride en az iki duzeyli olmali' % GR)
    if len(gkod) > 8: dur('grup degiskeni %s %d duzeyli; en cok 8 grup karsilastirilir' % (GR, len(gkod)))
else:
    gkod = [None]

# ---------------- SPSS yardimcilari ----------------
os.makedirs(out, exist_ok=True)


def jsay(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)): return None
    return None if math.isnan(x) or math.isinf(x) else float(x)


def liste(x):  # R tek elemanli vektoru skaler yazar
    return [] if x is None else (x if isinstance(x, list) else [x])


def r_cagir(ad, ek):
    is_ = {'veri': sav, 'meta': os.path.join(os.path.dirname(sav), motor.META), 'sure': A.sure, 'olay': A.olay, 'olay_kod': OK_,
           'grup': GR, 'gkod': [c for c in gkod if c is not None], 'zamanlar': ZAM, 'km': False, 'kolon': [], 'ph': False}
    is_.update(ek)
    try:
        return motor.r_calistir('sag', is_, os.path.join(out, '_motor'), ad)[0]
    except motor.MotorHatasi as e:
        dur(str(e))


if not JAMOVI:
    import spv
    spv.baslat(out)
NS = '{http://www.ibm.com/software/analytics/spss/xml/oms}'


def calistir(ad, komutlar, zorunlu=True):
    f = os.path.join(out, ad + '.xml').replace(os.sep, '/')
    try:
        spss.Submit('\n'.join(["OMS /SELECT TABLES /DESTINATION FORMAT=OXML OUTFILE=%s /TAG='k'." % q(f)] + komutlar + ["OMSEND TAG=['k']."]))
    except Exception as e:
        try: spss.Submit("OMSEND TAG=['k'].")
        except Exception: pass
        dur('SPSS komutu calismadi (%s). KM ve COXREG komutlari SPSS Advanced Statistics modulunu gerektirir; '
            'lisansta bu modul olmayabilir. Ayrinti spss_cikti.spv dosyasinda.' % e)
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
    if os.environ.get('BIYO_YOL') == '1':
        for st, yol, n in H:
            if n is not None: print('  YOL %s | %s | %s' % (st, ' > '.join(y for y in yol if y), n))
    return H


def _es(y, a):
    if isinstance(a, float):
        try: return abs(float(y) - a) < 1e-9
        except ValueError: return False
    return y.lower().startswith(a[1:].lower()) if a.startswith('~') else y.lower() == a.lower()


def bul(H, st, *parca):
    for s, yol, n in H:
        if n is None or (st and (s or '').lower() != st.lower()): continue
        i = 0
        for p in parca:
            while i < len(yol) and not _es(yol[i], p): i += 1
            if i == len(yol): break
            i += 1
        else:
            return n
    return None


UYUM, YEDEK = [], []


def kontrol(ne, py, sp, tol=None, bos_olabilir=False):
    # bos_olabilir: deger tanimli olarak yok olabilir (or. ulasilmayan GA siniri); bir tarafta var digerinde yoksa uyumsuzluktur
    if not DOGRULA:
        if sp is None and py is not None: YEDEK.append(ne)
        return py if sp is None else sp
    if py is None or (isinstance(py, float) and py != py):
        UYUM.append((ne, py, sp, 'OK' if sp is None else 'UYUMSUZ')); return sp
    if sp is None:
        UYUM.append((ne, py, None, 'UYUMSUZ' if bos_olabilir else ('JAMOVI_YOK' if JAMOVI else 'SPSS_YOK'))); return py
    t = tol if tol is not None else max(1e-6, 1e-6 * abs(sp))
    UYUM.append((ne, py, sp, 'OK' if abs(py - sp) <= t else 'UYUMSUZ'))
    return sp


NOT = []
sonuc = {'sure': A.sure, 'sure_baslik': bas(A.sure), 'olay': A.olay, 'olay_baslik': bas(A.olay),
         'olay_kod': {'kod': OK_, 'etiket': vet(A.olay, OK_), 'belirtildi': OK_BEL}, 'sansur_kod': {'kod': SK_, 'etiket': vet(A.olay, SK_)},
         'grup': GR, 'grup_baslik': bas(GR) if GR else None, 'zamanlar': ZAM, 'gruplar': [], 'logrank': None}

# ---------------- Kaplan-Meier ----------------
km_rows = [r for r in rows if r[0] is not None and r[1] is not None and (not GR or r[idx[GR]] is not None)]
dis_km = len(rows) - len(km_rows)
if dis_km:
    NOT.append('Kaplan-Meier: süre, olay%s değeri eksik %d hasta analize alınmamıştır (analiz n=%d).' % (' ya da grup' if GR else '', dis_km, len(km_rows)))
if not km_rows: dur('analiz edilecek hasta yok')
if sum(1 for r in km_rows if r[1] == OK_) == 0: dur('hic olay yok (%s = %s); sagkalim analizi yapilamaz' % (bas(A.olay), vet(A.olay, OK_)))
by = (' BY %s' % GR) if GR else ''
if JAMOVI:
    J = r_cagir('sag_km', {'km': True}); H = None
    print('motor: jamovi %s (R %s, survival %s)' % (motor.surum().get('jamovi'), J['motor']['R'], J['motor']['survival']))
    for k_, m_ in (J.get('hatalar') or {}).items(): NOT.append('jamovi (R) hatası (%s): %s' % (k_, m_))
else:
  H = calistir('km', ['KM %s%s /STATUS=%s(%g) /PRINT TABLE MEAN /PERCENTILES%s.' % (A.sure, by, A.olay, OK_, ' /TEST LOGRANK /COMPARE OVERALL POOLED' if GR else '')])
for c in gkod:
    gr_ = [r for r in km_rows if c is None or r[idx[GR]] == c]
    yol = [float(c)] if c is not None else []
    ad_ = vet(GR, c) if c is not None else 'Tüm hastalar'
    t_ = [r[0] for r in gr_]; e_ = [1 if r[1] == OK_ else 0 for r in gr_]
    G = {'kod': c, 'etiket': ad_, 'n': len(gr_), 'olay_n': sum(e_)}
    if not gr_:
        NOT.append('%s grubunda hasta yok.' % ad_); continue
    if JAMOVI:
        JG = (J.get('gruplar') or {}).get('tum' if c is None else '%g' % c) or {}
        kontrol('%s.n' % ad_, float(G['n']), jsay(JG.get('n')), 0)
        kontrol('%s.olay' % ad_, float(G['olay_n']), jsay(JG.get('olay')), 0)
        T = km(t_, e_)
        py_olay = [(r['t'], r['S'], r['se']) for r in T if r['d']]
        jt, jS, jse = liste(JG.get('olay_t')), liste(JG.get('olay_S')), liste(JG.get('olay_se'))
        # S=0 olan noktada R'in standart hatasi tanimsiz (Inf -> null); Python 0 yazar (SPSS gibi)
        jse = [0.0 if (b is None and jsay(a) == 0.0) else b for a, b in zip(jS, jse)]
        r_olay = [(jsay(a), jsay(b), jsay(c_)) for a, b, c_ in zip(jt, jS, jse)]
        kontrol('%s.km_olay_zamani_sayisi' % ad_, float(len(py_olay)), float(len(r_olay)) if 'olay_t' in JG else None, 0)
        if len(py_olay) == len(r_olay) and py_olay:
            if any(None in x for x in r_olay):
                kontrol('%s.km_eksik_deger' % ad_, 0.0, None)
            else:
                kontrol('%s.km_S_en_buyuk_fark' % ad_, 0.0, max(abs(a[1] - b[1]) for a, b in zip(py_olay, r_olay)), 1e-6)
                kontrol('%s.km_SE_en_buyuk_fark' % ad_, 0.0, max(abs(a[2] - b[2]) for a, b in zip(py_olay, r_olay)), 1e-6)
                kontrol('%s.km_zaman_en_buyuk_fark' % ad_, 0.0, max(abs(a[0] - b[0]) for a, b in zip(py_olay, r_olay)), 1e-9)
        egri = py_olay
        G['egri'] = [list(x) for x in egri]
        G['sansur'] = sorted(set(r['t'] for r in T if r['c']))
        G['veri'] = sorted(zip(t_, e_))
        md_, ma_, mu_ = medyan_r(T)
        G['medyan'] = kontrol('%s.medyan' % ad_, md_, jsay(JG.get('medyan')), 1e-9, bos_olabilir=True)
        G['medyan_se'] = None  # R yonteminde medyanin standart hatasi yok; GA guven bantlarindan
        G['medyan_alt'] = kontrol('%s.medyan_ga_alt' % ad_, ma_, jsay(JG.get('medyan_alt')), 1e-9, bos_olabilir=True)
        G['medyan_ust'] = kontrol('%s.medyan_ga_ust' % ad_, mu_, jsay(JG.get('medyan_ust')), 1e-9, bos_olabilir=True)
    else:
        kontrol('%s.n' % ad_, float(G['n']), bul(H, 'Case Processing Summary', *(yol + ['Total N'])) if c is not None else bul(H, 'Case Processing Summary', 'Total N'), 0)
        kontrol('%s.olay' % ad_, float(G['olay_n']), bul(H, 'Case Processing Summary', *(yol + ['N of Events'])) if c is not None else bul(H, 'Case Processing Summary', 'N of Events'), 0)
        T = km(t_, e_)
        # SPSS yasam tablosu: olay satirlarindaki (son bagli satir) S ve SE
        sat = {}
        for s, yl, n in H:
            if s != 'Survival Table' or n is None: continue
            if c is not None and not any(_es(y, float(c)) for y in yl[:3]): continue
            if 'Number' not in yl: continue
            k = yl[yl.index('Number') + 1]
            r_ = sat.setdefault(k, {})
            son = yl[-1]
            if son == 'Time': r_['t'] = n
            elif son == 'Estimate': r_['S'] = n
            elif son == 'Std. Error': r_['se'] = n
        sp_olay = sorted((r_['t'], r_['S'], r_.get('se')) for r_ in sat.values() if 'S' in r_ and 't' in r_)
        py_olay = [(r['t'], r['S'], r['se']) for r in T if r['d']]
        kontrol('%s.km_olay_zamani_sayisi' % ad_, float(len(py_olay)), float(len(sp_olay)), 0)
        if len(py_olay) == len(sp_olay) and py_olay:
            kontrol('%s.km_S_en_buyuk_fark' % ad_, 0.0, max(abs(a[1] - b[1]) for a, b in zip(py_olay, sp_olay)), 1e-6)
            kontrol('%s.km_SE_en_buyuk_fark' % ad_, 0.0, max(abs(a[2] - (b[2] or 0)) for a, b in zip(py_olay, sp_olay)), 1e-6)
            kontrol('%s.km_zaman_en_buyuk_fark' % ad_, 0.0, max(abs(a[0] - b[0]) for a, b in zip(py_olay, sp_olay)), 1e-9)
            egri = [(a, b, s) for a, b, s in sp_olay]
        else:
            egri = py_olay
        G['egri'] = [list(x) for x in egri]
        G['sansur'] = sorted(set(r['t'] for r in T if r['c']))
        G['veri'] = sorted(zip(t_, e_))
        md_py = medyan(T)
        MMT = 'Means and Medians for Survival Time'
        # bir grupta hic olay yoksa SPSS ortalama/medyan tablosunu yazmaz; medyan ve SE Percentiles tablosunda da var
        md_sp = bul(H, MMT, *(yol + ['Median', 'Estimate']))
        ms_sp = bul(H, MMT, *(yol + ['Median', 'Std. Error']))
        if md_sp is None:
            md_sp = bul(H, 'Percentiles', *(yol + ['50.0%', 'Estimate']))
            ms_sp = bul(H, 'Percentiles', *(yol + ['50.0%', 'Std. Error']))
        G['medyan'] = kontrol('%s.medyan' % ad_, md_py, md_sp, 1e-9)
        G['medyan_se'] = kontrol('%s.medyan_se' % ad_, medyan_se(T, md_py), ms_sp, 1e-6)
        if G['medyan'] is not None and G['medyan_se'] is not None:
            la, ua = bul(H, MMT, *(yol + ['Median', 'Lower Bound'])), bul(H, MMT, *(yol + ['Median', 'Upper Bound']))
            if la is None and md_sp is not None and ms_sp is not None:
                la, ua = md_sp - 1.96 * ms_sp, md_sp + 1.96 * ms_sp
            G['medyan_alt'] = kontrol('%s.medyan_ga_alt' % ad_, G['medyan'] - 1.96 * G['medyan_se'], la, 1e-5)
            G['medyan_ust'] = kontrol('%s.medyan_ga_ust' % ad_, G['medyan'] + 1.96 * G['medyan_se'], ua, 1e-5)
        else:
            G['medyan_alt'] = G['medyan_ust'] = None
    # istenen zamanlarda S(t): SPSS'in (dogrulanmis) yasam tablosundan; GA log(-log) donusumuyle
    G['zamanda'] = []
    for z in ZAM:
        S, se = 1.0, 0.0
        for a, b, s in egri:
            if a <= z: S, se = b, (s or 0.0)
        risk = sum(1 for x in t_ if x >= z)
        alt, ust = loglog_ga(S, se)
        G['zamanda'].append({'t': z, 'S': S, 'se': se, 'alt': alt, 'ust': ust, 'risk': risk})
        if JAMOVI:  # ayni zamandaki R degerleri (summary(survfit, times)); bantlar yalniz 0<S<1 iken tanimli
            JZ = JG.get('zamanda') or {}
            zi = [i_ for i_, x_ in enumerate(liste(JZ.get('t'))) if jsay(x_) is not None and abs(x_ - z) < 1e-9]
            rz = (lambda k_: jsay(liste(JZ.get(k_))[zi[0]]) if zi and zi[0] < len(liste(JZ.get(k_))) else None)
            Zs = G['zamanda'][-1]
            Zs['S'] = kontrol('%s.S_%g' % (ad_, z), Zs['S'], rz('S'), 1e-9)
            if 0 < Zs['S'] < 1:
                Zs['alt'] = kontrol('%s.S_alt_%g' % (ad_, z), Zs['alt'], rz('alt'), 1e-6, bos_olabilir=True)
                Zs['ust'] = kontrol('%s.S_ust_%g' % (ad_, z), Zs['ust'], rz('ust'), 1e-6, bos_olabilir=True)
            kontrol('%s.risk_%g' % (ad_, z), float(risk), rz('risk'), 0)
        if risk == 0:
            NOT.append('%s: %g zamanında risk altında hasta kalmamıştır; bu zamandaki sağkalım tahmini son gözlemden taşınmıştır ve yorumlanmamalıdır.' % (ad_, z))
    if G['n'] < ESIK_GRUP:
        NOT.append('%s grubunda %d hasta var (%d\'dan az); Kaplan-Meier tahminleri ve güven aralıkları güvenilir olmayabilir.' % (ad_, G['n'], ESIK_GRUP))
    if G['medyan'] is None:
        NOT.append('%s: sağkalım olasılığı izlem süresince 0.5\'in altına inmediği için medyan sağkalım hesaplanamamıştır ("ulaşılmadı").' % ad_)
    elif JAMOVI and G['medyan_ust'] is None:
        NOT.append('%s: medyan sağkalımın %%95 GA %s sınırı, sağkalım eğrisinin güven bandı izlem süresince 0.5\'in altına inmediği için hesaplanamamıştır (tabloda "ulaşılmadı").'
                   % (ad_, 'alt ve üst' if G['medyan_alt'] is None else 'üst'))
    elif not JAMOVI and G['medyan_se'] is None:
        NOT.append('%s: medyan sağkalımın standart hatası hesaplanamadığı için güven aralığı verilmemiştir.' % ad_)
    sonuc['gruplar'].append(G)
if GR:
    t_ = [r[0] for r in km_rows]; e_ = [1 if r[1] == OK_ else 0 for r in km_rows]; g_ = [r[idx[GR]] for r in km_rows]
    LR = logrank(t_, e_, g_)
    JL = (J.get('logrank') or {}) if JAMOVI else {}
    if JAMOVI: bul = lambda H_, st_, a_, k_: jsay(JL.get({'Chi-Square': 'ki2', 'df': 'df', 'Sig.': 'p'}[k_]))
    L = {'ki2': kontrol('logrank.ki2', LR['ki2'], bul(H, 'Overall Comparisons', '~Log Rank', 'Chi-Square'), 1e-5),
         'df': kontrol('logrank.df', float(LR['df']), bul(H, 'Overall Comparisons', '~Log Rank', 'df'), 0),
         'p': kontrol('logrank.p', LR['p'], bul(H, 'Overall Comparisons', '~Log Rank', 'Sig.'), 1e-6)}
    sonuc['logrank'] = L

# ---------------- Cox ----------------
COXR = None
if COX:
    kat = [v for v in COX if PD[v]['tip'] == 'kategorik']
    cx_rows = [r for r in rows if r[0] is not None and r[1] is not None and all(r[idx[v]] is not None for v in COX)]
    dis = len(rows) - len(cx_rows)
    kolon = []  # (ad, degisken, kod)
    ref = {}
    for v in COX:
        if v in kat:
            kd = sorted(set(r[idx[v]] for r in cx_rows))
            if len(kd) < 2: dur('aciklayici %s tam veride tek duzeyli' % v)
            ref[v] = kd[0]
            bos = [c for c in kd if not any(r[idx[v]] == c and r[1] == OK_ for r in cx_rows)]
            if bos:
                dur('%s degiskeninin %s duzeyinde hic olay yok; bu duzey icin hazard orani tahmin edilemez (tam ayrisma). '
                    'Degisken Cox modelinden cikarilmali ya da duzeyler (arastirmaci karariyla) birlestirilmeli.'
                    % (v, ', '.join('%g=%s' % (c, vet(v, c)) for c in bos)))
            for c in kd[1:]:
                kolon.append(('d_%s_%d' % (v, int(c)) if float(c).is_integer() else 'd_%s_%s' % (v, ('%g' % c).replace('.', '_').replace('-', 'm')), v, c))
        else:
            kolon.append((v, v, None))
    X = [[(1.0 if r[idx[v]] == c else 0.0) if c is not None else float(r[idx[v]]) for _, v, c in kolon] for r in cx_rows]
    t_ = [r[0] for r in cx_rows]; e_ = [1 if r[1] == OK_ else 0 for r in cx_rows]
    olay_n = sum(e_)
    if olay_n < 2: dur('Cox modeli icin tam veride en az iki olay gerekir (olay=%d)' % olay_n)
    if len(cx_rows) <= len(kolon) + 1: dur('tam olgu sayisi (%d) %d parametreli Cox modeli icin yetersiz' % (len(cx_rows), len(kolon)))
    kom = []
    for ad, v, c in kolon:
        if c is not None:
            kom.append('COMPUTE %s = (%s = %s).' % (ad, v, repr(float(c))))
    if kom and not JAMOVI: spss.Submit(kom + ['EXECUTE.'])  # eksik v -> kukla da eksik: COXREG liste bazinda disler
    adlar = ' '.join(a for a, _, _ in kolon)
    KR = 'BCON(1E-8) LCON(1E-8) ITERATE(100)'
    if JAMOVI:
        JC = r_cagir('sag_cox', {'kolon': [{'ad': a_, 'degisken': v_, 'kod': c_} for a_, v_, c_ in kolon], 'ph': not any(x == 0 for x in t_)})
        for k_, m_ in (JC.get('hatalar') or {}).items(): NOT.append('jamovi (R) hatası (%s): %s' % (k_, m_))
        JX = JC.get('cox') or {}
        def cx(k_, j_=None):
            v_ = liste(JX.get(k_)) if j_ is not None else JX.get(k_)
            return jsay(v_[j_] if j_ is not None and j_ < len(v_) else (None if j_ is not None else v_))
        def cph(j_, k_):
            L_ = liste(JC.get('ph'))
            return jsay((L_[j_] or {}).get(k_)) if j_ < len(L_) and isinstance(L_[j_], dict) else None
    else:
      Hc = calistir('cox', ['COXREG %s /STATUS=%s(%g) /METHOD=ENTER %s /PRINT=CI(95) /CRITERIA=%s.' % (A.sure, A.olay, OK_, adlar, KR)])
    try:
        C = cox(t_, e_, X)
    except ValueError:
        dur('Cox modeli kestirilemedi (tekil bilgi matrisi: degiskenler arasinda tam dogrusal baglanti ya da bos kategori olabilir)')
    if not C['yakinsadi'] or any(abs(b) > 15 for b in C['b']):
        NOT.append('Cox modelinde katsayılardan biri çok büyük (|B|>15) ya da model yakınsamadı; bir kategoride hiç olay olmaması (tam ayrışma) olası. Bu satırların HR ve GA değerleri yorumlanmamalıdır.')
    kontrol('cox.n_olay', float(olay_n), cx('olay') if JAMOVI else bul(Hc, 'Case Processing Summary', '~Cases available', 'Event', 'N'), 0)
    kontrol('cox.n', float(len(cx_rows)), cx('n') if JAMOVI else bul(Hc, 'Case Processing Summary', '~Cases available', 'Total', 'N'), 0)
    K = []
    for j, (ad, v, c) in enumerate(kolon):
        R = {'ad': ad, 'degisken': v, 'kod': c}
        VE = 'Variables in the Equation'
        R['B'] = kontrol(ad + '.B', C['b'][j], (cx('B', j) if JAMOVI else bul(Hc, VE, ad, 'B')), 1e-6)
        R['SE'] = kontrol(ad + '.SE', C['se'][j], (cx('SE', j) if JAMOVI else bul(Hc, VE, ad, 'SE')), 1e-6)
        R['Wald'] = kontrol(ad + '.Wald', C['wald'][j], ((cx('z', j) ** 2 if cx('z', j) is not None else None) if JAMOVI else bul(Hc, VE, ad, 'Wald')), max(1e-5, 1e-6 * C['wald'][j]))
        R['p'] = kontrol(ad + '.p', C['p'][j], (cx('p', j) if JAMOVI else bul(Hc, VE, ad, 'Sig.')), 1e-6)
        R['HR'] = kontrol(ad + '.HR', C['HR'][j], (cx('HR', j) if JAMOVI else bul(Hc, VE, ad, 'Exp(B)')), max(1e-6, 1e-6 * C['HR'][j]))
        R['alt'] = kontrol(ad + '.HR_alt', C['alt'][j], (cx('alt', j) if JAMOVI else bul(Hc, VE, ad, '~95', 'Lower')), max(1e-6, 1e-6 * C['alt'][j]))
        R['ust'] = kontrol(ad + '.HR_ust', C['ust'][j], (cx('ust', j) if JAMOVI else bul(Hc, VE, ad, '~95', 'Upper')), max(1e-6, 1e-6 * C['ust'][j]))
        K.append(R)
    OM = 'Omnibus Tests of Model Coefficients'
    if JAMOVI:
        m2ll = cx('m2ll')
    else:
        ll = [n for s, yl, n in Hc if s == OM and yl and yl[-1] == '-2 Log Likelihood' and n is not None]
        m2ll0, m2ll = (ll + [None, None])[:2] if len(ll) >= 2 else (None, ll[0] if ll else None)
    COXR = {'n': len(cx_rows), 'olay_n': olay_n, 'dislanan': dis, 'katsayilar': K, 'referans': ref,
            '-2LL': kontrol('cox.-2LL', -2 * C['LL'], m2ll, 1e-5),
            'lr': {'ki2': kontrol('cox.lr_ki2', C['ki2_lr'], (cx('lr') if JAMOVI else bul(Hc, OM, 'Change From Previous Step', 'Chi-square')), 1e-5),
                   'df': len(kolon), 'p': None},
            'skor': None, 'EPV': olay_n / float(len(kolon)), 'ph': []}
    COXR['lr']['df'] = int(kontrol('cox.lr_df', float(len(kolon)), (cx('lr_df') if JAMOVI else bul(Hc, OM, 'Change From Previous Step', 'df')), 0))
    COXR['lr']['p'] = kontrol('cox.lr_p', chi2_p(C['ki2_lr'], len(kolon)), (cx('lr_p') if JAMOVI else bul(Hc, OM, 'Change From Previous Step', 'Sig.')), 1e-6)
    sk = skor_testi(t_, e_, X)
    COXR['skor'] = {'ki2': kontrol('cox.skor_ki2', sk['ki2'], (cx('skor') if JAMOVI else bul(Hc, OM, 'Overall (score)', 'Chi-square')), 1e-5), 'df': sk['df'],
                    'p': kontrol('cox.skor_p', sk['p'], (cx('skor_p') if JAMOVI else bul(Hc, OM, 'Overall (score)', 'Sig.')), 1e-6)}
    if dis:
        NOT.append('Cox modeli: süre, olay ya da açıklayıcı değişkenlerden biri eksik %d hasta analize alınmamıştır (liste bazında dışlama; analiz n=%d, olay %d).' % (dis, len(cx_rows), olay_n))
    if COXR['EPV'] < ESIK_EPV:
        NOT.append('Parametre başına olay sayısı (EPV) %.1f; %d\'un altında olduğu için model aşırı uyum gösterebilir ve HR tahminleri kararsız olabilir.' % (COXR['EPV'], ESIK_EPV))
    # orantili hazard: her parametre icin x*ln(t) terimi (TIME PROGRAM), tam modelde
    sifir = sum(1 for x in t_ if x == 0)
    if sifir:
        NOT.append('Süre değeri 0 olan %d hasta olduğu için ln(t) tanımsızdır; orantılı hazard varsayımı zamana bağlı terimle sınanmamıştır.' % sifir)
    for j, (ad, v, c) in enumerate([] if sifir else kolon):
        if not JAMOVI:
          Hp = calistir('ph_%d' % (j + 1), ['TIME PROGRAM.', 'COMPUTE T_COV_ = %s * LN(T_).' % ad,
                                          'COXREG %s /STATUS=%s(%g) /METHOD=ENTER %s T_COV_ /CRITERIA=%s.' % (A.sure, A.olay, OK_, adlar, KR)])
        try:
            P = cox(t_, e_, X, td=[j])
            pb, pp = P['b'][-1], P['p'][-1]
        except ValueError:
            pb = pp = None
        ph = {'ad': ad, 'B': kontrol(ad + '.ph_B', pb, cph(j, 'B') if JAMOVI else bul(Hp, 'Variables in the Equation', 'T_COV_', 'B'), 1e-5),
              'p': kontrol(ad + '.ph_p', pp, cph(j, 'p') if JAMOVI else bul(Hp, 'Variables in the Equation', 'T_COV_', 'Sig.'), 1e-5)}
        COXR['ph'].append(ph)
    sonuc['cox'] = COXR

# ---------------- cikti ----------------
def fp(p): return '–' if p is None or p != p else ('<0.001' if p < 0.001 else '%.3f' % p)
def f2(x): return '–' if x is None or x != x else '%.2f' % x
def f3(x): return '–' if x is None or x != x else ('%.3f' % x).replace('-0.000', '0.000')
def fz(x): return ('%.2f' % x).rstrip('0').rstrip('.') if x is not None else '–'
def yuzde(x): return '%.1f' % (100 * x)
if JAMOVI and not ISTENDI: UYUM[:] = [u for u in UYUM if u[3] == 'JAMOVI_YOK']
kotu = sum(1 for u in UYUM if u[3] != 'OK')
BIRIM = bas(A.sure)
bas1 = [bas(GR) if GR else 'Grup', 'n', 'Olay, n (%)', 'Medyan sağkalım (%95 GA)'] + ['Sağkalım t=%s, %% (%%95 GA)' % fz(z) for z in ZAM] + (['p'] if GR else [])
L = ['| ' + ' | '.join(bas1) + ' |', '|' + '---|' * len(bas1)]
for i, G in enumerate(sonuc['gruplar']):
    if G['medyan'] is None:
        mtx = 'Ulaşılmadı'
    elif G['medyan_alt'] is None:
        mtx = '%s (–)' % f2(G['medyan'])
    elif G['medyan_ust'] is None:  # jamovi (R yontemi): ust sinir ulasilmadi
        mtx = '%s (%s–ulaşılmadı)' % (f2(G['medyan']), f2(G['medyan_alt']))
    else:
        mtx = '%s (%s–%s)' % (f2(G['medyan']), f2(max(0.0, G['medyan_alt'])), f2(G['medyan_ust']))
        if G['medyan_alt'] < 0 and not JAMOVI:
            NOT.append('%s: medyan sağkalımın %%95 GA alt sınırı SPSS\'te negatif (%s) çıktığı için tabloda 0 gösterilmiştir.' % (G['etiket'], f2(G['medyan_alt'])))
    hz = []
    for Z in G['zamanda']:
        hz.append('%s (%s–%s)' % (yuzde(Z['S']), yuzde(Z['alt']), yuzde(Z['ust'])) if Z['alt'] is not None else '%s (–)' % yuzde(Z['S']))
    sat = [G['etiket'], '%d' % G['n'], '%d (%s)' % (G['olay_n'], yuzde(G['olay_n'] / float(G['n'])))] + [mtx] + hz
    if GR:
        sat.append(fp(sonuc['logrank']['p']) + 'ᵃ' if i == 0 else '')
    L.append('| ' + ' | '.join(sat) + ' |')
ALT = []
if GR:
    ALT.append('ᵃ Log-rank (Mantel-Cox) testi: χ²(%d)=%.2f.' % (sonuc['logrank']['df'], sonuc['logrank']['ki2']))
ALT.append('Sağkalım Kaplan-Meier yöntemiyle kestirilmiştir. Olay: %s = %s; diğer hastalar son izlem zamanında sansürlenmiştir. Süre: %s.'
           % (bas(A.olay), vet(A.olay, OK_), BIRIM))
ALT.append(('Medyan sağkalım için %95 GA, Kaplan-Meier eğrisinin log(−log) dönüşümlü %95 güven sınırlarının 0.5 düzeyine indiği zamanlardır (Brookmeyer-Crowley yöntemi).'
            if JAMOVI else 'Medyan sağkalım için %95 GA, SPSS Kaplan-Meier çıktısındaki standart hatayla (medyan ± 1.96 × SH) verilmiştir.')
           + (' Belirli zamanlardaki sağkalım için %95 GA log(−log) dönüşümüyle hesaplanmıştır.' if ZAM else ''))
ALT.append('Kısaltmalar: GA: güven aralığı.')
L2 = []
if COXR:
    bas2 = ['Değişken', 'B', 'SH', 'Wald', 'p', 'HR', '%95 GA (HR)']
    L2 = ['| ' + ' | '.join(bas2) + ' |', '|' + '---|' * len(bas2)]
    yaz_ = set()
    for R in COXR['katsayilar']:
        v = R['degisken']
        if R['kod'] is None:
            L2.append('| %s | %s | %s | %s | %s | %s | %s – %s |' % (bas(v), f3(R['B']), f3(R['SE']), f3(R['Wald']), fp(R['p']), f2(R['HR']), f2(R['alt']), f2(R['ust'])))
        else:
            if v not in yaz_:
                L2.append('| %s (ref: %s) | | | | | | |' % (bas(v), vet(v, COXR['referans'][v])))
                yaz_.add(v)
            L2.append('| &nbsp;&nbsp;%s | %s | %s | %s | %s | %s | %s – %s |' % (vet(v, R['kod']), f3(R['B']), f3(R['SE']), f3(R['Wald']), fp(R['p']), f2(R['HR']), f2(R['alt']), f2(R['ust'])))
    pm_ = fp(COXR['lr']['p'])
    ALT2 = ['Model: χ²(%d)=%.2f, p%s (olabilirlik oranı); −2LL=%.3f; n=%d (olay %d)'
            % (COXR['lr']['df'], COXR['lr']['ki2'], pm_ if pm_.startswith('<') else '=' + pm_, COXR['-2LL'], COXR['n'], COXR['olay_n']),
            'Cox orantılı hazard regresyonu (ENTER; bağlarda Breslow yaklaşımı). B: regresyon katsayısı; SH: standart hata; HR: hazard oranı (Exp(B)); GA: güven aralığı.',
            'Kategorik değişkenler referans düzeye (ref) göre kukla değişkenlerle kodlanmıştır. Tüm değişkenleri dolu hastalar analize alınmıştır (liste bazlı silme).']
GN = ['Olay tanımı: %s = %s (kod %g; %s); sansür: %s (kod %g).' % (bas(A.olay), vet(A.olay, OK_), OK_, 'araştırmacı belirtti' if OK_BEL else 'varsayılan: büyük kodlu düzey', vet(A.olay, SK_), SK_)]
if GR and len(sonuc['gruplar']) > 2:
    GN.append('Log-rank testi %d grubu birlikte karşılaştırır (genel test); hangi grupların farklı olduğunu göstermez. İkili karşılaştırma eklentide yoktur.' % len(sonuc['gruplar']))
if COXR:
    ph_k = [x for x in COXR['ph'] if x['p'] is not None and x['p'] < 0.05]
    adg = {R['ad']: (bas(R['degisken']) if R['kod'] is None else '%s: %s' % (bas(R['degisken']), vet(R['degisken'], R['kod']))) for R in COXR['katsayilar']}
    if COXR['ph']: GN.append('Orantılı hazard varsayımı her parametre için zamana bağlı x × ln(t) terimiyle sınanmıştır: '
              + '; '.join('%s p=%s' % (adg[x['ad']], fp(x['p'])) for x in COXR['ph']) + '. '
              + (('Varsayımın ihlal edildiğini düşündüren (p<0.05): ' + ', '.join(adg[x['ad']] for x in ph_k)
                  + '. Bu değişkenlerin HR\'si izlem boyunca sabit olmayabilir; tabakalı model ya da zamana bağlı etki eklentide yoktur, bir istatistikçiye danışılmalıdır.') if ph_k
                 else 'Hiçbir parametrede ihlal bulgusu (p<0.05) yoktur.'))
    GN.append('Cox modelinde Holm düzeltmesi uygulanmaz (regresyon ve lojistikle aynı kural).')
if JAMOVI:
    GN.append('Analizler jamovi %s ile yapılmıştır (R %s, survival %s).' % (motor.surum().get('jamovi'), J['motor']['R'], J['motor']['survival']))
    GN.append('Medyan sağkalım R survival paketinin kuralıyla verilmiştir: sağkalım olasılığının 0.5 ya da altına indiği ilk zaman; '
              'olasılık tam 0.5 ise bu zaman ile olasılığın 0.5\'in altına indiği ilk zamanın ortalaması (SPSS bu durumda ilk zamanı verir). '
              '%95 GA güven bantlarından (Brookmeyer-Crowley) hesaplandığı için SPSS\'in medyan ± 1.96 × SH aralığından farklıdır ve simetrik olmayabilir.')
    if ISTENDI: GN.append("Doğrulama: tablodaki tüm istatistikler Python'da ve jamovi'de (R, survival) birbirinden bağımsız hesaplanmış, %d/%d değer uyumlu bulunmuştur." % (len(UYUM) - kotu, len(UYUM)))
    else: GN.append("Kaynak: sayılar jamovi'deki R (survival paketi) çıktısından alınmıştır.")
elif ISTENDI:
    GN.append("Doğrulama: tablodaki tüm istatistikler Python'da ve SPSS'te birbirinden bağımsız hesaplanmış, %d/%d değer uyumlu bulunmuştur." % (len(UYUM) - kotu, len(UYUM)))
else:
    s_ = "Kaynak: sayılar SPSS KM%s çıktısından alınmıştır; belirli zamanlardaki sağkalımın güven aralığı SPSS'in sağkalım ve standart hata değerlerinden hesaplanmıştır." % (' ve COXREG' if COXR else '')
    if YEDEK: s_ += ' SPSS çıktısında bulunamayan %d değer Python ile hesaplanmıştır: %s.' % (len(YEDEK), ', '.join(YEDEK))
    GN.append(s_)
NOTLAR = ['> **Araştırmacıya not** (yalnızca yorum içindir; son tabloya geçerken bu bölümü silin)', '>'] + ['> - ' + x_ for x_ in NOT + GN]
metin = '\n'.join(NOTLAR) + '\n\n' + '\n'.join(L) + '\n\n' + '\n\n'.join(ALT) + '\n'
if L2:
    metin += '\n**Cox regresyonu: %s (olay: %s)**\n\n' % (bas(A.olay), vet(A.olay, OK_)) + '\n'.join(L2) + '\n\n' + '\n\n'.join(ALT2) + '\n'
sonuc['arastirmaci_notu'] = NOT + GN
tf = os.path.join(out, 'tablo.md')
if kotu == 0:
    io.open(tf, 'w', encoding='utf-8').write(metin)
elif os.path.exists(tf):
    os.remove(tf)
sonuc['kip'] = 'jamovi' if JAMOVI else ('dogrula' if DOGRULA else 'spss')
if JAMOVI: sonuc['motor'] = dict(J['motor'], jamovi=motor.surum().get('jamovi'))
sonuc['python_yedek'] = YEDEK
sonuc['dogrulama'] = [{'ne': n_, 'python': p_, ('jamovi' if JAMOVI else 'spss'): s_, 'durum': d_} for n_, p_, s_, d_ in UYUM]
json.dump(sonuc, io.open(os.path.join(out, 'sagkalim.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
if COXR:
    cj = dict(COXR); cj['kip'] = sonuc['kip']; cj['dogrulama'] = [d for d in sonuc['dogrulama'] if not d['ne'].split('.')[0] in [G['etiket'] for G in sonuc['gruplar']]]
    json.dump(cj, io.open(os.path.join(out, 'cox.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
elif os.path.exists(os.path.join(out, 'cox.json')):
    os.remove(os.path.join(out, 'cox.json'))
print(metin)
if ISTENDI:
    for n_, p_, s_, d_ in UYUM:
        if d_ != 'OK': print('%-10s %-34s py=%s ' % (d_, n_, p_) + ('jamovi' if JAMOVI else 'spss') + '=%s' % (s_,))
    print('dogrulama: %d/%d OK' % (len(UYUM) - kotu, len(UYUM)))
else:
    print('dogrulama: kapali (%s degerleri kullanildi; bagimsiz Python kontrolu icin --dogrula)' % ('jamovi' if JAMOVI else 'SPSS'))
    if YEDEK: print('SPSS ciktisinda bulunamayip Python ile doldurulan: ' + ', '.join(YEDEK))
if JAMOVI and any(u[3] == 'JAMOVI_YOK' for u in UYUM):
    print('DURDURULDU: jamovi ciktisinda beklenen deger(ler) yok (dogrulama uyumsuzlugu degil, motor sorunu): '
          + ', '.join(u[0] for u in UYUM if u[3] == 'JAMOVI_YOK')); sys.exit(2)
if kotu: print('DURDURULDU: uyumsuzluk var, tablo.md yazilmadi')
sys.exit(1 if kotu else 0)

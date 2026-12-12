# -*- coding: utf-8 -*-
"""sekil.py - dogrulanmis analiz kayitlarindan (JSON) makale sekli cizer. Hicbir istatistik hesaplamaz.

Alt komutlar:
  roc  <roc klasoru>     roc.json -> ROC egrileri (her belirtec kendi tam verisiyle, tablo 1 ile ayni hastalar),
                         Youden kesim noktasi isaretli, lejantta AUC (%95 GA) tablodaki bicimle
  kutu <kutu klasoru>    kutu.json (kutu.py) -> degisken basina kutu grafigi
  km   <sagkalim klasoru> sagkalim.json -> Kaplan-Meier egrileri, sansur centikleri, risk altindaki hasta tablosu
  orman <klasor>         lojistik.json -> OR, cox.json (sagkalim) -> HR orman grafigi (tablo.md ile satir satir denetlenir)
  cubuk <klasor>         karsilastirma (2 ya da 3+ grup) ya da eslestirilmis tablo.md -> kategorik degisken basina yuzde
                         cubuk grafigi; sayi ve yuzdeler tablodan oldugu gibi alinir (--degiskenler ile secim)
  sacilim <korelasyon klasoru> korelasyon.json (hasta degerleri) -> cift basina sacilim grafigi; r/rho, p ve n tablodan
                         (--ciftler "a-b"); regresyon dogrusu cizilmez (hicbir dogrulanmis tabloda yok)
  profil <eslestirilmis klasoru> sayisal olcum basina zamana gore ortalama ± SS (t/ANOVA) ya da medyan (C1-C3)
                         (Wilcoxon/Friedman), tablo satiri ile denetlenir; --bireysel: hasta cizgileri
Ortak secenekler: --ondalik virgul|nokta (varsayilan virgul), --dil tr|en (eksen ve aciklama dili),
                  --gri (gri tonlu), --no N (Word'deki sekil numarasi, varsayilan 1), --ad <dosya adi>
Cikti: <klasor>/<ad>.svg, .png (600 dpi), .tif (600 dpi, LZW), .docx (baslik + sekil + aciklama), <ad>.md
Lejanttaki her sayi kaynak tablo.md icinde aranir; bulunmazsa sekil yazilmaz (cikis 1).
Cikis: 0 tamam, 1 tablo ile uyumsuzluk, 2 girdi hatasi, 4 PNG cizilemedi (SVG yazildi).
"""
import argparse, io, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cizim import Sekil, Eksen, MM, sayi, eksen_araligi, basamak_sayisi, metin_genisligi, sekil_docx

DIL = {
    'tr': {'duy': 'Duyarlılık', 'ozg': '1 − Özgüllük', 'sekil': 'Şekil', 'ga': '%95 GA',
           'roc_ac': ['Kesikli köşegen çizgi şans düzeyindeki ayırt etmeyi (AUC = 0,5) gösterir. Her eğri ilgili belirtecin tüm verisi olan hastalarla çizilmiştir; dolu nokta Youden indeksine göre belirlenen kesim noktasıdır.',
                      'AUC: ROC eğrisi altında kalan alan; GA: güven aralığı.'],
           'kutu_bas': '%s değerlerinin %s göre dağılımı',
           'kutu_bas_tek': '%s değerlerinin dağılımı',
           'kutu_ac': 'Kutu birinci ve üçüncü çeyrekliği (Ç1–Ç3), kutu içindeki kalın çizgi medyanı gösterir; çeyreklikler tablolarla aynı tanımla (SPSS HAVERAGE) hesaplanmıştır. Bıyıklar Ç1 − 1,5 × ÇAA ile Ç3 + 1,5 × ÇAA aralığındaki en küçük ve en büyük gözlemi, içi boş daireler bu aralığın dışındaki gözlemleri gösterir.',
           'kutu_nokta': ' Gri noktalar tek tek gözlemlerdir (yatay konumları yalnızca görünürlük için kaydırılmıştır).',
           'kutu_kis': 'ÇAA: çeyrekler arası aralık (Ç3 − Ç1).',
           'km_y': 'Sağkalım olasılığı', 'km_risk': 'Risk altındaki hasta sayısı', 'km_bas': '%s için Kaplan-Meier sağkalım eğrileri',
           'km_bas_tek': 'Kaplan-Meier sağkalım eğrisi',
           'km_ac': 'Dikey çentikler sansürlenmiş gözlemleri gösterir. Eğrilerin altında, belirtilen zamanlarda risk altındaki hasta sayısı verilmiştir.',
           'km_lr': 'Log-rank testi: %s.',
           'orman_x_or': 'Olasılık oranı (OR, %95 GA, logaritmik ölçek)', 'orman_x_hr': 'Hazard oranı (HR, %95 GA, logaritmik ölçek)',
           'orman_bas_or': '%s için çok değişkenli lojistik regresyon modelinde olasılık oranları', 'orman_bas_hr': 'Çok değişkenli Cox regresyon modelinde hazard oranları',
           'orman_ac': 'Kareler nokta tahminini, yatay çizgiler %95 güven aralığını gösterir; dikey çizgi etkisizlik değeridir (1). Kategorik değişkenler belirtilen referans düzeye göre verilmiştir.',
           'ref': 'ref'},
    'en': {'duy': 'Sensitivity', 'ozg': '1 − Specificity', 'sekil': 'Figure', 'ga': '95% CI',
           'roc_bas': 'Receiver operating characteristic curve%s for discriminating %s',
           'roc_ac': ['The dashed diagonal line indicates chance-level discrimination (AUC = 0.5). Each curve was drawn using all patients with available data for the respective marker; the filled point marks the cut-off selected by the Youden index.',
                      'AUC, area under the ROC curve; CI, confidence interval.'],
           'kutu_bas': 'Distribution of %s by %s', 'kutu_bas_tek': 'Distribution of %s',
           'kutu_ac': 'Boxes indicate the first and third quartiles (Q1–Q3) and the thick line indicates the median; quartiles were calculated with the same definition as in the tables (SPSS HAVERAGE). Whiskers extend to the most extreme observations within Q1 − 1.5 × IQR and Q3 + 1.5 × IQR; open circles indicate observations beyond this range.',
           'kutu_nokta': ' Grey points are individual observations (horizontally jittered for visibility only).',
           'kutu_kis': 'IQR, interquartile range (Q3 − Q1).',
           'km_y': 'Survival probability', 'km_risk': 'Number at risk', 'km_bas': 'Kaplan-Meier survival curves by %s',
           'km_bas_tek': 'Kaplan-Meier survival curve',
           'km_ac': 'Vertical ticks indicate censored observations. The number of patients at risk at the indicated time points is shown below the curves.',
           'km_lr': 'Log-rank test: %s.',
           'orman_x_or': 'Odds ratio (OR, 95% CI, log scale)', 'orman_x_hr': 'Hazard ratio (HR, 95% CI, log scale)',
           'orman_bas_or': 'Odds ratios from the multivariable logistic regression model for %s', 'orman_bas_hr': 'Hazard ratios from the multivariable Cox regression model',
           'orman_ac': 'Squares indicate point estimates and horizontal lines indicate 95% confidence intervals; the vertical line indicates no effect (1). Categorical variables are shown relative to the stated reference level.',
           'ref': 'ref'},
}


def ceyrek_tanim(metin, kayit):
    # jamovi kaydinda ceyreklikler R type 7 ile (tablolarla ayni); aciklama metni buna gore
    if (kayit or {}).get('kip') == 'jamovi':
        return metin.replace('(SPSS HAVERAGE)', '(jamovi, R type 7)')
    return metin


def hata(m, kod=2):
    print('HATA: ' + m)
    sys.exit(kod)


def f3(x):
    s = '%.3f' % x
    return '0.000' if s == '-0.000' else s


def tablo_denetle(tablo_md, parcalar):
    """Lejanta giren her sayi parcasi (nokta ondalikli) kaynak tabloda gecmeli."""
    if not os.path.isfile(tablo_md):
        hata('kaynak tablo yok: %s (analiz basarisiz ya da calistirilmadi)' % tablo_md)
    t = io.open(tablo_md, encoding='utf-8').read()
    eksik = [p for p in parcalar if p not in t]
    if eksik:
        print('UYUMSUZ: sekildeki su degerler tablo.md icinde bulunamadi: ' + '; '.join(eksik))
        print('DURDURULDU: sekil yazilmadi (tablo ile kayit farkli; analiz yeniden calistirilmali)')
        sys.exit(1)


def bitir(sek, klasor, ad, etiket, baslik, aciklama, genislik_mm, A):
    yol = sek.yaz(klasor, ad, tif=True)
    print('SVG: ' + yol['svg'])
    md = io.open(os.path.join(klasor, ad + '.md'), 'w', encoding='utf-8')
    md.write('**%s** %s\n\n' % (etiket, baslik) + '\n\n'.join(aciklama) + '\n')
    md.close()
    if 'hata' in yol:
        print('UYARI: ' + yol['hata'])
        print('PNG/TIFF ve Word yazilamadi; SVG dosyasi Word 2016 ve sonrasina dogrudan eklenebilir.')
        sys.exit(4)
    print('PNG: ' + yol['png'])
    if 'tif' in yol:
        print('TIFF: ' + yol['tif'])
    try:
        d = sekil_docx(os.path.join(klasor, ad + '.docx'), yol['png'], etiket, baslik, aciklama, genislik_mm)
        print('DOCX: ' + d)
    except (ValueError, OSError) as e:
        print('UYARI: Word yazilamadi: %s' % e)
        sys.exit(4)


def ac_bicim(s, A):
    """aciklama metninde ondalik ayraci"""
    return s if A.ondalik == 'virgul' or A.dil == 'en' else s.replace('0,5', '0.5').replace('1,5', '1.5')


# ---------------------------------------------------------------- ROC
def roc_sekli(A):
    kl = os.path.abspath(A.klasor)
    jf = os.path.join(kl, 'roc.json')
    if not os.path.isfile(jf):
        hata('roc.json yok: ' + jf)
    R = json.load(io.open(jf, encoding='utf-8'))
    BL = [b for b in R.get('belirtecler', []) if b.get('egri')]
    if not BL:
        hata('roc.json icinde egri koordinati yok; roc.py bu surumle yeniden calistirilmali')
    if R.get('kip') == 'dogrula':
        bozuk = [d for d in R.get('dogrulama', []) if d.get('durum') != 'OK']
        if bozuk:
            hata('roc.json dogrulamasi basarisiz kayit iceriyor; sekil cizilmez')
    D = DIL[A.dil]
    od = A.ondalik if A.dil == 'tr' else 'nokta'
    # lejant metinleri (tablo ile ayni bicim, sonra ondalik)
    parca, lej = [], []
    for b in BL:
        if b['se'] == 0:
            s_tab = '%s (–)' % f3(b['auc'])
            ga = '–'
        else:
            a_, u_ = max(0.0, b['ga_alt']), min(1.0, b['ga_ust'])
            s_tab = '%s (%s–%s)' % (f3(b['auc']), f3(a_), f3(u_))
            ga = '%s–%s' % (f3(a_), f3(u_))
        parca.append(s_tab)
        tx = '%s: AUC %s (%s %s)' % (b['baslik'], f3(b['auc']), D['ga'], ga)
        lej.append(tx.replace('.', ',') if od == 'virgul' else tx)
    tablo_denetle(os.path.join(kl, 'tablo.md'), parca)

    G = 90.0
    sek = Sekil(G, G, gri=A.gri)
    x0, y0 = 15 * MM, 4 * MM
    gen = (G - 15 - 4) * MM
    yuk = (G - 4 - 14) * MM
    ek = Eksen(sek, x0, y0, gen, yuk, 0, 1, 0, 1)
    isa = [0, 0.2, 0.4, 0.6, 0.8, 1.0]
    et = [sayi(v, od, 1) for v in isa]
    ek.cerceve(tam=True)
    ek.x_isaret(isa, et)
    ek.y_isaret(isa, et)
    ek.x_baslik(D['ozg'])
    ek.y_baslik(D['duy'], bosluk=30)
    sek.cizgi([(ek.X(0), ek.Y(0)), (ek.X(1), ek.Y(1))], 0.6, '#999999', [3, 2])
    for i, b in enumerate(BL):
        pts = sorted((1 - sp, se) for _, se, sp in b['egri'])
        sek.cizgi([(ek.X(x), ek.Y(y)) for x, y in pts], 1.1, sek.renk(i), sek.desen(i))
    for i, b in enumerate(BL):
        sek.daire(ek.X(1 - b['ozgulluk']), ek.Y(b['duyarlilik']), 1.9, '#FFFFFF', sek.renk(i), 0.5)
    # lejant: sag alt, beyaz zemin
    boy = 6.5
    sat = boy * 1.55
    lg = max(metin_genisligi(t, boy) for t in lej) + 16
    lh = sat * len(lej) + 4
    lx = ek.X(1) - lg - 3
    ly = ek.Y(0) - lh - 3
    sek.dikdortgen(lx, ly, lg, lh, None, '#FFFFFF')
    for i, t in enumerate(lej):
        yy = ly + 2 + sat * (i + 0.5)
        sek.cizgi([(lx + 2, yy), (lx + 12, yy)], 1.1, sek.renk(i), sek.desen(i))
        sek.metin(lx + 14, yy, t, boy, 's', 'm')
    durum = R.get('durum_baslik') or R['durum']
    if A.dil == 'tr':
        if len(BL) > 1:
            baslik = '%s durumunu ayırt etmede belirteçlerin ROC eğrileri' % durum
        else:
            baslik = '%s durumunu ayırt etmede %s için ROC eğrisi' % (durum, BL[0]['baslik'])
    else:
        baslik = D['roc_bas'] % ('s' if len(BL) > 1 else '', durum)
    poz = R['pozitif']['etiket']
    ac = list(D['roc_ac'])
    ac[0] = ('Pozitif durum: %s = %s. ' % (durum, poz) if A.dil == 'tr' else 'Positive state: %s = %s. ' % (durum, poz)) + ac[0]
    ac = [ac_bicim(x, A) for x in ac]
    bitir(sek, kl, A.ad or 'sekil_roc', '%s %d.' % (D['sekil'], A.no), baslik + '.', ac, G, A)


# ---------------------------------------------------------------- kutu
def kutu_sekli(A):
    kl = os.path.abspath(A.klasor)
    jf = os.path.join(kl, 'kutu.json')
    if not os.path.isfile(jf):
        hata('kutu.json yok: ' + jf)
    K = json.load(io.open(jf, encoding='utf-8'))
    if K.get('kip') == 'dogrula' and any(d.get('durum') != 'OK' for d in K.get('dogrulama', [])):
        hata('kutu.json dogrulamasi basarisiz kayit iceriyor; sekil cizilmez')
    D = DIL[A.dil]
    od = A.ondalik if A.dil == 'tr' else 'nokta'
    gb = K.get('grup_baslik')
    for vi, V in enumerate(K['degiskenler']):
        gruplar = [g for g in V['gruplar'] if g.get('q1') is not None]
        if not gruplar:
            print('UYARI: %s: çeyreklikler hesaplanamadı (n çok küçük); şekil çizilmedi' % V['baslik'])
            continue
        k = len(gruplar)
        G = max(60.0, min(170.0, 24 + 18 * k))
        Hh = 70.0
        sek = Sekil(G, Hh, gri=A.gri)
        x0, y0 = 16 * MM, 4 * MM
        gen = (G - 16 - 3) * MM
        yuk = (Hh - 4 - 12) * MM
        tum = [x for g in gruplar for x in ([g['alt_biyik'], g['ust_biyik']] + g['uc'] + (g.get('degerler') or []) if A.noktalar else [g['alt_biyik'], g['ust_biyik']] + g['uc'])]
        b_, e_, adim, isa = eksen_araligi(min(tum), max(tum))
        ek = Eksen(sek, x0, y0, gen, yuk, 0, k, b_, e_)
        ek.cerceve()
        bs = basamak_sayisi(adim)
        ek.y_isaret(isa, [sayi(v, od, bs) for v in isa])
        ek.y_baslik(V['baslik'], bosluk=32)
        kg = min(0.5, 0.6 if k <= 2 else 0.55) * gen / k
        for i, g in enumerate(gruplar):
            cx = ek.X(i + 0.5)
            renk = '#000000'
            if A.noktalar and g.get('degerler'):
                n_ = len(g['degerler'])
                for j, v in enumerate(g['degerler']):
                    # deterministik kaydirma (altin oran dizisi), kutunun %70'i icinde
                    off = ((j * 0.6180339887) % 1.0 - 0.5) * kg * 0.7
                    sek.daire(cx + off, ek.Y(v), 0.9, None, '#9A9A9A')
            q1, q3, md = ek.Y(g['q1']), ek.Y(g['q3']), ek.Y(g['med'])
            sek.cizgi([(cx, ek.Y(g['ust_biyik'])), (cx, q3)], 0.75)
            sek.cizgi([(cx, q1), (cx, ek.Y(g['alt_biyik']))], 0.75)
            for yv in (g['ust_biyik'], g['alt_biyik']):
                sek.cizgi([(cx - kg * 0.25, ek.Y(yv)), (cx + kg * 0.25, ek.Y(yv))], 0.75)
            sek.dikdortgen(cx - kg / 2, q3, kg, q1 - q3, renk, '#E8E8E8' if not A.noktalar else None, 0.75)
            sek.cizgi([(cx - kg / 2, md), (cx + kg / 2, md)], 1.8)
            for v in g['uc']:
                sek.daire(cx, ek.Y(v), 1.5, '#000000', '#FFFFFF', 0.6)
            sek.metin(cx, y0 + yuk + 3, g['etiket'], 8, 'm', 't')
            sek.metin(cx, y0 + yuk + 13, '(n = %d)' % g['n'], 7, 'm', 't')
        if gb:
            baslik = D['kutu_bas'] % (V['baslik'], (gb + ' grubuna') if A.dil == 'tr' else gb)
        else:
            baslik = D['kutu_bas_tek'] % V['baslik']
        ac = [ceyrek_tanim(D['kutu_ac'], K) + (D['kutu_nokta'] if A.noktalar else ''), D['kutu_kis']]
        ac = [ac_bicim(x, A) for x in ac]
        if A.ondalik == 'nokta' and A.dil == 'tr':
            ac = [x.replace('1,5', '1.5') for x in ac]
        bitir_cok(sek, kl, (A.ad or 'sekil_kutu') + '_' + V['ad'], '%s %d.' % (D['sekil'], A.no + vi), baslik + '.', ac, G, A)
# ---------------------------------------------------------------- Kaplan-Meier
def km_sekli(A):
    kl = os.path.abspath(A.klasor)
    jf = os.path.join(kl, 'sagkalim.json')
    if not os.path.isfile(jf):
        hata('sagkalim.json yok: ' + jf)
    J = json.load(io.open(jf, encoding='utf-8'))
    if any(d.get('durum') != 'OK' for d in J.get('dogrulama', [])):
        hata('sagkalim.json dogrulamasi basarisiz kayit iceriyor; sekil cizilmez')
    GG = [g for g in J['gruplar'] if g.get('veri')]
    if not GG:
        hata('sagkalim.json icinde egri yok; sagkalim.py bu surumle yeniden calistirilmali')
    D = DIL[A.dil]
    od = A.ondalik if A.dil == 'tr' else 'nokta'
    LR = J.get('logrank')
    parca = []
    if LR:
        pm = '<0.001' if LR['p'] < 0.001 else '%.3f' % LR['p']
        parca.append(pm + 'ᵃ')
    tablo_denetle(os.path.join(kl, 'tablo.md'), parca + ['| %s | %d |' % (g['etiket'], g['n']) for g in GG])
    tmax = max(x for g in GG for x, _ in g['veri'])
    if A.zamanlar:
        try:
            isa = [float(x) for x in A.zamanlar.split(',') if x.strip()]
        except ValueError:
            hata('--zamanlar sayi listesi olmali')
        isa = sorted(set([0.0] + isa))
        b_, e_ = 0.0, max(isa)
    else:
        b_, e_, adim, isa = eksen_araligi(0, tmax, 6, sifirdan=True)
    k = len(GG)
    boy = 7.5
    G = 120.0
    satir = 4.6 * MM
    yuk_plot = 62 * MM
    ust = 4 * MM
    risk_ust = ust + yuk_plot + 17 * MM
    Hh = (risk_ust + satir * (k + 1) + 3 * MM) / MM
    sek = Sekil(G, Hh, gri=A.gri)
    etiketler = [g['etiket'] for g in GG]
    sol = max([metin_genisligi(e, boy) for e in etiketler] + [40]) + 8
    x0 = max(18 * MM, sol)
    gen = G * MM - x0 - 6 * MM
    ek = Eksen(sek, x0, ust, gen, yuk_plot, b_, e_, 0, 1.0)
    ek.cerceve()
    ya = [0, 0.2, 0.4, 0.6, 0.8, 1.0]
    ek.y_isaret(ya, [sayi(v, od, 1) for v in ya])
    bs = max(basamak_sayisi(v) for v in isa) if isa else 0
    ek.x_isaret(isa, [sayi(v, od, bs) for v in isa])
    ek.y_baslik(D['km_y'], bosluk=28)
    ek.x_baslik(J.get('sure_baslik') or J['sure'], bosluk=16)
    for i, g in enumerate(GG):
        renk, desen = sek.renk(i), sek.desen(i)
        son = max(x for x, _ in g['veri'])
        pts = [(0.0, 1.0)]
        S = 1.0
        for t_, s_, _ in g['egri']:
            if t_ > e_:
                break
            pts.append((t_, S)); pts.append((t_, s_)); S = s_
        pts.append((min(son, e_), S))
        sek.cizgi([(ek.X(x), ek.Y(y)) for x, y in pts], 1.1, renk, desen)
        for c in g.get('sansur', []):
            if c > e_:
                continue
            Sc = 1.0
            for t_, s_, _ in g['egri']:
                if t_ <= c: Sc = s_
            xx, yy = ek.X(c), ek.Y(Sc)
            sek.cizgi([(xx, yy - 2.2), (xx, yy + 2.2)], 0.75, renk)
    if k > 1:
        lw = max(metin_genisligi(e + ' (n = %d)' % g['n'], boy) for e, g in zip(etiketler, GG)) + 16
        lx, ly = ek.X(e_) - lw - 2, ust + 2
        for i, (e, g) in enumerate(zip(etiketler, GG)):
            yy = ly + boy * 1.6 * (i + 0.5)
            sek.cizgi([(lx, yy), (lx + 11, yy)], 1.1, sek.renk(i), sek.desen(i))
            sek.metin(lx + 13, yy, '%s (n = %d)' % (e, g['n']), boy, 's', 'm')
    if LR:
        pm = '<0.001' if LR['p'] < 0.001 else '= %.3f' % LR['p']
        if pm.startswith('<'): pm = '< 0.001'
        tx = 'Log-rank p %s' % pm
        sek.metin(ek.X(b_) + 4, ek.Y(0) - 6, tx.replace('.', ',') if od == 'virgul' else tx, boy, 's', 'b')
    # risk altindaki hasta tablosu
    sek.metin(2, risk_ust, D['km_risk'], boy, 's', 'm', kalin=True)
    for i, g in enumerate(GG):
        yy = risk_ust + satir * (i + 1)
        sek.metin(2, yy, g['etiket'], boy, 's', 'm', renk=sek.renk(i) if not A.gri else '#000000')
        for v in isa:
            n_ = sum(1 for x, _ in g['veri'] if x >= v)
            sek.metin(ek.X(v), yy, '%d' % n_, boy, 'm', 'm')
    if J.get('grup'):
        baslik = D['km_bas'] % (J.get('grup_baslik') or J['grup'])
        if A.dil == 'tr':
            baslik = '%s gruplarına göre Kaplan-Meier sağkalım eğrileri' % (J.get('grup_baslik') or J['grup'])
    else:
        baslik = D['km_bas_tek']
    olay = '%s = %s' % (J.get('olay_baslik') or J['olay'], J['olay_kod']['etiket'])
    ac = [('Olay: %s. ' % olay if A.dil == 'tr' else 'Event: %s. ' % olay) + D['km_ac']]
    if LR:
        pm = '<0.001' if LR['p'] < 0.001 else '%.3f' % LR['p']
        s_ = 'χ²(%d) = %.2f, p %s' % (LR['df'], LR['ki2'], pm if pm.startswith('<') else '= ' + pm)
        ac.append(D['km_lr'] % (s_.replace('.', ',') if od == 'virgul' else s_))
    bitir(sek, kl, A.ad or 'sekil_km', '%s %d.' % (D['sekil'], A.no), baslik + '.', ac, G, A)


# ---------------------------------------------------------------- orman (OR / HR)
def md_tablo(yol, gerekli=None):
    """tablo.md icindeki (gerekli sutunu iceren) ilk markdown tablo: (baslik, satirlar[[hucre]]); &nbsp; girintisi korunur."""
    L = io.open(yol, encoding='utf-8').read().splitlines()
    hc0 = lambda l: [c.strip() for c in l.strip().strip('|').split('|')]
    i = next((k for k, l in enumerate(L) if l.startswith('| ') and (gerekli is None or gerekli in hc0(l))), None)
    if i is None:
        hata('tablo bulunamadi: ' + yol)
    hc = lambda l: [c.strip() for c in l.strip().strip('|').split('|')]
    bas = hc(L[i])
    sat = []
    for l in L[i + 2:]:
        if not l.startswith('|'):
            break
        sat.append(hc(l))
    return bas, sat


def orman_sekli(A):
    kl = os.path.abspath(A.klasor)
    jf = next((os.path.join(kl, f) for f in ('lojistik.json', 'cox.json') if os.path.isfile(os.path.join(kl, f))), None)
    if not jf:
        hata('lojistik.json ya da cox.json yok: ' + kl)
    J = json.load(io.open(jf, encoding='utf-8'))
    if any(d.get('durum') not in (None, 'OK') for d in (J.get('uyum') or J.get('dogrulama') or [])):
        hata('kayit dogrulamasi basarisiz kayit iceriyor; sekil cizilmez')
    tur = 'hr' if jf.endswith('cox.json') else 'or'
    ET_ = 'HR' if tur == 'hr' else 'OR'
    bas, sat = md_tablo(os.path.join(kl, 'tablo.md'), ET_)
    try:
        io_, ig, ip = bas.index(ET_), next(k for k, b in enumerate(bas) if b.startswith('%95 GA')), bas.index('p')
    except (ValueError, StopIteration):
        hata('tablo.md beklenen sutunlari (%s, %%95 GA, p) icermiyor' % ET_)
    D = DIL[A.dil]
    od = A.ondalik if A.dil == 'tr' else 'nokta'
    K = [k for k in J['katsayilar']]
    satirlar = []  # (etiket, girinti, katsayi|None, or_metin, p_metin)
    ki = 0
    for r in sat:
        if r[0] == 'Sabit':
            continue
        gir = r[0].startswith('&nbsp;')
        et = r[0].replace('&nbsp;', '').strip()
        if r[io_] == '':
            satirlar.append((et, False, None, '', ''))
            continue
        if ki >= len(K):
            print('UYUMSUZ: tabloda kayittan fazla satir var'); sys.exit(1)
        k = K[ki]; ki += 1
        ga = r[ig].replace(' ', '')
        bek_or, bek_ga = '%.2f' % k[ET_], '%.2f–%.2f' % (k['alt'], k['ust'])
        if r[io_] != bek_or or ga != bek_ga:
            print('UYUMSUZ: %s satirinda tablo (%s, %s) kayitla (%s, %s) uyusmuyor' % (et, r[io_], ga, bek_or, bek_ga))
            print('DURDURULDU: sekil yazilmadi'); sys.exit(1)
        satirlar.append((et, gir, k, '%s (%s–%s)' % (bek_or, '%.2f' % k['alt'], '%.2f' % k['ust']), r[ip]))
    if ki != len(K):
        print('UYUMSUZ: kayitta tabloda olmayan katsayi var'); sys.exit(1)
    tum = [x for s in satirlar if s[2] for x in (s[2]['alt'], s[2]['ust'])]
    lo, hi = max(min(tum + [1.0]), 0.01), min(max(tum + [1.0]), 100.0)
    adaylar = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100]
    alt_ = max([a for a in adaylar if a <= lo] or [0.01]); ust_ = min([a for a in adaylar if a >= hi] or [100])
    isa = [a for a in adaylar if alt_ <= a <= ust_]
    if len(isa) > 7:
        isa = [a for a in isa if a in (0.01, 0.1, 1, 10, 100) or a == alt_ or a == ust_]
    boy = 7.5
    sat_y = 5.2 * MM
    sol = max(metin_genisligi(s[0], boy) + (8 if s[1] else 0) for s in satirlar) + 6
    sag_or = max(metin_genisligi(s[3], boy) for s in satirlar) + 8
    sag_p = 16 * MM
    G = 170.0
    panel = G * MM - sol - sag_or - sag_p - 8
    if panel < 45 * MM:
        G = (sol + sag_or + sag_p + 8 + 45 * MM) / MM
        panel = 45 * MM
    ust_bas = 7 * MM
    Hh = (ust_bas + sat_y * len(satirlar) + 13 * MM) / MM
    sek = Sekil(G, Hh, gri=A.gri)
    x0 = sol
    lg = lambda v: math.log10(v)
    ek = Eksen(sek, x0, ust_bas, panel, sat_y * len(satirlar), lg(alt_), lg(ust_), 0, len(satirlar))
    xo, xp = x0 + panel + 6, x0 + panel + 6 + sag_or
    sek.metin(xo, ust_bas - 3, '%s (%s)' % (ET_, D['ga']), boy, 's', 'b', kalin=True)
    sek.metin(xp, ust_bas - 3, 'p', boy, 's', 'b', kalin=True)
    sek.cizgi([(ek.X(0), ust_bas), (ek.X(0), ust_bas + sat_y * len(satirlar))], 0.6, '#777777', [2, 1.5])
    for i, (et, gir, k, ort, pm) in enumerate(satirlar):
        y = ust_bas + sat_y * (i + 0.5)
        sek.metin(2 + (8 if gir else 0), y, et, boy, 's', 'm', kalin=(k is None))
        if k is None:
            continue
        a, u = max(k['alt'], alt_), min(k['ust'], ust_)
        sek.cizgi([(ek.X(lg(a)), y), (ek.X(lg(u)), y)], 0.9)
        for v, kes in ((k['alt'], k['alt'] < alt_), (k['ust'], k['ust'] > ust_)):
            if kes:  # eksen disina tasan GA ucu: ok
                xx = ek.X(lg(alt_ if v < alt_ else ust_)); d_ = -1 if v < alt_ else 1
                sek.cizgi([(xx - d_ * 3, y - 2), (xx, y), (xx - d_ * 3, y + 2)], 0.9)
        m = ek.X(lg(min(max(k[ET_], alt_), ust_)))
        sek.dikdortgen(m - 2.2, y - 2.2, 4.4, 4.4, None, '#000000')
        tx = ort.replace('.', ',') if od == 'virgul' else ort
        sek.metin(xo, y, tx, boy, 's', 'm')
        sek.metin(xp, y, pm.replace('.', ',') if od == 'virgul' else pm, boy, 's', 'm')
    yb = ust_bas + sat_y * len(satirlar)
    sek.cizgi([(x0, yb), (x0 + panel, yb)], 0.75)
    for v in isa:
        xx = ek.X(lg(v))
        sek.cizgi([(xx, yb), (xx, yb + 3)], 0.75)
        sek.metin(xx, yb + 4.5, sayi(v, od), boy, 'm', 't')
    sek.metin(x0 + panel / 2, yb + 15, D['orman_x_' + tur], boy, 'm', 't')
    if tur == 'or':
        m_ = re.search(r'\*\*Bağımlı değişken: (.+?)\*\*', io.open(os.path.join(kl, 'tablo.md'), encoding='utf-8').read())
        ol = m_.group(1) if m_ else J.get('bagimli')
        baslik = D['orman_bas_or'] % ol
        if len(K) == 1:
            baslik = baslik.replace('çok değişkenli ', '').replace('multivariable ', '')
    else:
        baslik = D['orman_bas_hr']
    ac = [D['orman_ac'], ('OR: olasılık oranı; GA: güven aralığı.' if tur == 'or' else 'HR: hazard oranı; GA: güven aralığı.') if A.dil == 'tr'
          else ('OR, odds ratio; CI, confidence interval.' if tur == 'or' else 'HR, hazard ratio; CI, confidence interval.')]
    bitir(sek, kl, A.ad or 'sekil_orman', '%s %d.' % (D['sekil'], A.no), baslik + '.', ac, G, A)


# ---------------------------------------------------------------- ortak yardimcilar (cubuk, sacilim, profil)
_TRK = str.maketrans('çğıöşüÇĞİÖŞÜ', 'cgiosuCGIOSU')


def dosya_adi(s):
    s = re.sub(r'[^A-Za-z0-9]+', '_', str(s).translate(_TRK)).strip('_').lower()
    return s or 'degisken'


def kayit_oku(kl, ad):
    jf = os.path.join(kl, ad)
    if not os.path.isfile(jf):
        hata('%s yok: %s' % (ad, jf))
    J = json.load(io.open(jf, encoding='utf-8'))
    if any(d.get('durum') != 'OK' for d in J.get('dogrulama', [])):
        hata('%s dogrulamasi basarisiz kayit iceriyor; sekil cizilmez' % ad)
    return J


def secim(A_liste):
    return [x.strip() for x in A_liste.split(',') if x.strip()] if A_liste else None


def p_metin(p, od):
    """sekil uzerindeki p: '< 0,001' ya da '= 0,147' (tablo ile ayni yuvarlama)"""
    s = '< 0.001' if p < 0.001 else '= %.3f' % p
    return s.replace('.', ',') if od == 'virgul' else s


def iki_satir(s, gen, boy):
    """kategori etiketi genislige sigmazsa bosluktan ikiye bol"""
    if metin_genisligi(s, boy) <= gen or ' ' not in s:
        return [s]
    orta = len(s) / 2.0
    i = min((k for k, c in enumerate(s) if c == ' '), key=lambda k: abs(k - orta))
    return [s[:i], s[i + 1:]]


# ---------------------------------------------------------------- yuzde cubuk grafigi (kategorik degiskenler)
CUBUK_RENK = ['#0072B2', '#E69F00', '#009E73', '#D55E00', '#CC79A7', '#56B4E9', '#F0E442', '#000000']
CUBUK_GRI = ['#3A3A3A', '#9A9A9A', '#DADADA', '#6A6A6A', '#C0C0C0', '#1A1A1A', '#F2F2F2', '#808080']
NP_HUCRE = re.compile(r'^(\d+) \((\d+(?:\.\d+)?)%\)$')


def kategorik_bloklar(tablo_md):
    """tablo.md icinde alt satirlari 'n (%)' olan degisken bloklari: [(ad, [(duzey, [(n, yuzde_metni)...])], gruplar)]"""
    bas, sat = md_tablo(tablo_md, 'Değişken')
    B, i = [], 0
    while i < len(sat):
        r = sat[i]
        if r[0].startswith('&nbsp;') or i + 1 >= len(sat) or not sat[i + 1][0].startswith('&nbsp;'):
            i += 1
            continue
        alt, j = [], i + 1
        while j < len(sat) and sat[j][0].startswith('&nbsp;'):
            alt.append(sat[j]); j += 1
        i = j
        kol = [c for c in range(1, len(bas)) if all(c < len(a) and NP_HUCRE.match(a[c]) for a in alt)]
        if len(kol) < 2:
            continue
        gruplar = [re.sub(r'\s*\(n=\d+\)$', '', bas[c]).strip() for c in kol]
        duz = [(a[0].replace('&nbsp;', '').strip(), [NP_HUCRE.match(a[c]).groups() for c in kol]) for a in alt]
        B.append((r[0].replace('&nbsp;', '').strip(), duz, gruplar))
    return B


def cubuk_sekli(A):
    kl = os.path.abspath(A.klasor)
    if os.path.isfile(os.path.join(kl, 'eslestirilmis.json')):
        kayit, zaman = 'eslestirilmis.json', True
    else:
        kayit = next((f for f in ('karsilastirma.json', 'sonuc.json') if os.path.isfile(os.path.join(kl, f))), None)
        zaman = False
        if not kayit:
            hata('karsilastirma.json, sonuc.json ya da eslestirilmis.json yok: ' + kl)
    J = kayit_oku(kl, kayit)
    if kayit == 'sonuc.json' and any('ok' in k and k.get('ok') != k.get('toplam') for k in J.get('sayisal', []) + J.get('kategorik', [])):
        hata('sonuc.json dogrulamasi basarisiz kayit iceriyor; sekil cizilmez')
    tf = os.path.join(kl, 'tablo.md')
    if not os.path.isfile(tf):
        hata('kaynak tablo yok: %s (analiz basarisiz ya da calistirilmadi)' % tf)
    B = kategorik_bloklar(tf)
    if not B:
        hata('tablo.md icinde n (%) satirlari olan kategorik degisken yok')
    sec = secim(A.degiskenler)
    if sec:
        ad_ = {b[0].casefold(): b for b in B}
        yok = [s for s in sec if s.casefold() not in ad_]
        if yok:
            hata('tabloda yok: %s (tablodaki kategorik degiskenler: %s)' % (', '.join(yok), ', '.join(b[0] for b in B)))
        B = [ad_[s.casefold()] for s in sec]
    od = A.ondalik if A.dil == 'tr' else 'nokta'
    tr = A.dil == 'tr'
    for bi, (ad, duz, gruplar) in enumerate(B):
        m, k = len(gruplar), len(duz)
        payda = [sum(int(d[1][g][0]) for d in duz) for g in range(m)]
        for d in duz:  # tablo okumasinin denetimi: her yuzde kendi sutununun toplamiyla tutarli olmali
            for g in range(m):
                n_, y_ = int(d[1][g][0]), float(d[1][g][1])
                if payda[g] and abs(100.0 * n_ / payda[g] - y_) > 0.051:
                    print('UYUMSUZ: %s / %s / %s: %d (%s%%) sutun toplami %d ile tutarsiz' % (ad, d[0], gruplar[g], n_, d[1][g][1], payda[g]))
                    print('DURDURULDU: sekil yazilmadi'); sys.exit(1)
        boy = 7.0
        bw = (6.0 if m <= 3 else 4.5) * MM
        bosluk = 5.0 * MM
        kume = m * bw + bosluk
        x0 = 17 * MM
        G = (x0 + k * kume) / MM + 4
        if G > 170:
            bw = max(2.0 * MM, (170 * MM - x0 - 4 * MM - k * bosluk) / (k * m))
            kume = m * bw + bosluk
            G = 170.0
        G = max(G, 70.0)
        gen = G * MM - x0 - 4 * MM
        kume = gen / k
        # lejant (ust bant), gerekirse birden cok satir
        lej = ['%s (n = %d)' % (gruplar[g], payda[g]) for g in range(m)]
        ogeler, satirlar, x_ = [], [[]], 0.0
        for g, t in enumerate(lej):
            w_ = 3.5 * MM + 1.5 * MM + metin_genisligi(t, boy) + 4 * MM
            if satirlar[-1] and x_ + w_ > gen:
                satirlar.append([]); x_ = 0.0
            satirlar[-1].append((g, t, x_)); x_ += w_
        ust = 3 * MM + len(satirlar) * 4.5 * MM + 4 * MM
        yuk = 55 * MM
        etk = [iki_satir(d[0], kume - 2, boy) for d in duz]
        alt_bant = (6 + 3.2 * max(len(e) for e in etk)) * MM + 2 * MM
        Hh = (ust + yuk + alt_bant) / MM
        sek = Sekil(G, Hh, gri=A.gri)
        dolgu = CUBUK_GRI if A.gri else CUBUK_RENK
        for si, sat_ in enumerate(satirlar):
            yy = 3 * MM + 4.5 * MM * (si + 0.5)
            for g, t, xx in sat_:
                sek.dikdortgen(x0 + xx, yy - 1.75 * MM, 3.5 * MM, 3.5 * MM, '#000000', dolgu[g % len(dolgu)], 0.4)
                sek.metin(x0 + xx + 5 * MM, yy, t, boy, 's', 'm')
        ymax = max(float(d[1][g][1]) for d in duz for g in range(m))
        if ymax > 80:
            ust_s, isa = 100.0, [0, 20, 40, 60, 80, 100]
        else:
            _, ust_s, _, isa = eksen_araligi(0, ymax * 1.12 + 1e-9, 5, sifirdan=True)
        ek = Eksen(sek, x0, ust, gen, yuk, 0, k, 0, ust_s)
        ek.cerceve()
        ek.y_isaret(isa, [sayi(v, od) for v in isa])
        ek.y_baslik('Hastaların yüzdesi (%)' if tr else 'Patients (%)', bosluk=30)
        etiketle = m * k <= 16
        for di, d in enumerate(duz):
            sol = ek.X(di) + (kume - m * bw) / 2.0
            for g in range(m):
                y_ = float(d[1][g][1])
                xx = sol + g * bw
                if y_ > 0:
                    sek.dikdortgen(xx, ek.Y(y_), bw, ek.Y(0) - ek.Y(y_), '#000000', dolgu[g % len(dolgu)], 0.4)
                if etiketle:
                    t = d[1][g][1]
                    sek.metin(xx + bw / 2, ek.Y(y_) - 1.2, t.replace('.', ',') if od == 'virgul' else t, 5.5, 'm', 'b')
            for li, parca in enumerate(etk[di]):
                sek.metin(ek.X(di + 0.5), ust + yuk + 3 + li * 3.2 * MM, parca, boy, 'm', 't')
        if tr:
            baslik = ('Zamana göre %s dağılımı' if zaman else 'Gruplara göre %s dağılımı') % ad
            ac = ['Çubuklar %s hastaların yüzdesini gösterir; değerler tablodaki n (%%) değerleridir. %s' % (
                'her zamandaki' if zaman else 'her gruptaki',
                'Yüzdeler tüm zamanlarda verisi tam olan hastalar üzerinden hesaplanmıştır.' if zaman else
                'Her grubun paydası, o grupta bu değişkenin verisi olan hasta sayısıdır (lejanttaki n).')]
        else:
            baslik = ('Distribution of %s by time point' if zaman else 'Distribution of %s by group') % ad
            ac = ['Bars show the percentage of patients %s; values are the n (%%) values in the table. %s' % (
                'at each time point' if zaman else 'in each group',
                'Percentages are based on patients with complete data at all time points.' if zaman else
                'The denominator of each group is the number of patients with data for this variable (n in the legend).')]
        bitir_cok(sek, kl, (A.ad or 'sekil_cubuk') + '_' + dosya_adi(ad), '%s %d.' % (DIL[A.dil]['sekil'], A.no + bi), baslik + '.', ac, G, A)


# ---------------------------------------------------------------- sacilim grafigi (korelasyon)
def sacilim_sekli(A):
    kl = os.path.abspath(A.klasor)
    J = kayit_oku(kl, 'korelasyon.json')
    if not J.get('veri_surum') or 'veri' not in J:
        hata('korelasyon.json bu surumle uretilmemis (hasta degerleri yok); /biyoistatistik:korelasyon yeniden calistirilmali')
    C = [c for c in J['ciftler'] if c.get('test') and c.get('r') is not None]
    if not C:
        hata('korelasyon.json icinde hesaplanmis cift yok')
    sec = secim(A.ciftler)
    if sec:
        S = []
        for s in sec:
            p_ = [x.strip() for x in re.split(r'[-~:]', s) if x.strip()]
            c = next((c for c in C if len(p_) == 2 and {c['a'], c['b']} == set(p_)), None)
            if not c:
                hata('cift bulunamadi: %s (gecerli ciftler: %s)' % (s, ', '.join('%s-%s' % (c['a'], c['b']) for c in C)))
            # arastirmacinin yazdigi sira eksenleri belirler: ilk degisken x, ikincisi y
            S.append(dict(c, a=p_[0], b=p_[1]) if (p_[0], p_[1]) == (c['b'], c['a']) else c)
        C = S
    elif len(C) > 6:
        hata('%d cift var; cizilecek ciftleri --ciftler "a-b,c-d" ile secin' % len(C))
    tf = os.path.join(kl, 'tablo.md')
    tablo_denetle(tf, ['| %s | %d | %.3f | %s' % (c['etiket'], c['n'], c['r'], '<0.001' if c['p'] < 0.001 else '%.3f' % c['p']) for c in C])
    od = A.ondalik if A.dil == 'tr' else 'nokta'
    tr = A.dil == 'tr'
    ET = J.get('etiketler', {})
    V = J['veri']
    for ci, c in enumerate(C):
        a, b = c['a'], c['b']
        if a not in V or b not in V or len(V[a]) != len(V[b]):
            hata('korelasyon.json icinde %s/%s degerleri yok; analiz yeniden calistirilmali' % (a, b))
        P = [(x, y) for x, y in zip(V[a], V[b]) if x is not None and y is not None]
        if len(P) != c['n']:
            print('UYUMSUZ: %s: kayittaki tam cift sayisi %d, tablodaki n %d' % (c['etiket'], len(P), c['n']))
            print('DURDURULDU: sekil yazilmadi'); sys.exit(1)
        G, Hh = 90.0, 86.0
        sek = Sekil(G, Hh, gri=A.gri)
        x0, ust = 19 * MM, 9 * MM
        gen, yuk = G * MM - x0 - 5 * MM, Hh * MM - ust - 16 * MM
        xs, ys = [p[0] for p in P], [p[1] for p in P]
        bx, ex, ax, ix = eksen_araligi(min(xs), max(xs))
        by, ey, ay, iy = eksen_araligi(min(ys), max(ys))
        ek = Eksen(sek, x0, ust, gen, yuk, bx, ex, by, ey)
        ek.cerceve()
        ek.x_isaret(ix, [sayi(v, od, basamak_sayisi(ax)) for v in ix])
        ye = [sayi(v, od, basamak_sayisi(ay)) for v in iy]
        ek.y_isaret(iy, ye)
        ek.x_baslik(ET.get(a, a), bosluk=14)
        ek.y_baslik(ET.get(b, b), bosluk=max(metin_genisligi(t, 8) for t in ye) + 12)
        r_ = 1.25 if len(P) <= 200 else 0.9
        for x, y in P:
            sek.daire(ek.X(x), ek.Y(y), r_, '#000000', None, 0.45)
        sym = 'r' if c['test'] == 'P' else 'ρ'
        sek.metin(x0, ust - 4, '%s = %s; p %s' % (sym, sayi(float('%.3f' % c['r']), od, 3), p_metin(c['p'], od)), 7.5, 's', 'b')
        if tr:
            baslik = '%s ile %s arasındaki ilişki' % (ET.get(a, a), ET.get(b, b))
            kat = 'Pearson korelasyon katsayısı (r)' if c['test'] == 'P' else 'Spearman sıra korelasyon katsayısı (ρ)'
            ac = ['Her nokta bir hastayı gösterir; yalnızca iki değişkenin de dolu olduğu hastalar alınmıştır (n = %d). '
                  '%s ve iki yönlü p değeri korelasyon tablosundaki değerlerdir.' % (c['n'], kat)]
        else:
            baslik = 'Relationship between %s and %s' % (ET.get(a, a), ET.get(b, b))
            kat = 'Pearson correlation coefficient (r)' if c['test'] == 'P' else "Spearman's rank correlation coefficient (ρ)"
            ac = ['Each point represents one patient; only patients with data for both variables are included (n = %d). '
                  'The %s and two-sided P value are those in the correlation table.' % (c['n'], kat)]
        bitir_cok(sek, kl, (A.ad or 'sekil_sacilim') + '_' + dosya_adi(a) + '_' + dosya_adi(b), '%s %d.' % (DIL[A.dil]['sekil'], A.no + ci), baslik + '.', ac, G, A)


# ---------------------------------------------------------------- once-sonra (profil) grafigi (eslestirilmis)
PARAMETRIK = ('Eşleştirilmiş t', 'Tekrarlı ANOVA', 'Tekrarlı ANOVA (GG)')


def profil_sekli(A):
    kl = os.path.abspath(A.klasor)
    J = kayit_oku(kl, 'eslestirilmis.json')
    if A.bireysel and not J.get('veri_surum'):
        hata('eslestirilmis.json bu surumle uretilmemis (hasta degerleri yok); --bireysel icin /biyoistatistik:eslestirilmis yeniden calistirilmali')
    OL = [R for R in J['olcumler'] if R.get('tip') == 'sayisal' and R.get('ozet') and R.get('test')]
    if not OL:
        hata('eslestirilmis.json icinde sayisal olcum yok (kategorik olcumler icin: sekil.py cubuk)')
    sec = secim(A.degiskenler)
    if sec:
        ad_ = {R['ad'].casefold(): R for R in OL}
        yok = [s for s in sec if s.casefold() not in ad_]
        if yok:
            hata('sayisal olcum bulunamadi: %s (mevcut: %s)' % (', '.join(yok), ', '.join(R['ad'] for R in OL)))
        OL = [ad_[s.casefold()] for s in sec]
    Z = J['zamanlar']
    K = len(Z)
    tf = os.path.join(kl, 'tablo.md')
    hucre = lambda R: [('%.2f ± %.2f' % (z['ort'], z['ss'])) if R['test'] in PARAMETRIK else (('%.2f (%.2f–%.2f)' % (z['med'], z['q1'], z['q3'])) if z.get('q1') is not None else '%.2f (–)' % z['med']) for z in R['ozet']]
    tablo_denetle(tf, ['| %s | %d | %s |' % (R['ad'], R['n'], ' | '.join(hucre(R))) for R in OL])
    od = A.ondalik if A.dil == 'tr' else 'nokta'
    tr = A.dil == 'tr'
    for oi, R in enumerate(OL):
        par = R['test'] in PARAMETRIK
        # tablodaki yuvarlanmis degerler degil, tablonun uretildigi kayit degerleri cizilir (tablo_denetle ayni oldugunu gosterdi)
        mer = [z['ort'] if par else z['med'] for z in R['ozet']]
        # jamovi kipinde n<3 olcumde ceyreklik yok: yalniz medyan cizilir
        alt = [z['ort'] - z['ss'] if par else (z['q1'] if z.get('q1') is not None else z['med']) for z in R['ozet']]
        ust_ = [z['ort'] + z['ss'] if par else (z['q3'] if z.get('q3') is not None else z['med']) for z in R['ozet']]
        D = None
        if A.bireysel:
            D = R.get('degerler')
            if not D or len(D) != R['n'] or any(len(x) != K for x in D):
                print('UYUMSUZ: %s: kayittaki hasta degerleri tablodaki n (%d) ile uyusmuyor' % (R['ad'], R['n']))
                print('DURDURULDU: sekil yazilmadi'); sys.exit(1)
        tum = alt + ust_ + ([v for x in D for v in x] if D else [])
        b_, e_, adim, isa = eksen_araligi(min(tum), max(tum))
        G = max(70.0, min(150.0, 32 + 24 * K))
        Hh = 72.0
        sek = Sekil(G, Hh, gri=A.gri)
        x0, ust = 19 * MM, 5 * MM
        gen, yuk = G * MM - x0 - 4 * MM, Hh * MM - ust - 14 * MM
        ek = Eksen(sek, x0, ust, gen, yuk, 0, K, b_, e_)
        ek.cerceve()
        ye = [sayi(v, od, basamak_sayisi(adim)) for v in isa]
        ek.y_isaret(isa, ye)
        ek.y_baslik(R['ad'], bosluk=max(metin_genisligi(t, 8) for t in ye) + 12)
        xs = [ek.X(i + 0.5) for i in range(K)]
        for i, z in enumerate(Z):
            sek.cizgi([(xs[i], ust + yuk), (xs[i], ust + yuk + 3)], 0.75)
            for li, parca in enumerate(iki_satir(z, gen / K - 2, 8)):
                sek.metin(xs[i], ust + yuk + 4.5 + li * 3.3 * MM, parca, 8, 'm', 't')
        if D:
            for x in D:
                sek.cizgi([(xs[i], ek.Y(v)) for i, v in enumerate(x)], 0.35, '#BDBDBD')
        sek.cizgi([(xs[i], ek.Y(v)) for i, v in enumerate(mer)], 1.1)
        for i in range(K):
            sek.cizgi([(xs[i], ek.Y(alt[i])), (xs[i], ek.Y(ust_[i]))], 0.9)
            for yv in (alt[i], ust_[i]):
                sek.cizgi([(xs[i] - 2.5, ek.Y(yv)), (xs[i] + 2.5, ek.Y(yv))], 0.9)
            sek.daire(xs[i], ek.Y(mer[i]), 2.0, '#000000', '#000000' if par else '#FFFFFF', 0.9)
        if tr:
            baslik = '%s değerlerinin zamana göre değişimi' % R['ad']
            ac = [('Dolu daireler ortalamayı, dikey çizgiler ± standart sapmayı gösterir.' if par else
                   ceyrek_tanim('İçi boş daireler medyanı, dikey çizgiler birinci ve üçüncü çeyrekliği (Ç1–Ç3) gösterir; çeyreklikler tablolarla aynı tanımla (SPSS HAVERAGE) hesaplanmıştır.', J))
                  + ' Değerler tüm zamanlarda verisi tam olan %d hastadan hesaplanmış olup tablodaki değerlerle aynıdır.' % R['n']
                  + (' İnce gri çizgiler tek tek hastaların ölçümlerini birleştirir.' if D else '')]
        else:
            baslik = 'Change in %s over time' % R['ad']
            ac = [('Filled circles indicate means and vertical lines ± standard deviation.' if par else
                   ceyrek_tanim('Open circles indicate medians and vertical lines the first and third quartiles (Q1–Q3); quartiles were calculated with the same definition as in the tables (SPSS HAVERAGE).', J))
                  + ' Values were calculated from the %d patients with complete data at all time points and match the table.' % R['n']
                  + (' Thin grey lines connect the measurements of individual patients.' if D else '')]
        bitir_cok(sek, kl, (A.ad or 'sekil_profil') + '_' + dosya_adi(R['ad']), '%s %d.' % (DIL[A.dil]['sekil'], A.no + oi), baslik + '.', ac, G, A)


def bitir_cok(sek, klasor, ad, etiket, baslik, aciklama, genislik_mm, A):
    """bitir() ile ayni, ama birden cok sekilde PNG hatasi tum isi durdurmasin diye cikis yapmaz."""
    yol = sek.yaz(klasor, ad, tif=True)
    print('SVG: ' + yol['svg'])
    io.open(os.path.join(klasor, ad + '.md'), 'w', encoding='utf-8').write('**%s** %s\n\n' % (etiket, baslik) + '\n\n'.join(aciklama) + '\n')
    if 'hata' in yol:
        print('UYARI: ' + yol['hata'])
        HATALI.append(ad)
        return
    print('PNG: ' + yol['png'])
    if 'tif' in yol:
        print('TIFF: ' + yol['tif'])
    try:
        print('DOCX: ' + sekil_docx(os.path.join(klasor, ad + '.docx'), yol['png'], etiket, baslik, aciklama, genislik_mm))
    except (ValueError, OSError) as e:
        print('UYARI: Word yazilamadi: %s' % e)
        HATALI.append(ad)


HATALI = []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('tur', choices=['roc', 'kutu', 'km', 'orman', 'cubuk', 'sacilim', 'profil'])
    ap.add_argument('klasor')
    ap.add_argument('--ondalik', choices=['virgul', 'nokta'], default='virgul')
    ap.add_argument('--dil', choices=['tr', 'en'], default='tr')
    ap.add_argument('--gri', action='store_true')
    ap.add_argument('--noktalar', action='store_true', help='kutu grafiginde tek tek gozlemleri de ciz')
    ap.add_argument('--no', type=int, default=1)
    ap.add_argument('--ad')
    ap.add_argument('--zamanlar', help='km: risk tablosu zamanlari, virgulle')
    ap.add_argument('--degiskenler', help='cubuk/profil: cizilecek degiskenler (tablodaki adlariyla), virgulle')
    ap.add_argument('--ciftler', help='sacilim: cizilecek ciftler, "a-b,c-d" (SPSS adlariyla)')
    ap.add_argument('--bireysel', action='store_true', help='profil: tek tek hastalarin cizgileri')
    A = ap.parse_args()
    if not os.path.isdir(A.klasor):
        hata('klasor yok: ' + A.klasor)
    if A.tur == 'roc':
        roc_sekli(A)
    elif A.tur == 'kutu':
        kutu_sekli(A)
        if HATALI:
            sys.exit(4)
    elif A.tur == 'km':
        km_sekli(A)
    elif A.tur == 'orman':
        orman_sekli(A)
    elif A.tur in ('cubuk', 'sacilim', 'profil'):
        {'cubuk': cubuk_sekli, 'sacilim': sacilim_sekli, 'profil': profil_sekli}[A.tur](A)
        if HATALI:
            sys.exit(4)


if __name__ == '__main__':
    main()

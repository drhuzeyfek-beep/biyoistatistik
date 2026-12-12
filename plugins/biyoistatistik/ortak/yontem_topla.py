# -*- coding: utf-8 -*-
# Yontem ("Istatistiksel analiz") bolumu icin projenin kayitlarini toplar ve yazilan metni denetler.
# HICBIR DOSYA YAZMAZ.
#
# Kaynaklar (analiz/<ad>/ altinda): hipotezler.md, _calisma/kontrol/kararlar.csv, _calisma/temiz/temiz.sav,
# _calisma/<tanimlayici|karsilastirma|korelasyon|regresyon|lojistik|eslestirilmis|roc|sagkalim>/<klasor>/<tablo|tanimlayici>.md.
# Kullanilan testler tablo dipnotlarindan (p'deki harfin acikladigi test) okunur; test secim kuralinin
# kullanilmayan dallari "kullanildi" sayilmaz.
#
# Kullanim: yontem_topla.py analiz/<ad>                       kayit listesini yazdirir
#           yontem_topla.py analiz/<ad> --denetle yontem.md   metinde kayitta olmayan test/yontem adi var mi
# Cikis: 0 tamam (denetim gecti), 1 denetim kaldi, 2 girdi hatasi
import os, sys, io, re, csv, json, glob, argparse
from collections import Counter, OrderedDict
from xlsx_oku import fold

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

UST = "ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ"

# Terim sozlugu: (anahtar, gorunen ad, fold edilmis metinde aranan kalip). Sira onemli: eslesen kisim
# silinir, boylece "Welch ANOVA" ayrica "ANOVA", "Fisher-Freeman-Halton" ayrica "Fisher" sayilmaz.
TERIM = [
    ('ffh', 'Fisher-Freeman-Halton kesin testi', r"fisher[- ]freeman[- ]halton"),
    ('fisher', 'Fisher kesin testi', r"fisher'?s?\s+(kesin|exact)"),
    ('welch_anova', 'Welch ANOVA', r"welch'?s?\s+anova"),
    ('welch_t', 'Welch t testi', r"welch'?s?\s+t\b|welch\s+(duzeltmeli\s+)?t\s+test"),
    ('student_t', 'Student t testi', r"student'?s?\s+t\b"),
    ('eslestirilmis_t', 'eslestirilmis t testi', r"eslestirilmis\s+(orneklem(ler)?\s+)?(icin\s+)?t\b|paired[- ]samples?\s+t|paired\s+t"),
    # tekrarli olcumler ANOVA, tek yonlu ANOVA'dan once (yoksa 'ANOVA' kelimesi tek yonlu sayilir)
    ('tekrarli', 'tekrarli olcumler ANOVA', r"tekrarli olcum(ler|lu)?\s*(icin\s+)?(anova|varyans analizi)|repeated[- ]measures\s+(anova|analysis of variance)"),
    ('greenhouse', 'Greenhouse-Geisser duzeltmesi', r"greenhouse[- ]geisser"),
    ('mauchly', 'Mauchly kuresellik testi', r"mauchly"),
    ('anova', 'tek yonlu ANOVA', r"\banova\b|(?<!ko)varyans analizi|analysis of variance"),  # 'kovaryans analizi' ANCOVA'dir
    # 'Wilcoxon sira toplami' Mann-Whitney ile aynidir; isaretli sira testinden once ayrilir
    ('mann_whitney', 'Mann-Whitney U testi', r"(wilcoxon[- ])?mann[- ]whitney|wilcoxon\s+(rank[- ]sum|sira toplam\w*|siralar toplam\w*)"),
    ('wilcoxon', 'Wilcoxon isaretli siralar testi', r"wilcoxon"),
    ('bowker', 'McNemar-Bowker testi', r"mcnemar[- ]bowker|bowker"),
    ('mcnemar', 'McNemar testi', r"mcnemar"),
    ('cochran', 'Cochran Q testi', r"cochran'?s?\s*q\b"),
    ('friedman', 'Friedman testi', r"friedman"),
    ('kendall_w', 'Kendall W', r"kendall'?s?\s*(w\b|uyum)|coefficient of concordance"),
    ('kruskal', 'Kruskal-Wallis testi', r"kruskal[- ]wallis"),
    ('tukey', 'Tukey HSD', r"tukey"),
    ('games_howell', 'Games-Howell', r"games[- ]howell"),
    ('dunn', 'Dunn testi', r"\bdunn"),
    ('durbin_conover', 'Durbin-Conover testi', r"durbin[- ]conover"),  # Friedman sonrasi (jamovi); Durbin-Watson'dan once
    ('bonferroni', 'Bonferroni duzeltmesi', r"bonferroni"),
    ('pearson_kor', 'Pearson korelasyon analizi', r"pearson'?s?\s+(korelasyon|correlation|product|moment)"),
    ('ki_kare', 'Pearson ki-kare testi', r"(ki[- ]?kare|chi[- ]?square[d]?)\s*(test|testi|bagimsizlik|analiz)"),
    ('spearman', 'Spearman sira korelasyon analizi', r"spearman"),
    ('shapiro', 'Shapiro-Wilk testi', r"shapiro[- ]wilk"),
    ('ks', 'Kolmogorov-Smirnov (Lilliefors) testi', r"kolmogorov[- ]smirnov|lilliefors"),
    ('levene', 'Levene testi', r"levene"),
    ('holm', 'Holm duzeltmesi', r"\bholm\b"),
    ('lojistik', 'ikili lojistik regresyon', r"lojistik regresyon|logistic regression"),
    ('dogrusal_reg', 'coklu dogrusal regresyon', r"dogrusal regresyon|linear regression|en kucuk kareler|least squares|\bols\b"),
    ('hosmer', 'Hosmer-Lemeshow testi', r"hosmer[- ]lemeshow"),
    ('nagelkerke', 'Nagelkerke R2', r"nagelkerke"),
    ('cox_snell', 'Cox & Snell R2', r"cox\s*(&|ve|and)\s*snell"),
    ('durbin', 'Durbin-Watson', r"durbin[- ]watson"),
    ('vif', 'VIF', r"\bvif\b|varyans sisirme|variance inflation"),
    ('cohen_d', "Cohen's d", r"cohen'?s?\s*d\b"),
    ('rank_biserial', 'sira-cift serisel korelasyon (rank-biserial)', r"rank[- ]?biserial|sira[- ]cift serisel"),
    ('hedges', "Hedges' g", r"hedges'?s?\s*g\b"),
    ('cramer', "Cramer V", r"cram[eé]r'?s?\s*v\b"),
    ('eta', 'eta kare', r"eta[- ]?kare|eta[- ]squared|η²|η2"),
    ('epsilon', 'epsilon kare', r"epsilon[- ]?kare|epsilon[- ]squared|ε²|ε2"),
    ('roc', 'ROC analizi', r"\broc\b|egri altinda kalan alan|area under the (roc )?curve"),
    ('delong', 'DeLong yontemi', r"delong"),
    ('youden', 'Youden indeksi', r"youden"),
    ('kaplan_meier', 'Kaplan-Meier yontemi', r"kaplan[- ]meier"),
    ('logrank', 'log-rank testi', r"log[- ]?rank|mantel[- ]cox"),
    ('cox', 'Cox orantili hazard regresyonu', r"(?<!mantel.)\bcox\b(?!\s*(&|ve|and)\s*snell)"),
    ('ph_test', 'orantili hazard varsayimi sinamasi', r"orantili hazard(lar)?\s+varsayim|proportional hazards?\s+assumption|zamana bagli (ortak degisken|kovaryat|terim)|time[- ]dependent covariate"),
    # Eklentide olmayan yontemler: metinde gecerse her zaman kalir
    ('ancova', 'ANCOVA', r"ancova|kovaryans analizi|analysis of covariance"),
    ('schoenfeld', 'Schoenfeld artiklari', r"schoenfeld"),
    ('yarisan', 'yarisan riskler (Fine-Gray)', r"yarisan risk|competing risk|fine[- ]gray|kumulatif insidans fonksiyonu"),
    ('kappa', 'kappa', r"\bkappa\b"),
    ('icc', 'sinif ici korelasyon', r"\bicc\b|sinif ici korelasyon|intraclass"),
    ('adimsal', 'adimsal degisken secimi', r"adimsal|stepwise|ileriye dogru secim|geriye dogru (secim|eleme)|backward (selection|elimination)|forward selection"),
    ('donusum', 'logaritmik donusum', r"logaritmik donusum|log[- ]?donusum|log[- ]?transform"),
    ('atama', 'eksik veri atamasi', r"coklu atama|imputasyon|imputation"),
    ('guc', 'guc analizi / orneklem hesabi', r"guc analizi|power analysis|orneklem (buyuklugu )?hesab|sample size calculation"),
]
AD = {k: g for k, g, _ in TERIM}
# Etki buyuklugu yalnizca ilgili test kullanildiysa metne girebilir (not satiri tum olasiliklari sayar)
ETKI = {'cohen_d': ('student_t', 'welch_t', 'eslestirilmis_t'), 'hedges': ('student_t', 'welch_t', 'eslestirilmis_t'), 'rank_biserial': ('mann_whitney', 'wilcoxon'),
        'eta': ('anova', 'welch_anova', 'tekrarli'), 'epsilon': ('kruskal',), 'cramer': ('ki_kare', 'ffh', 'fisher'),
        'kendall_w': ('friedman',)}


def bul(metin):
    """Metindeki terim anahtarlari (siralidir, eslesen kisim silinir).
    Word'un otomatik duzelttigi uzun tire ve kivrik kesme isareti once sadelestirilir (Kruskal–Wallis, Fisher’s)."""
    metin = re.sub('[‐‑‒–—−]', '-', metin)
    metin = re.sub('[‘’ʼ]', "'", metin)
    s = fold(metin)
    out = OrderedDict()
    for k, _, kalip in TERIM:
        rx = re.compile(kalip)
        if rx.search(s):
            out[k] = True
            s = rx.sub(' ', s)
    return list(out)


def dur(m):
    print('HATA: ' + m)
    sys.exit(2)


def oku(f):
    return io.open(f, encoding='utf-8-sig').read()


def parcala(md):
    """tablo.md -> (arastirmaci notu satirlari, dipnot satirlari, diger metin satirlari). Tablo satirlari atilir."""
    not_, dip, diger = [], [], []
    notta = False
    for s in md.splitlines():
        t = s.strip()
        if not t or t.startswith('|'):
            continue
        if t.startswith('>'):
            t = t.lstrip('>').strip()
            if t.startswith('- '):
                not_.append(t[2:])
            continue
        if t.startswith('**Araştırmacı notu'):
            notta = True
            continue
        if t[0] in UST:
            dip.append(t)
        elif notta and t.startswith('- '):
            not_.append(t[2:])
        else:
            diger.append(t)
    return not_, dip, diger


def dipnot_test(d):
    """'ᵃ Student t testi; değerler ortalama ± standart sapma.' -> ('Student t testi', 'ortalama ± standart sapma')"""
    g = d[1:].strip().rstrip('.')
    test, _, deger = g.partition(';')
    deger = re.sub(r'^\s*değerler\s+', '', deger).strip()
    return test.strip(), deger


def analizler(C):
    A = []
    for tur, md in (('tanimlayici', 'tanimlayici'), ('karsilastirma', 'tablo'), ('korelasyon', 'tablo'),
                    ('regresyon', 'tablo'), ('lojistik', 'tablo'), ('eslestirilmis', 'tablo'),
                    ('roc', 'tablo'), ('sagkalim', 'tablo')):
        for d in sorted(glob.glob(os.path.join(C, tur, '*'))):
            f = os.path.join(d, md + '.md')
            if not os.path.isfile(f):
                continue
            notlar, dip, diger = parcala(oku(f))
            a = dict(tur=tur, klasor=os.path.basename(d), md=f, notlar=notlar, dipnot=dip, diger=diger,
                     testler=[], degerler=[], izin=set())
            for x in dip:
                t, v = dipnot_test(x)
                a['testler'].append(t)
                if v and v not in a['degerler']:
                    a['degerler'].append(v)
                a['izin'].update(bul(t))
            tum = ' '.join(notlar + diger)
            if tur == 'karsilastirma':
                a['alt'] = 'cok grup' if os.path.isfile(os.path.join(d, 'sonuc.json')) else 'iki grup'
                if any(k in a['izin'] for k in ('student_t', 'welch_t', 'mann_whitney', 'anova', 'welch_anova', 'kruskal')):
                    a['izin'].update(['shapiro', 'levene'])
                kis = [x for x in diger if x.startswith('Kısaltmalar')]
                for k in bul(' '.join(kis + [n for n in notlar if n.startswith('Etki büyüklüğü')])):
                    if k in ETKI and any(t in a['izin'] for t in ETKI[k]):
                        a['izin'].add(k)
            elif tur == 'korelasyon':
                a['izin'].add('shapiro')
            elif tur == 'roc':
                # dipnotta: ROC analizi (AUC GA DeLong), Youden kesim noktasi; birden cok belirtecte DeLong testi
                a['izin'].update(['roc', 'delong', 'youden'])
            elif tur == 'sagkalim':
                # KM her zaman; log-rank yalniz gruplu analizde (dipnot ᵃ); Cox yalniz Cox tablosu varsa (PH sinamasi notta)
                a['izin'].add('kaplan_meier')
                a['testler'] = [re.sub(r':\s*χ².*$', '', x) for x in a['testler']]
                if any(x.startswith('Cox orantılı hazard regresyonu') for x in diger):
                    a['izin'].update(['cox', 'ph_test'])
            elif tur == 'eslestirilmis':
                # sayisal satirlarda secim kurali Shapiro-Wilk'e, tekrarli ANOVA'da ayrica Mauchly'ye bakar
                if any(k in a['izin'] for k in ('eslestirilmis_t', 'wilcoxon', 'tekrarli', 'friedman')):
                    a['izin'].add('shapiro')
                if 'tekrarli' in a['izin']:
                    a['izin'].add('mauchly')
                kis = [x for x in diger if x.startswith('Kısaltmalar')]
                for k in bul(' '.join(kis)):
                    if k in ETKI and any(t in a['izin'] for t in ETKI[k]):
                        a['izin'].add(k)
            else:  # tanimlayici, regresyon, lojistik: secim kurali yok, tum metin kullanilir
                a['izin'].update(bul(tum))
                if tur == 'tanimlayici':  # normallik tablosundaki testler (adlari tablo basliginda); jamovi'de yalniz Shapiro-Wilk
                    a['izin'].update(['shapiro'] + (['ks'] if 'Kolmogorov-Smirnov p' in tum else []))
                    a['ks'] = 'Kolmogorov-Smirnov p' in tum
                if tur == 'regresyon':
                    a['izin'].add('dogrusal_reg')
                if tur == 'lojistik':
                    a['izin'].add('lojistik')
                    if 'Hosmer-Lemeshow χ²' not in tum:  # jamovi kipinde test yapilmaz; notta yalniz neden verilmedigi yazar
                        a['izin'].discard('hosmer')
            if 'Holm (1979)' in tum:
                a['izin'].add('holm')
            for anahtar in ('Test seçimi', 'Çoklu karşılaştırma', 'Anlamlı ikili farklar', 'Etki büyüklüğü', 'Çeyreklikler'):
                a[anahtar] = next((n for n in notlar if n.startswith(anahtar)), '')
            a['dislanan'] = [n for n in notlar if 'dışlandı' in n or 'eksik veri nedeniyle' in n]
            a['model'] = [x for x in diger if x.startswith(('**Bağımlı', 'Model:', 'Kategorik', 'Tüm değişkenleri',
                                                            'Korelasyonlar', 'Değerler', 'Fark:'))]
            a['model'] += [n for n in notlar if n.startswith(('Veri uzun biçimdedir', 'Wilcoxon satırlarında', 'Eşleştirilmiş t satırlarında',
                                                              'Yön:', 'Pozitif durum:', 'Olay tanımı:'))]
            a['model'] += [x for x in diger if x.startswith(('Pozitif durum:', 'Kısaltmalar: AUC'))]
            if tur == 'eslestirilmis':
                a['dislanan'] += [n for n in notlar if 'analiz dışı bırakılmıştır' in n]
            if tur == 'sagkalim':
                a['dislanan'] += [n for n in notlar if 'analize alınmamıştır' in n]
                a['model'] += [x for x in diger if x.startswith(('Sağkalım Kaplan-Meier', 'Medyan sağkalım için', 'Cox orantılı hazard'))]
                if any(n.startswith('Orantılı hazard varsayımı') for n in notlar):  # sonuc sayisi icermeyen sabit cumle
                    a['model'].append("Orantili hazard varsayimi: her parametre icin zamana bagli x × ln(t) terimi modele eklenerek sinandi (p<0.05 ihlal kabul edildi).")
            if tur == 'roc':
                a['dislanan'] += [n for n in notlar if 'analizine alınmamıştır' in n]
                if any(d.startswith('ᵇ DeLong testi') for d in dip):  # sonuc sayisi icermeyen sabit cumle
                    a['model'].append("AUC karsilastirmasi: tum belirtecleri olan ortak hastalarda, ayni hastalarda iki AUC icin DeLong testiyle (fark: ilk - ikinci belirtec).")
            A.append(a)
    return A


def temizlik(C):
    f = os.path.join(C, 'kontrol', 'kararlar.csv')
    if not os.path.isfile(f):
        return None
    ham = open(f, 'rb').read()
    try:
        txt = ham.decode('utf-8-sig')
    except UnicodeDecodeError:
        txt = ham.decode('cp1254')
    r = list(csv.DictReader(io.StringIO(txt), delimiter=';'))
    k = Counter()
    for x in r:
        v = (x.get('karar') or '').strip().upper()
        if not v:
            k['bos'] += 1
        elif v in ('TUT', 'HARIC', 'SATIR_SIL', 'SINIR', 'YARI'):
            k[v] += 1
        else:
            k['duzeltildi'] += 1
    satir_sil = len(set(x['satir'] for x in r if (x.get('karar') or '').strip().upper() == 'SATIR_SIL'))
    return dict(toplam=len(r), sayim=k, satir_sil=satir_sil,
                temiz=any(os.path.isfile(os.path.join(C, 'temiz', f)) for f in ('temiz.sav', 'temiz.csv')))


def plan_zamani(satir, A):
    """Plan tarihini en eski analiz tablosunun tarihiyle karsilastirir. Dosya tarihi yeniden calistirmada
    yenilenir; bu yuzden yalnizca acik celiskiyi yakalar, hic yoksa haksiz yere suclamaz."""
    import datetime
    if 'yapıldıktan sonra' in satir or 'yapildiktan sonra' in satir:
        return 'UYARI: plan, bazi analizler yapildiktan sonra yazilmis. Metinde "analizlerden once belirlendi" yazma.'
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', satir)
    if not m:
        return 'NOT: plan tarihi okunamadi; "analizlerden once belirlendi" yazmadan once arastirmaciya sor.'
    plan = datetime.date(*map(int, m.groups()))
    ilk = min(datetime.date.fromtimestamp(os.path.getmtime(a['md'])) for a in A)
    if plan > ilk:
        return ('UYARI: plan tarihi (%s) ilk analiz tablosundan (%s) sonra. Metinde "analizlerden once belirlendi" '
                'yazma; arastirmaciya sor.' % (plan, ilk))
    if plan == ilk:
        return ('NOT: plan ile ilk analiz tablosu ayni gunde (%s); "analizlerden once belirlendi" yazmadan once '
                'arastirmaciya sor.' % plan)
    return 'plan (%s) ilk analiz tablosundan (%s) once.' % (plan, ilk)


def spss_surum():
    m = re.search(r'Statistics[\\/](\d+)', sys.executable)
    return m.group(1) if m else ''


def yazdir(P, A, T):
    print('YONTEM KAYDI: %s' % os.path.basename(P))
    print('Bu liste yontem metninin TEK kaynagidir; metin yalnizca buradaki bilgileri icerir.')
    print('')
    h = os.path.join(P, 'hipotezler.md')
    if os.path.isfile(h):
        ht = oku(h)
        m = re.search(r'Plan tarihi:\s*([^\n]+)', ht)
        rev = re.findall(r'^### Revizyon\s+(\S+)', ht, re.M)
        print('HIPOTEZ PLANI: var; %s%s' % (m.group(1).strip() if m else 'tarih yok',
                                            ('; revizyon: ' + ', '.join(rev)) if rev else ''))
        print('PLAN ZAMANI: ' + plan_zamani(m.group(1) if m else '', A))
    else:
        print('HIPOTEZ PLANI: yok')
    jm = os.path.join(P, '_calisma', 'temiz', 'temiz_meta.json')
    if os.path.isfile(jm):  # proje jamovi motoruyla temizlendi (karar_uygula.py --motor jamovi)
        sv = json.load(io.open(jm, encoding='utf-8')).get('surum', {})
        ek = []  # ROC ve sagkalim jmv disindaki R paketleriyle yapilir (jamovi kurulumunda gelir); surum analiz kaydindan
        for tur, kayit, paket, ne in (('roc', 'roc.json', 'ROCR', 'ROC analizi'), ('sagkalim', 'sagkalim.json', 'survival', 'sagkalim analizi')):
            sur = set()
            for f in glob.glob(os.path.join(P, '_calisma', tur, '*', kayit)):
                try:
                    J = json.load(io.open(f, encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                if J.get('kip') == 'jamovi' and os.path.isfile(os.path.join(os.path.dirname(f), 'tablo.md')):
                    sur.add((J.get('motor') or {}).get(paket) or '?')
            if sur:
                ek.append('%s R %s %s paketiyle' % (ne, paket, '/'.join(sorted(sur))))
        print('YAZILIM: jamovi %s (The jamovi project); hesaplamalar jamovi\'nin R %s ortami ve jmv %s paketiyle%s' % (
            sv.get('jamovi', '(surum bulunamadi; arastirmaciya sor)'), sv.get('R', '?'), sv.get('jmv', '?'),
            ('; ' + ', '.join(ek) + ' (paketler jamovi kurulumuyla gelir)') if ek else ''))
    else:
        sv = spss_surum()
        print('YAZILIM: IBM SPSS Statistics %s' % (sv if sv else '(surum bulunamadi; arastirmaciya sor)'))
    print('ANLAMLILIK: p<0.05, iki yonlu (duzeltilmemis p; eklentinin sabit kurali)')
    if T:
        s = T['sayim']
        print('VERI TEMIZLIGI: karar listesinde %d satir; %s%s' % (
            T['toplam'], ', '.join('%s %d' % (k, s[k]) for k in ('TUT', 'HARIC', 'SATIR_SIL', 'SINIR', 'YARI', 'duzeltildi', 'bos') if s[k]),
            '' if T['temiz'] else ' (temiz veri henuz uretilmemis)'))
        print('  HARIC: yalnizca o deger eksik sayildi; SATIR_SIL: hastanin tum kaydi cikarildi (%d satir); '
              'SINIR/YARI: tespit siniri disi degere sinirin kendisi/yarisi yazildi; duzeltildi: dogru deger girildi.' % T['satir_sil'])
    else:
        print('VERI TEMIZLIGI: kayit yok')
    print('')
    for i, a in enumerate(A, 1):
        bas = '%s/%s' % (a['tur'], a['klasor']) + (' (%s)' % a['alt'] if a.get('alt') else '')
        print('ANALIZ %d: %s' % (i, bas))
        if a['testler']:
            print('  KULLANILAN TESTLER (dipnotlardan): ' + ' | '.join(a['testler']))
        if a['degerler']:
            print('  DEGER BICIMLERI: ' + ' | '.join(a['degerler']))
        for anahtar in ('Test seçimi', 'Anlamlı ikili farklar', 'Etki büyüklüğü', 'Çoklu karşılaştırma', 'Çeyreklikler'):
            if a.get(anahtar):
                ek = ' [tam kural; metinde yalnizca kullanilan testlerin dallarini anlat]' if anahtar == 'Test seçimi' else ''
                print('  %s%s: %s' % (anahtar.upper(), ek, a[anahtar]))
        for x in a['model']:
            if x.startswith('Model:'):  # sonuc sayilari yontem metnine girmez: yalnizca istatistik adlari
                x = re.sub(r'\(\d+(,\s*\d+)?\)', '', x)
                x = re.sub(r'\s*[=<>]\s*[−\-]?[\d.,]+', '', x)
                x = re.sub(r'%\s*[\d.,]+|\(olay \d+\)', '', x)
                x = 'Raporlanan model istatistikleri: ' + x[len('Model:'):].strip()
            print('  MODEL/YAKLASIM: ' + x)
        for x in a['dislanan']:
            print('  EKSIK VERI: ' + x)
        if a['tur'] == 'tanimlayici':
            print('  NORMALLIK TESTLERI: Shapiro-Wilk' + (' ve Kolmogorov-Smirnov (Lilliefors duzeltmeli)' if a.get('ks', True) else ''))
        if a['tur'] in ('regresyon', 'lojistik'):
            for n in a['notlar']:
                if not n.startswith(('Doğrulama', 'Kaynak')) and n not in a['dislanan']:
                    print('  NOT: ' + n)
            for x in a['diger']:
                if x.startswith(('B:', 'Kısaltmalar')):
                    print('  KISALTMALAR: ' + x)
        print('  METINDE ADI GECEBILECEK YONTEMLER: ' + ', '.join(AD[k] for k, _, _ in TERIM if k in a['izin']))
        print('')
    izin = set().union(*[a['izin'] for a in A]) if A else set()
    print('TUM PROJEDE METINDE ADI GECEBILECEK YONTEMLER: ' + (', '.join(AD[k] for k, _, _ in TERIM if k in izin) or 'yok'))


def main():
    ap = argparse.ArgumentParser(description='Yontem bolumu icin kayit toplar / metni denetler (dosya yazmaz)')
    ap.add_argument('proje', help='analiz/<ad>')
    ap.add_argument('--denetle', help='denetlenecek yontem metni (.md)')
    a = ap.parse_args()
    P = os.path.abspath(a.proje)
    C = os.path.join(P, '_calisma')
    if not os.path.isdir(C):
        dur('_calisma klasoru yok: %s' % C)
    A = analizler(C)
    if not A:
        dur('tamamlanmis analiz yok (tanimlayici, karsilastirma, korelasyon, regresyon, lojistik, eslestirilmis, roc ya da sagkalim tablosu bulunamadi)')
    if not a.denetle:
        yazdir(P, A, temizlik(C))
        return
    if not os.path.isfile(a.denetle):
        dur('denetlenecek metin bulunamadi: %s' % a.denetle)
    izin = set().union(*[x['izin'] for x in A])
    gecen = bul(oku(a.denetle))
    fazla = [k for k in gecen if k not in izin]
    if fazla:
        print('DENETIM KALDI: metinde kayitta olmayan yontem adi var:')
        for k in fazla:
            print('  KAYITTA YOK: %s' % AD[k])
        print('Bu yontemler bu projede kullanilmamis ya da eklentide yok. Metinden cikarin; kayitta olmayan bir sey yazmayin.')
        sys.exit(1)
    print('DENETIM GECTI: metindeki %d yontem adinin hepsi kayitta var (%s).' % (len(gecen), ', '.join(AD[k] for k in gecen) or '-'))


if __name__ == '__main__':
    main()

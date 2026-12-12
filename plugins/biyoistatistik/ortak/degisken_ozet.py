# -*- coding: utf-8 -*-
# Hipotez ve analiz plani icin degisken ozeti. Excel'i karar_uret.py ile ayni yoldan okur
# (ayni sayfa, ayni tip ve eksik kodu kurallari); HICBIR DOSYA YAZMAZ.
#
# Gosterilenler: her degiskenin tipi, dolu / bos hucre sayisi, eksik kodu olabilecek hucre sayisi
# ve kategorik degiskenlerde her duzeyin n'i (tek degiskenli sayimlar).
# Gosterilmeyenler (bilerek):
#   - sayisal degiskenlerde ortalama, medyan, min-maks ya da dagilim;
#   - iki degiskenli hicbir bilgi: bir kategorik degiskenin duzeyleri grup duzeyleriyle
#     CAPRAZLANMAZ (bu, iliskinin kendisidir; hipotez veriye bakilarak kurulmus olur);
#   - kimlik, kisisel veri ve serbest metin sutunlarinda hucre degerleri.
# --grup verilirse yalnizca her grup duzeyinde diger degiskenlerin kac olguda dolu oldugu sayilir.
# Sayimlar ham veriye (temizlik oncesi) aittir; analizdeki n farkli olabilir.
#
# Kullanim: python degisken_ozet.py veri.xlsx [--grup <degisken>]
# Cikis: 0 tamam, 2 girdi hatasi
import sys, os, argparse
from collections import Counter, defaultdict
from xlsx_oku import oku, tablo, fold, tr_lower, col_name
from excel_tara import PLACEHOLDER, RE_LOD, RE_COMMA, RE_NUMTXT
from sozluk_uret import spss_ad, profil, sayi_str
from minmax_ozet import fmt

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

GIZLI = ('kisisel', 'serbest_metin')


def dur(m):
    print('HATA: ' + m)
    sys.exit(2)


def say_sayisal(vals, kodlar):
    """karar_uret.py ile ayni siniflama: gecerli / eksik kodu / tespit siniri / diger."""
    s = Counter()
    for t, v in vals:
        if t == 'hata':
            s['diger'] += 1
        elif t == 'sayi':
            s['eksik_kodu' if fmt(v) in kodlar else 'gecerli'] += 1
        elif t == 'metin':
            sv = str(v).strip()
            if RE_COMMA.match(sv) or RE_NUMTXT.match(sv):
                s['gecerli'] += 1
            elif RE_LOD.match(sv):
                s['tespit_siniri'] += 1
            elif tr_lower(sv) in PLACEHOLDER:
                s['eksik_kodu'] += 1
            else:
                s['diger'] += 1
        else:
            s['gecerli'] += 1
    return s


def kategori_etiket(rows, c):
    """Satir -> duzey etiketi. Metin duzeylerinde yazim farklari karar_uret.py gibi birlestirilir.
    karar_uret.py gibi kategorik sutunda her metin bir duzeydir: 'Yok' (Var/Yok) yer tutucu sayilmaz."""
    grp = defaultdict(Counter)
    for r in rows:
        if c in rows[r] and rows[r][c][0] == 'metin':
            grp[fold(rows[r][c][1])][str(rows[r][c][1])] += 1
    esle = {}
    for g in grp.values():
        ana = g.most_common(1)[0][0].strip()
        for ham in g:
            esle[ham.strip()] = ana
    et = {}
    for r in rows:
        if c not in rows[r]:
            continue
        t, v = rows[r][c]
        if t == 'metin':
            et[r] = esle.get(str(v).strip())
        elif t == 'sayi':
            et[r] = sayi_str(v)
        else:
            et[r] = None
    return et


def main():
    ap = argparse.ArgumentParser(description='Hipotez plani icin degisken ozeti (dosya yazmaz)')
    ap.add_argument('excel')
    ap.add_argument('--grup', default='', help='kategorik grup degiskeni (baslik, SPSS adi ya da sutun harfi)')
    a = ap.parse_args()

    src = os.path.abspath(a.excel)
    if not os.path.isfile(src):
        dur('dosya bulunamadi: %s' % src)
    if not src.lower().endswith('.xlsx'):
        dur('yalnizca .xlsx dosyalari okunur: %s' % os.path.basename(src))
    try:
        sayfalar = [s for s in oku(src) if s['state'] == 'visible' and s['cells']]
    except Exception as e:
        dur('Excel okunamadi (%s)' % e)
    if not sayfalar:
        dur('dolu ve gorunur sayfa yok')
    sh = sayfalar[0]
    headers, rows, bos, _ = tablo(sh)
    n = len(rows)

    kull, D = set(), []
    for c in sorted(headers):
        h = headers[c] or col_name(c)
        p = profil(c, h, spss_ad(h, kull), rows)
        vals = [rows[r][c] for r in rows if c in rows[r]]
        d = dict(c=c, sutun=col_name(c), baslik=h, spss_ad=p['spss_ad'], tip=p['tip'],
                 dolu=len(vals), bos=n - len(vals))
        if p['tip'] == 'sayisal':
            d['kodlar'] = set(x.strip() for x in p['eksik_kodlar'].split(',') if x.strip())
            d['say'] = say_sayisal(vals, d['kodlar'])
        elif p['tip'] == 'kategorik':
            d['etiket'] = kategori_etiket(rows, c)
            d['duzey'] = Counter(x for x in d['etiket'].values() if x is not None)
            d['eksik_kodu'] = sum(1 for x in d['etiket'].values() if x is None)
        D.append(d)

    G = None
    if a.grup:
        hedef = fold(a.grup)
        for d in D:
            if hedef in (fold(d['baslik']), d['spss_ad'], d['sutun'].lower()):
                G = d
                break
        if G is None:
            dur('grup degiskeni bulunamadi: %s' % a.grup)
        if G['tip'] != 'kategorik':
            dur('grup degiskeni kategorik olmali: %s (%s)' % (G['baslik'], G['tip']))

    print('DEGISKEN OZETI: ham veri, temizlik oncesi. Analizdeki n, veri temizligindeki kararlara gore farkli olabilir.')
    print('Sayfa: %s | olgu (satir): %d | degisken: %d' % (sh['name'], n, len(D)))
    if bos:
        print('Bos satirlar (sayilmadi): %s' % ', '.join(map(str, bos)))
    print('')
    for d in D:
        bas = '%s  %s  [%s]' % (d['sutun'], d['baslik'], d['tip'])
        if d['tip'] in GIZLI:
            print(bas + '  -> analize alinmaz, degerler gosterilmez')
            continue
        if d['tip'] == 'kimlik':
            kim = Counter(fmt(v) if t == 'sayi' else str(v).strip()
                          for t, v in (rows[r][d['c']] for r in rows if d['c'] in rows[r]))
            tekrar = sum(k for k in kim.values() if k > 1)
            ek = '; tekrar eden kimlikli satir %d' % tekrar if tekrar else ''
            print(bas + '  dolu %d; bos %d%s (degerler gosterilmez)' % (d['dolu'], d['bos'], ek))
            if tekrar:
                print('    not: kimlik tekrar ediyor; veri uzun bicimde olabilir (her hasta birden fazla satir, ornegin vizit basina)')
        elif d['tip'] == 'sayisal':
            s = d['say']
            ek = ''.join('; %s %d' % (ad, s[k]) for k, ad in (('eksik_kodu', 'eksik kodu olabilir'),
                         ('tespit_siniri', 'tespit siniri disi'), ('diger', 'sayiya cevrilemeyen')) if s[k])
            print(bas + '  gecerli sayi %d; bos %d%s' % (s['gecerli'], d['bos'], ek))
        elif d['tip'] == 'kategorik':
            ek = '; gecersiz hucre (hata/tarih) %d' % d['eksik_kodu'] if d['eksik_kodu'] else ''
            print(bas + '  dolu %d; bos %d%s' % (d['dolu'] - d['eksik_kodu'], d['bos'], ek))
            for k in sorted(d['duzey'], key=lambda x: (-d['duzey'][x], x)):
                print('      %s: %d' % (k, d['duzey'][k]))
        else:
            print(bas + '  dolu %d; bos %d' % (d['dolu'], d['bos']))

    if G:
        duz = sorted(G['duzey'], key=lambda x: (-G['duzey'][x], x))
        print('')
        print('GRUP: %s. Her grup duzeyinde diger degiskenlerin dolu (kullanilabilir) oldugu olgu sayisi.' % G['baslik'])
        print('Yalnizca sayim: degerler, ortalamalar ve duzey dagilimlari grup ile caprazlanmaz.')
        print('      ' + ' | '.join('%s (n=%d)' % (k, G['duzey'][k]) for k in duz))
        for d in D:
            if d is G or d['tip'] in GIZLI or d['tip'] == 'kimlik':
                continue
            say = Counter()
            for r, g in G['etiket'].items():
                if g is None or d['c'] not in rows[r]:
                    continue
                if d['tip'] == 'sayisal':
                    if say_sayisal([rows[r][d['c']]], d['kodlar'])['gecerli']:
                        say[g] += 1
                elif d['tip'] == 'kategorik':
                    if d['etiket'].get(r) is not None:
                        say[g] += 1
                else:
                    say[g] += 1
            print('  %s  %s: %s' % (d['sutun'], d['baslik'], ' | '.join('%d' % say[k] for k in duz)))


if __name__ == '__main__':
    main()

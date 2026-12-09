# -*- coding: utf-8 -*-
# Veri sozlugu taslagi uretir (hekim Excel'de duzenler, temizlik betigi bunu okur).
# Kullanim: python sozluk_uret.py veri.xlsx [sozluk.csv] [sayfa_adi]
import sys, re, io, csv
from collections import Counter, defaultdict
from xlsx_oku import oku, tablo, fold, tr_lower, col_name
from excel_tara import PLACEHOLDER, MISS_CODES, PII_PAT, RE_COMMA, RE_LOD, RE_NUMTXT

ID_PAT = re.compile(r'(^|_)(id|no|hasta_?no|sira|protokol_?no)($|_)')
# Varsayilan akla yatkin araliklar - HEKIM KONTROL ETMELI
REF = [
    (r'(^|_)yas($|_)', 0, 110, 'yil'),
    (r'(^|_)(hb|hgb|hemoglobin)($|_)', 3, 25, 'g/dL'),
    (r'(^|_)crp($|_)', 0, 500, 'mg/L'),
    (r'(^|_)(boy)($|_)', 40, 230, 'cm'),
    (r'(^|_)(kilo|agirlik)($|_)', 1, 300, 'kg'),
    (r'(^|_)(sigara)', 0, 80, 'yil'),
    (r'(^|_)(bmi|vki)($|_)', 10, 80, 'kg/m2'),
]
KOLON = ['sutun', 'baslik', 'spss_ad', 'tip', 'dahil', 'eksik_kodlar', 'min', 'max', 'birim', 'kategoriler', 'not']

def spss_ad(h, kullanilan):
    a = re.sub(r'\W+', '_', fold(h)).strip('_') or 'v'
    if re.match(r'\d', a):
        a = 'v_' + a
    a = a[:60]
    b, i = a, 2
    while b in kullanilan:
        b = '%s_%d' % (a, i); i += 1
    kullanilan.add(b)
    return b

def sayi_str(x):
    return str(int(x)) if float(x).is_integer() else str(x)

def profil(c, h, ad, rows):
    vals = [rows[r][c] for r in rows if c in rows[r]]
    notlar = []
    d = dict(sutun=col_name(c), baslik=h, spss_ad=ad, tip='', dahil='evet', eksik_kodlar='',
             min='', max='', birim='', kategoriler='', **{'not': ''})
    if PII_PAT.search(fold(h).replace(' ', '_').replace('-', '_')):
        d.update(tip='kisisel', dahil='hayir'); d['not'] = 'Kisisel veri - analize alinmaz'
        return d
    n_eksik = len(rows) - len(vals)
    tc = Counter(t for t, _ in vals)
    nums, txt, kodlar = [], [], Counter()
    for t, v in vals:
        if t in ('sayi', 'tarih'):
            nums.append(v)
        elif t == 'metin':
            sv = str(v).strip()
            if RE_COMMA.match(sv):
                nums.append(float(sv.replace(',', '.'))); notlar.append('virgullu ondalik')
            elif RE_NUMTXT.match(sv):
                nums.append(float(sv)); notlar.append('metin sayi')
            elif RE_LOD.match(sv):
                notlar.append('tespit siniri %s' % sv)
            elif tr_lower(sv) in PLACEHOLDER:
                kodlar[sv] += 1
            else:
                txt.append(sv)
    if ID_PAT.search(fold(h).replace(' ', '_')) and c == 1:
        d.update(tip='kimlik'); d['not'] = 'Kimlik sutunu; tekrar kontrolu yapilir'
        return d
    if tc['tarih'] and tc['tarih'] >= len(vals) / 2:
        d['tip'] = 'tarih'
        if re.search(r'dogum', fold(h)):
            notlar.append('dogum tarihi - yas turetilebilir')
    else:
        diger = [x for x in nums if x not in MISS_CODES]
        for x in nums:
            if x in MISS_CODES and (not diger or x > 1.5 * max(diger) or (x < 0 <= min(diger))):
                kodlar[sayi_str(x)] += 1
        diger = [x for x in nums if sayi_str(x) not in kodlar]
        if txt and len(txt) >= len(diger):
            grp = defaultdict(Counter)
            for t in txt:
                grp[fold(t)][t] += 1
            if len(grp) <= 15:
                etik = sorted(v.most_common(1)[0][0] for v in grp.values())
                esan = {}
                for v in grp.values():
                    ana = v.most_common(1)[0][0]
                    esan[ana] = [k for k in v if k != ana]
                d['tip'] = 'kategorik'
                d['kategoriler'] = ' | '.join('%d=%s%s' % (i + 1, e, ('/' + '/'.join(esan[e])) if esan[e] else '') for i, e in enumerate(etik))
                if any(esan.values()):
                    notlar.append('yazim farklari birlestirildi')
            else:
                d.update(tip='serbest_metin', dahil='hayir'); notlar.append('%d farkli metin' % len(grp))
            if diger:
                notlar.append('ayrica %d sayisal deger' % len(diger))
        else:
            ayri = sorted(set(diger))
            if ayri and len(ayri) <= 5 and all(float(x).is_integer() for x in ayri) and max(ayri) <= 10:
                d['tip'] = 'kategorik'
                d['kategoriler'] = ' | '.join('%s=?' % sayi_str(x) for x in ayri)
                notlar.append('sayisal kodlu - etiketleri yazin')
            else:
                d['tip'] = 'sayisal'
                f = fold(h).replace(' ', '_')
                for pat, lo, hi, br in REF:
                    if re.search(pat, f):
                        d.update(min=lo, max=hi, birim=br); notlar.append('aralik varsayilan - kontrol edin')
                        break
                if diger:
                    notlar.append('gozlenen %s-%s' % (sayi_str(min(diger)), sayi_str(max(diger))))
            if txt:
                notlar.append('ayrica metin: %s' % ', '.join(sorted(set(txt))[:5]))
    d['eksik_kodlar'] = ', '.join(kodlar)
    if n_eksik:
        notlar.append('%d bos hucre' % n_eksik)
    d['not'] = '; '.join(dict.fromkeys(notlar))
    return d

def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else re.sub(r'\.xlsx$', '', src, flags=re.I) + '_sozluk.csv'
    sayfalar = oku(src)
    if len(sys.argv) > 3:
        sh = [s for s in sayfalar if s['name'] == sys.argv[3]][0]
    else:
        sh = [s for s in sayfalar if s['state'] == 'visible' and s['cells']][0]
    headers, rows, bos, _ = tablo(sh)
    kull, satirlar = set(), []
    for c in sorted(headers):
        h = headers[c] or col_name(c)
        satirlar.append(profil(c, h, spss_ad(h, kull), rows))
    with io.open(dst, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=KOLON, delimiter=';')
        w.writeheader(); w.writerows(satirlar)
    print('SAYFA: %s | vaka: %d | sutun: %d -> %s' % (sh['name'], len(rows), len(headers), dst))
    for d in satirlar:
        print(' | '.join(str(d[k]) for k in KOLON).encode('ascii', 'backslashreplace').decode('ascii'))

if __name__ == '__main__':
    main()

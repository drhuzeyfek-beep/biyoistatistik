# -*- coding: utf-8 -*-
# Sayisal/tarih sutunlari icin min/max ozeti + aykiri aday + 3 tartismasiz kural
# (negatif deger, gelecekteki tarih, tarih sirasi). Sabit sinir tahmini YOK; hekim bakar, karar verir.
# Kullanim: python minmax_ozet.py veri.xlsx [rapor.txt]
import sys, io, re, math, statistics, datetime
from xlsx_oku import oku, tablo, fold, col_name
from excel_tara import RE_COMMA, RE_NUMTXT, PII_PAT

ID_PAT = re.compile(r'(^|_)(id|no|hasta_?no|sira|protokol_?no)($|_)')
EXCEL0 = datetime.date(1899, 12, 30)
ETIKET = {'aykiri': 'AYKIRI ADAY', 'isaret': 'TERS ISARET', 'gelecek_tarih': 'GELECEK TARIH', 'tarih_sirasi': 'TARIH SIRASI'}

def sayiya(t, v):
    if t == 'sayi':
        return v
    if t == 'metin':
        s = str(v).strip()
        if RE_COMMA.match(s):
            return float(s.replace(',', '.'))
        if RE_NUMTXT.match(s):
            return float(s)
    return None

def mz(xs):
    # Modifiye z-skoru (Iglewicz-Hoaglin). MAD=0 ise ortalama mutlak sapma yedegi.
    med = statistics.median(xs)
    sap = [abs(x - med) for x in xs]
    mad = statistics.median(sap)
    if mad > 0:
        return [0.6745 * (x - med) / mad for x in xs]
    ort = sum(sap) / len(sap)
    if ort > 0:
        return [(x - med) / (1.2533 * ort) for x in xs]
    return None

def fmt(x):
    return ('%d' % x) if float(x).is_integer() else ('%.4g' % x)

def gun(v):
    return EXCEL0 + datetime.timedelta(days=int(v))

def tarih(v):
    return gun(v).isoformat()

def analiz(headers, rows, bugun=None):
    # Dondurur: idc, ozet[satir tuple], bulgular[dict], notlar[str], metin[str]
    bugun = bugun or datetime.date.today()
    idc = None
    for c in sorted(headers):
        if ID_PAT.search(fold(headers[c]).replace(' ', '_')):
            idc = c
            break

    def hno(r):
        if idc and idc in rows[r]:
            v = rows[r][idc][1]
            return fmt(v) if isinstance(v, float) else str(v).strip()
        return '?'

    ozet, bul, notlar, metin = [], [], [], []
    tsut = {}  # tarih sutunlari: c -> {satir: excel seri no}

    def ekle(tur, c, r, deger, aciklama):
        bul.append({'tur': tur, 'sutun': headers[c] or col_name(c), 'c': c, 'satir': r,
                    'hasta': hno(r), 'deger': deger, 'aciklama': aciklama})

    for c in sorted(headers):
        h = headers[c] or col_name(c)
        if c == idc or PII_PAT.search(fold(h).replace(' ', '_').replace('-', '_')):
            continue
        vals = [(r, rows[r][c]) for r in sorted(rows) if c in rows[r]]
        if not vals:
            continue
        bos_n = len(rows) - len(vals)
        tl = [(r, v) for r, (t, v) in vals if t == 'tarih']
        if tl and len(tl) >= len(vals) / 2:
            mn = min(tl, key=lambda p: p[1]); mx = max(tl, key=lambda p: p[1])
            ozet.append((h, len(tl), bos_n, '%s (s%d)' % (tarih(mn[1]), mn[0]), '%s (s%d)' % (tarih(mx[1]), mx[0]), '-'))
            tsut[c] = dict(tl)
            for r, v in tl:
                if gun(v) > bugun:
                    ekle('gelecek_tarih', c, r, tarih(v), 'bugunden (%s) sonraki tarih' % bugun.isoformat())
            continue
        nums, digr = [], []
        for r, (t, v) in vals:
            x = sayiya(t, v)
            if x is None:
                digr.append((r, v))
            else:
                nums.append((r, x))
        if len(nums) < len(vals) / 2:
            continue  # metin / kategori sutunu
        xs = [x for _, x in nums]
        mn = min(nums, key=lambda p: p[1]); mx = max(nums, key=lambda p: p[1])
        ozet.append((h, len(nums), bos_n, '%s (s%d)' % (fmt(mn[1]), mn[0]), '%s (s%d)' % (fmt(mx[1]), mx[0]), fmt(statistics.median(xs))))
        if digr:
            metin.append('  %s: %s' % (h, ', '.join('"%s" (s%d)' % (str(v).strip(), r) for r, v in digr)))
        # Kural 1: ters isaret - sutunun cogu bir isaretteyken azinlikta kalan isaret supheli (iki yonlu)
        neg = [(r, x) for r, x in nums if x < 0]
        pos = [(r, x) for r, x in nums if x > 0]
        if neg and pos:
            nz = len(neg) + len(pos)
            esik = max(1, 0.1 * nz)
            if nz < 5:
                notlar.append('  %s: hem negatif hem pozitif deger var ama sadece %d sifir-disi deger; isaret kontrolu yapilmadi - min/max\'a bakin.' % (h, nz))
            elif len(neg) <= esik:
                for r, x in neg:
                    ekle('isaret', c, r, fmt(x), 'negatif deger; sutunun %d/%d degeri pozitif' % (len(pos), nz))
            elif len(pos) <= esik:
                for r, x in pos:
                    ekle('isaret', c, r, fmt(x), 'pozitif deger; sutunun %d/%d degeri negatif' % (len(neg), nz))
            else:
                notlar.append('  %s: %d negatif, %d pozitif deger; degisken iki isareti de alabiliyor, isaretlenmedi.' % (h, len(neg), len(pos)))
        if len(set(xs)) <= 5:
            continue  # kodlu kategori olabilir; aykiri aranmaz
        if len(xs) < 8:
            notlar.append('  %s: sadece %d sayisal deger var, aykiri tespiti guvenilmez - min/max\'a bakin.' % (h, len(xs)))
            continue
        z = mz(xs)
        if z is None:
            continue
        zl = mz([math.log(x) for x in xs]) if min(xs) > 0 else None  # carpik (CRP gibi) degiskenlerde yanlis alarmi azaltir
        isaret = [i for i in range(len(xs)) if abs(z[i]) > 3.5 and (zl is None or abs(zl[i]) > 3.5)]
        if isaret:
            kalan = [xs[i] for i in range(len(xs)) if i not in isaret]
            for i in isaret:
                ekle('aykiri', c, nums[i][0], fmt(xs[i]), 'digerleri %s-%s arasi' % (fmt(min(kalan)), fmt(max(kalan))))

    # Kural 3: tarih sirasi
    tc = sorted(tsut)
    dog = set(c for c in tc if 'dogum' in fold(headers[c]))
    for i, a in enumerate(tc):
        for b in tc[i + 1:]:
            ortak = [r for r in sorted(tsut[a]) if r in tsut[b]]
            if not ortak or (a in dog and b in dog):
                continue
            if a in dog or b in dog:
                d, o = (a, b) if a in dog else (b, a)
                for r in ortak:
                    if tsut[o][r] < tsut[d][r]:
                        ekle('tarih_sirasi', o, r, tarih(tsut[o][r]), '%s (%s) tarihinden once' % (headers[d], tarih(tsut[d][r])))
                continue
            once = [r for r in ortak if tsut[a][r] < tsut[b][r]]
            sonra = [r for r in ortak if tsut[a][r] > tsut[b][r]]
            n = len(once) + len(sonra)
            if not (once and sonra):
                continue
            if n >= 5 and len(once) >= 0.9 * n:
                for r in sonra:
                    ekle('tarih_sirasi', b, r, tarih(tsut[b][r]), '%s (%s) tarihinden once; karsilastirilan %d satirin %d tanesinde sonra' % (headers[a], tarih(tsut[a][r]), n, len(once)))
            elif n >= 5 and len(sonra) >= 0.9 * n:
                for r in once:
                    ekle('tarih_sirasi', a, r, tarih(tsut[a][r]), '%s (%s) tarihinden once; karsilastirilan %d satirin %d tanesinde sonra' % (headers[b], tarih(tsut[b][r]), n, len(sonra)))
            else:
                notlar.append('  %s / %s: sira satirdan satira degisiyor (%d once, %d sonra), yon belirsiz - isaretlenmedi.' % (headers[a], headers[b], len(once), len(sonra)))
    return idc, ozet, bul, notlar, metin

def rapor(src, sname, n, ozet, bul, notlar, metin):
    L = ['SAYISAL / TARIH DEGISKENLERI - EN KUCUK / EN BUYUK DEGERLER',
         'Dosya: %s | Sayfa: %s | Vaka: %d' % (src, sname, n), '',
         '%-16s %4s %4s  %-22s %-22s %s' % ('Degisken', 'N', 'Bos', 'En kucuk (satir)', 'En buyuk (satir)', 'Medyan')]
    for o in ozet:
        L.append('%-16s %4d %4d  %-22s %-22s %s' % o)

    def blok(baslik, turler):
        L.extend(['', baslik])
        s = [b for b in bul if b['tur'] in turler]
        for b in s:
            L.append('  [%s] %s: satir %d, hasta_no=%s, deger=%s  (%s)' % (
                ETIKET[b['tur']], b['sutun'], b['satir'], b['hasta'], b['deger'], b['aciklama']))
        if not s:
            L.append('  yok')
    blok('AYKIRI ADAYLAR (digerlerinden belirgin farkli; hata da olabilir, gercek de):', ('aykiri',))
    blok('IMKANSIZ / TUTARSIZ DEGERLER (ters isaret, gelecek tarih, tarih sirasi):', ('isaret', 'gelecek_tarih', 'tarih_sirasi'))
    L += ['', 'NOTLAR:'] + (notlar or ['  yok'])
    L += ['', 'SAYI OLMAYAN HUCRELER (sayisal sutunlarda):'] + (metin or ['  yok'])
    return '\n'.join(L)

def main():
    src = sys.argv[1]
    sh = [s for s in oku(src) if s['state'] == 'visible' and s['cells']][0]
    headers, rows, bos, hdr = tablo(sh)
    idc, ozet, bul, notlar, metin = analiz(headers, rows)
    txt = rapor(src, sh['name'], len(rows), ozet, bul, notlar, metin)
    if len(sys.argv) > 2:
        with io.open(sys.argv[2], 'w', encoding='utf-8') as f:
            f.write(txt + '\n')
    print(txt.encode('ascii', 'backslashreplace').decode('ascii'))

if __name__ == '__main__':
    main()

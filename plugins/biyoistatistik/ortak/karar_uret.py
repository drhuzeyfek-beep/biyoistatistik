# -*- coding: utf-8 -*-
# Karar listesi uretir: supheli her hucre tek satir. Hekim 'karar' sutununu doldurur.
# Hicbir deger burada degistirilmez. Temizlik betigi bu listeyi ve plan.json'u okur.
# Kullanim: python karar_uret.py veri.xlsx [cikti_klasoru] [--zaman <sutun>]
#   --zaman: uzun bicimli veri (her hasta-zaman bir satir). Kimlik tekrari ancak ayni hasta AYNI zamanda birden
#            fazla satirdaysa sorun sayilir. Sutun baslik, SPSS adi ya da harfle verilir; plan.json'a yazilir.
import sys, os, io, csv, json, hashlib
from collections import defaultdict, Counter
from xlsx_oku import oku, tablo, fold, col_name
from excel_tara import PLACEHOLDER, MISS_CODES, RE_LOD, RE_COMMA, RE_NUMTXT
from xlsx_oku import tr_lower
from sozluk_uret import spss_ad, profil
from minmax_ozet import analiz, rapor, fmt, tarih

KOLON = ['no', 'satir', 'hasta_no', 'sutun', 'degisken', 'deger', 'sorun', 'oneri', 'secenekler', 'karar']
SEC_SAYI = 'TUT | HARIC | SATIR_SIL | dogru sayi'
SEC_LOD = 'SINIR | YARI | HARIC | SATIR_SIL'
SEC_TARIH = 'TUT | HARIC | SATIR_SIL | dogru tarih (GG.AA.YYYY)'
SEC_TEKRAR = 'TUT | SATIR_SIL'

def goster(t, v):
    if t == 'tarih':
        return tarih(v)
    if isinstance(v, float):
        return fmt(v)
    return str(v).strip()

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()

def main():
    arg = sys.argv[1:]; zaman = None
    if '--zaman' in arg:
        i = arg.index('--zaman')
        if i + 1 >= len(arg):
            print('HATA: --zaman icin sutun verilmeli'); sys.exit(2)
        zaman = arg[i + 1]; del arg[i:i + 2]
    src = os.path.abspath(arg[0])
    out = arg[1] if len(arg) > 1 else os.path.join(os.path.dirname(src), 'kontrol')
    os.makedirs(out, exist_ok=True)
    sh = [s for s in oku(src) if s['state'] == 'visible' and s['cells']][0]
    headers, rows, bos, hdr = tablo(sh)
    kull, ad, prof = set(), {}, {}
    for c in sorted(headers):
        h = headers[c] or col_name(c)
        ad[c] = spss_ad(h, kull)
        prof[c] = profil(c, h, ad[c], rows)
    idc, ozet, bul, notlar, metin = analiz(headers, rows)
    zc = None
    if zaman is not None:
        zf = fold(zaman)
        zc = next((c for c in sorted(headers) if fold(headers[c] or '') == zf or fold(ad[c]) == zf or col_name(c) == zaman.upper()), None)
        if zc is None:
            print('HATA: zaman sutunu bulunamadi: %s' % zaman); sys.exit(2)
        if not idc:
            print('HATA: uzun bicim icin kimlik (hasta no) sutunu gerekli, bulunamadi'); sys.exit(2)

    def hno(r):
        if idc and idc in rows[r]:
            return goster(*rows[r][idc])
        return '?'

    kay = {}
    def ekle(r, c, deger, sorun, oneri, secenek):
        k = (r, c)
        if k not in kay:
            kay[k] = dict(satir=r, c=c, deger=deger, sorun=[sorun], oneri=oneri, secenek=secenek)
            return
        d = kay[k]
        if sorun not in d['sorun']:
            d['sorun'].append(sorun)
        if d['oneri'] == '?':
            d['oneri'] = oneri
        elif oneri != '?' and oneri != d['oneri']:
            d['oneri'] = '?'

    otomatik = []
    kat_esle = {}
    for c in sorted(headers):
        p = prof[c]; h = headers[c] or col_name(c)
        if p['tip'] == 'sayisal':
            kodlar = set(x.strip() for x in p['eksik_kodlar'].split(',') if x.strip())
            for r in sorted(rows):
                if c not in rows[r]:
                    continue
                t, v = rows[r][c]
                if t == 'hata':
                    ekle(r, c, str(v), 'Excel hata hucresi', 'HARIC', SEC_SAYI)
                elif t == 'sayi' and fmt(v) in kodlar:
                    ekle(r, c, fmt(v), 'eksik veri kodu olabilir (sutundaki diger degerlerden cok buyuk)', 'HARIC', SEC_SAYI)
                elif t == 'metin':
                    sv = str(v).strip()
                    if RE_COMMA.match(sv):
                        otomatik.append('Satir %d | %s: "%s" -> %s (virgul -> nokta)' % (r, h, sv, sv.replace(',', '.')))
                    elif RE_NUMTXT.match(sv):
                        otomatik.append('Satir %d | %s: "%s" metin olarak saklanmis -> sayi' % (r, h, sv))
                    elif RE_LOD.match(sv):
                        ekle(r, c, sv, 'tespit siniri disi deger (SINIR: sinirin kendisi, YARI: sinir/2)', '?', SEC_LOD)
                    elif tr_lower(sv) in PLACEHOLDER:
                        ekle(r, c, sv, 'yer tutucu - olculmemis olabilir', 'HARIC', SEC_SAYI)
                    else:
                        ekle(r, c, sv, 'sayiya cevrilemeyen metin', '?', SEC_SAYI)
        elif p['tip'] == 'kategorik':
            grp = defaultdict(Counter)
            for r in rows:
                if c in rows[r] and rows[r][c][0] == 'metin':
                    grp[fold(rows[r][c][1])][str(rows[r][c][1])] += 1
            esle = {}
            for g in grp.values():
                ana = g.most_common(1)[0][0].strip()
                for ham in g:
                    esle[ham.strip()] = ana
            kat_esle[c] = esle
            for r in sorted(rows):
                if c in rows[r] and rows[r][c][0] == 'metin':
                    ham = str(rows[r][c][1])
                    if ham != esle[ham.strip()]:
                        otomatik.append('Satir %d | %s: "%s" -> "%s" (yazim birlestirildi)' % (r, h, ham, esle[ham.strip()]))

    for b in bul:
        r, c = b['satir'], b['c']
        if b['tur'] == 'aykiri':
            if (r, c) in kay and any('eksik veri kodu' in s for s in kay[(r, c)]['sorun']):
                continue
            ekle(r, c, b['deger'], 'aykiri aday (%s)' % b['aciklama'], '?', SEC_SAYI)
        elif b['tur'] == 'isaret':
            ekle(r, c, b['deger'], 'ters isaret (%s)' % b['aciklama'], '?', SEC_SAYI)
        elif b['tur'] == 'gelecek_tarih':
            ekle(r, c, b['deger'], 'gelecekteki tarih', '?', SEC_TARIH)
        elif b['tur'] == 'tarih_sirasi':
            ekle(r, c, b['deger'], 'tarih sirasi: %s' % b['aciklama'], '?', SEC_TARIH)

    if idc:
        grp = defaultdict(list)
        for r in sorted(rows):
            if idc in rows[r]:
                # uzun bicimde anahtar (hasta, zaman): ayni hastanin farkli zamanlardaki satirlari tekrar degildir
                z = goster(*rows[r][zc]) if (zc and zc in rows[r]) else None
                grp[(goster(*rows[r][idc]), z)].append(r)
        for (k, z), rs in grp.items():
            kz = ('%s (zaman %s)' % (k, z if z is not None else 'bos')) if zc else k
            if len(rs) < 2:
                continue
            for r in rs:
                ayni = [q for q in rs if q != r and rows[q] == rows[r]]
                if ayni:
                    on = 'SATIR_SIL' if any(q < r for q in ayni) else 'TUT'
                    s = 'hasta_no %s tekrar; satir %s ile birebir ayni' % (kz, ', '.join(map(str, ayni)))
                else:
                    on = '?'
                    s = 'hasta_no %s tekrar; diger satir(lar): %s, degerler farkli' % (kz, ', '.join(str(q) for q in rs if q != r))
                ekle(r, idc, k, s, on, SEC_TEKRAR)

    liste = []
    for i, k in enumerate(sorted(kay), 1):
        d = kay[k]; c = d['c']
        liste.append({'no': i, 'satir': d['satir'], 'hasta_no': hno(d['satir']), 'sutun': col_name(c),
                      'degisken': headers[c] or col_name(c), 'deger': d['deger'], 'sorun': ' + '.join(d['sorun']),
                      'oneri': d['oneri'], 'secenekler': d['secenek'], 'karar': ''})
    with io.open(os.path.join(out, 'kararlar.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=KOLON, delimiter=';')
        w.writeheader(); w.writerows(liste)

    plan = {'kaynak': src, 'sha256': sha256(src), 'sayfa': sh['name'], 'baslik_satiri': hdr,
            'kimlik_sutunu': ad.get(idc) if idc else None, 'bos_satirlar': bos,
            'zaman_sutunu': ad.get(zc) if zc else None,
            'degiskenler': [{'sutun': col_name(c), 'c': c, 'baslik': headers[c] or col_name(c), 'spss_ad': ad[c],
                             'tip': prof[c]['tip'], 'kategori_esle': kat_esle.get(c, {})} for c in sorted(headers)]}
    with io.open(os.path.join(out, 'plan.json'), 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)

    with io.open(os.path.join(out, 'minmax_raporu.txt'), 'w', encoding='utf-8') as f:
        f.write(rapor(src, sh['name'], len(rows), ozet, bul, notlar, metin) + '\n')

    B = ['VERI KONTROLU - BILGI (karar gerektirmez)', 'Dosya: %s' % src, 'SHA-256: %s' % plan['sha256'], '']
    B += ['BOS SATIRLAR (temizlikte cikarilacak): ' + (', '.join(map(str, bos)) if bos else 'yok'), '']
    B += ['OTOMATIK DUZELTMELER:'] + (otomatik or ['  yok'])
    B += ['', 'NOTLAR:'] + (notlar or ['  yok'])
    B += ['', 'KARAR LISTESI: kararlar.csv (%d satir)' % len(liste),
          'Her satirda "karar" sutununu doldurun:',
          '  TUT   = deger dogru, oldugu gibi kalsin',
          '  HARIC = SADECE bu deger haric tutulsun (eksik sayilir); hastanin diger degiskenleri analizde kalir',
          '  SATIR_SIL = hasta kaydi tamamen veri setinden cikarilsin (program bunu degerler icin onermez)',
          '  Not: SATIR_SIL secilen satirin diger hucreleri icin karar gerekmez.',
          '  SINIR / YARI = tespit siniri degerleri icin sinirin kendisi / yarisi',
          '  sayi veya tarih = dogru deger (orn. 50 ya da 12.03.2021)',
          '"oneri" sutunu sadece yol gostericidir; karar sutunu bos kalan satir varsa temizlik baslamaz.']
    with io.open(os.path.join(out, 'bilgi.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(B) + '\n')

    def a(s):
        return s.encode('ascii', 'backslashreplace').decode('ascii')
    print(a('\n'.join(B)))
    print('\n=== kararlar.csv ===')
    print(a(';'.join(KOLON)))
    for d in liste:
        print(a(';'.join(str(d[k]) for k in KOLON)))
    print('\nDEGISKENLER:')
    for v in plan['degiskenler']:
        print(a('  %s %s -> %s [%s] %s' % (v['sutun'], v['baslik'], v['spss_ad'], v['tip'], v['kategori_esle'] or '')))

if __name__ == '__main__':
    main()

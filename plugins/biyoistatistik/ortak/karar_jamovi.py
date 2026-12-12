# -*- coding: utf-8 -*-
"""karar_uygula.py'nin jamovi dali: temiz.csv + temiz_meta.json yazar.

Kararlar karar_uygula.py'de denetlenmis olarak gelir (hata varsa buraya hic gelinmez). Dogrulama iki katmanli:
  1) Excel R (openxlsx) ile ikinci kez okunur; her veri hucresi Python okuyucusuyla (xlsx_oku) karsilastirilir.
  2) Yazilan temiz.csv, analizlerin okudugu yolla R'da geri okunur; her hucre Excel + kararlardan beklenen
     degerle karsilastirilir. Tek uyumsuzlukta temiz.csv silinir (cikis 1). Motor calismazsa cikis 2.
"""
import os, io, sys, json, datetime
import motor

EXCEL0 = datetime.datetime(1899, 12, 30)


def iso(seri):
    t = EXCEL0 + datetime.timedelta(days=seri)
    return t.strftime('%Y-%m-%d') if t.time() == datetime.time(0) else t.strftime('%Y-%m-%d %H:%M:%S')


def uygula(G):
    rows, DEG, UYG, SIL, KOD, plan, out, xlsx = (G[k] for k in ('rows', 'DEG', 'UYG', 'SIL', 'KOD', 'plan', 'out', 'xlsx'))
    bekle, dur = G['bekle'], G['dur']
    os.makedirs(out, exist_ok=True)
    MD = os.path.join(out, '_motor')
    try:
        sv = motor.surum()
        X, _ = motor.r_calistir('excel_oku', {'xlsx': os.path.abspath(xlsx), 'sayfa': plan['sayfa']}, MD, 'excel')
    except motor.MotorHatasi as e:
        print('DURDURULDU: ' + str(e)); sys.exit(2)

    # --- 1) Excel iki okuyucuda ayni mi? ---
    S = X['sutunlar']

    def rh(s, c):
        if c - 1 >= len(S) or s - 1 >= len(S[c - 1]):
            return None
        v = S[c - 1][s - 1]
        return None if v is None or str(v).strip() == '' else v

    def ayni(cell, rv):
        if cell is None or (cell[0] == 'metin' and str(cell[1]).strip() == ''):
            return rv is None
        t, val = cell
        if t == 'hata':  # Excel hata hucresi (#N/A vb.): iki okuyucu farkli gosterir; karar listesinde zaten ele alinir
            return True
        if rv is None:
            return False
        if t in ('sayi', 'tarih'):
            try:
                return abs(float(rv) - val) <= 1e-9 * max(1.0, abs(val))
            except ValueError:
                return False
        return str(rv).strip() == str(val).strip()

    fark = []
    for d in DEG:
        if (rh(1, d['c']) or '').strip() != str(d['baslik']).strip():
            fark.append('baslik %s: R %r, plan %r' % (d['sutun'], rh(1, d['c']), d['baslik']))
    n_h = 0
    for s in sorted(rows):
        for d in DEG:
            n_h += 1
            if not ayni(rows[s].get(d['c']), rh(s, d['c'])):
                fark.append('satir %d, %s: Python %r, R %r' % (s, d['spss_ad'], rows[s].get(d['c']), rh(s, d['c'])))
    if fark:
        print('!!! DOGRULAMA BASARISIZ: Excel iki okuyucuda farkli okundu (%d hucre), dosya yazilmadi:' % len(fark))
        print('\n'.join(fark[:40]))
        sys.exit(1)
    print('Excel ikinci okuma (R openxlsx %s): %d hucre Python okuyucusuyla ayni.' % (X.get('openxlsx', '?'), n_h))

    # --- 2) temiz.csv ---
    def deger(s, d):
        ad = d['spss_ad']
        if d['tip'] == 'tarih':
            kr = UYG.get((s, ad), ('TUT', None)); cell = rows[s].get(d['c'])
            if kr[0] == 'HARIC' or cell is None and kr[0] != 'TARIH':
                return None
            return kr[1].isoformat() if kr[0] == 'TARIH' else iso(cell[1])
        v = bekle(s, d)
        if d['tip'] == 'kimlik' and isinstance(v, float):
            return str(int(v)) if v == int(v) else repr(v)
        if d['tip'] in ('sayisal', 'kategorik') and v is not None:
            return float(v)
        return v

    def orj(s, d):
        cell = rows[s].get(d['c'])
        if cell is None:
            return None
        t, val = cell
        return iso(val) if t == 'tarih' else (repr(val) if t == 'sayi' else str(val))

    VER = [d for d in DEG if d['tip'] != 'kimlik']
    SUT = ['satir'] + [d['spss_ad'] for d in DEG] + [d['spss_ad'] + '_orj' for d in VER]
    KAL = sorted(s for s in rows if s not in SIL)
    BEK = [[float(s)] + [deger(s, d) for d in DEG] + [orj(s, d) for d in VER] for s in KAL]
    meta = {'motor': 'jamovi', 'surum': sv, 'kaynak': os.path.abspath(xlsx), 'sha256': plan['sha256'],
            'olusturma': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),
            'degiskenler': [{'ad': 'satir', 'tip': 'satir', 'baslik': 'Excel satir numarasi'}] +
                           [dict({'ad': d['spss_ad'], 'tip': d['tip'], 'baslik': d['baslik']},
                                 **({'etiketler': {str(c): e for e, c in KOD[d['spss_ad']].items()}} if d['tip'] == 'kategorik' else {}))
                            for d in DEG] +
                           [{'ad': d['spss_ad'] + '_orj', 'tip': 'orj', 'baslik': d['baslik'] + ' (Excel orijinali)'} for d in VER]}
    cf, mf = os.path.join(out, 'temiz.csv'), os.path.join(out, motor.META)
    motor.csv_yaz(cf, SUT, BEK)
    io.open(mf, 'w', encoding='utf-8').write(json.dumps(meta, ensure_ascii=False, indent=1))

    def sil_cik(kod, mesaj):
        for f_ in (cf, mf):
            if os.path.exists(f_):
                os.remove(f_)
        print(mesaj); sys.exit(kod)

    # --- 3) R geri okuma ---
    try:
        Y, _ = motor.r_calistir('veri_oku', {'veri': cf, 'meta': mf}, MD, 'okuma')
    except motor.MotorHatasi as e:
        sil_cik(2, 'DURDURULDU: ' + str(e))
    RS = Y['sutunlar']; fark = []
    if Y['satir_sayisi'] != len(KAL) or sorted(RS) != sorted(SUT):
        fark.append('R %d satir / sutunlar %s; beklenen %d satir / %s' % (Y['satir_sayisi'], sorted(RS), len(KAL), sorted(SUT)))
    else:
        for j, ad in enumerate(SUT[:1 + len(DEG)]):  # satir + analiz sutunlari (orijinal metin sutunlari bilgi icindir)
            for i, s in enumerate(KAL):
                e, g = BEK[i][j], RS[ad][i]
                if isinstance(e, float):
                    ok = g is not None and abs(float(g) - e) <= 1e-9 * max(1.0, abs(e))
                else:
                    ok = (e is None and g is None) or (e is not None and g is not None and str(g) == str(e))
                if not ok:
                    fark.append('satir %d | %s: R %r, beklenen %r' % (s, ad, g, e))
    if fark:
        sil_cik(1, '!!! DOGRULAMA BASARISIZ, temiz.csv silindi:\n' + '\n'.join(fark[:40]))
    print('Dogrulama: %d satir x %d degisken = %d hucre Excel ve kararlardan yeniden hesaplandi; temiz.csv R ile geri '
          'okundu, uyumsuzluk yok.' % (len(KAL), len(DEG), len(KAL) * len(DEG)))
    if os.path.exists(os.path.join(out, 'temiz.sav')):  # proje tek motorla calisir
        os.remove(os.path.join(out, 'temiz.sav'))
        print('NOT: onceki SPSS ciktisi (temiz.sav) kaldirildi; proje jamovi motoruyla devam ediyor.')
    G['rapor'](len(KAL), 'Her degiskenin Excel orijinali <ad>_orj sutununda duruyor. Motor: jamovi %s (jmv %s, R %s).'
               % (sv.get('jamovi'), sv.get('jmv'), sv.get('R')))

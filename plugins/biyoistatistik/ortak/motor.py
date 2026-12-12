# -*- coding: utf-8 -*-
"""jamovi motoru: kopyalanmis jamovi R'ini (jmv) yalitilmis olarak calistirir; temiz.csv okur/yazar.

Motor klasoru motor_kur.sh ile kurulur: BIYO_MOTOR ya da %USERPROFILE%\\biyoistatistik-motor, alt klasor jamovi.
Projenin motoru temiz veri dosyasindan anlasilir: temiz.sav -> SPSS, temiz.csv (+ temiz_meta.json) -> jamovi.
R'a is (girdi) bir UTF-8 JSON dosyasiyla verilir, sonuc yine JSON dosyasiyla doner; kullanicinin kendi R
kurulumu ve kutuphaneleri karismaz (Rscript --vanilla, R_LIBS* yalnizca kopyadaki klasorler).
Hicbir dis kutuphane gerektirmez; import edildiginde hicbir sey calistirmaz. Python 3.8 ve 3.13 ile calisir.
"""
import os, io, sys, json, csv, subprocess

# R betikleri; BIYO_JMV_DIZIN yalnizca gelistirme/test icindir (or. bilerek bozulmus kopru ile dogrulamanin sinanmasi)
R_DIZIN = os.environ.get('BIYO_JMV_DIZIN') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'jmv')
META = 'temiz_meta.json'
# jamovi motoruna tasinmis analizler (yalniz_spss mesaji ve skill metinleri bununla uyumlu tutulur)
JAMOVI_HAZIR = ['veri temizleme', 'tanimlayici istatistikler', 'iki grup karsilastirmasi', 'cok grup karsilastirmasi', 'korelasyon', 'regresyon', 'lojistik regresyon', 'eslestirilmis olcumler', 'kutu grafigi', 'ROC analizi', 'sagkalim analizi']


class MotorHatasi(Exception):
    """Motor calismadi ya da beklenen ciktiyi vermedi (dogrulama uyumsuzlugu DEGIL; cikis kodu 2)."""


def kok():
    return os.environ.get('BIYO_MOTOR') or os.path.join(os.environ.get('USERPROFILE') or os.path.expanduser('~'), 'biyoistatistik-motor')


def dizin():
    return os.path.join(kok(), 'jamovi')


def surum():
    f = os.path.join(dizin(), 'surum.json')
    if not os.path.isfile(f):
        raise MotorHatasi('jamovi motoru kurulu degil (%s). Once motor_kur.sh calistirilmali.' % dizin())
    return json.load(io.open(f, encoding='utf-8'))


def jamovi_mi(veri_yolu):
    return veri_yolu.lower().endswith('.csv')


def yalniz_spss(argv):
    """Henuz jamovi'ye tasinmamis analiz betikleri: veri temiz.csv ise anlasilir mesajla durur (cikis 2)."""
    for x in argv[1:]:
        if x.lower().endswith('.csv') and os.path.isfile(x) and os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(x)), META)):
            print('DURDURULDU: bu proje jamovi motoruyla temizlendi (temiz.csv). %s jamovi motorunda henuz yok; '
                  'su an jamovi ile yapilabilenler: %s. Bu analiz icin SPSS gerekir.'
                  % (os.path.basename(argv[0]), ', '.join(JAMOVI_HAZIR)))
            sys.exit(2)


def r_calistir(betik, is_, cikti_klasoru, ad):
    """jmv/<betik>.R'i calistirir. is_ (dict) <ad>_is.json olarak yazilir, sonuc <ad>_sonuc.json'dan okunur."""
    d = dizin(); surum()
    rs = os.path.join(d, 'R', 'bin', 'x64', 'Rscript.exe')
    libs = os.pathsep.join([os.path.join(d, 'modules', 'jmv', 'R'), os.path.join(d, 'modules', 'base', 'R')])
    os.makedirs(cikti_klasoru, exist_ok=True)
    fi = os.path.join(cikti_klasoru, ad + '_is.json'); fs = os.path.join(cikti_klasoru, ad + '_sonuc.json')
    if os.path.exists(fs):
        os.remove(fs)
    is_ = dict(is_, sonuc=fs)
    io.open(fi, 'w', encoding='utf-8').write(json.dumps(is_, ensure_ascii=False, indent=1))
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('R_')}
    env.update(R_LIBS=libs, R_LIBS_USER=libs, R_LIBS_SITE=libs)
    p = subprocess.run([rs, '--vanilla', os.path.join(R_DIZIN, betik + '.R'), fi], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, env=env)
    log = p.stdout.decode('utf-8', 'replace').strip()
    if p.returncode != 0 or not os.path.isfile(fs):
        raise MotorHatasi('jamovi (R) calismadi (%s, cikis %d):\n%s' % (betik, p.returncode, log[-2000:]))
    return json.load(io.open(fs, encoding='utf-8')), log


# ---------------- temiz.csv ----------------
def sayi_yaz(v):
    if v is None:
        return ''
    if isinstance(v, float):
        return repr(v)  # tam hassasiyet; R ayni ondalik metni ayni double'a cevirir
    return str(v)


def csv_yaz(yol, sutunlar, satirlar):
    with io.open(yol, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, lineterminator='\r\n')
        w.writerow(sutunlar)
        for r in satirlar:
            w.writerow([sayi_yaz(x) for x in r])


def veri_oku(csv_yolu):
    """temiz.csv + temiz_meta.json -> (kol{ad: [deger]}, meta). Sayisal/kategorik/satir sutunlari float ya da None."""
    mf = os.path.join(os.path.dirname(os.path.abspath(csv_yolu)), META)
    if not os.path.isfile(mf):
        raise MotorHatasi('%s yok; temiz.csv karar_uygula.py --motor jamovi ile uretilmelidir.' % mf)
    meta = json.load(io.open(mf, encoding='utf-8'))
    tip = {d['ad']: d['tip'] for d in meta['degiskenler']}
    with io.open(csv_yolu, encoding='utf-8-sig', newline='') as f:
        r = list(csv.reader(f))
    bas = r[0]; kol = {b: [] for b in bas}
    for sat in r[1:]:
        for b, x in zip(bas, sat):
            if tip.get(b) in ('sayisal', 'kategorik') or b == 'satir':
                kol[b].append(float(x) if x != '' else None)
            else:
                kol[b].append(x if x != '' else None)
    return kol, meta


def etiketler(meta):
    """{degisken: {kod(float): etiket}}"""
    return {d['ad']: {float(k): v for k, v in d.get('etiketler', {}).items()} for d in meta['degiskenler']}

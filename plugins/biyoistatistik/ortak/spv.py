# -*- coding: utf-8 -*-
# SPSS Viewer dosyasi (.spv): analiz sirasindaki tum SPSS ciktisini (tablolar, uyarilar, komut kaydi)
# kullanicinin SPSS'te acabilecegi bir dosyaya yazar. Betiklerin dogrulama icin kullandigi OXML
# isteklerinden bagimsizdir (ayri OMS etiketi); onlarin sonucunu etkilemez.
# Kayit, betik nasil biterse bitsin (basari, dogrulama hatasi, sys.exit) atexit ile kapatilir.
import os, atexit
import spss

ETIKET = 'spv'
_acik = [False]


def _q(s):
    return "'" + str(s).replace(os.sep, '/').replace("'", "''") + "'"


def bitir():
    if not _acik[0]:
        return
    _acik[0] = False
    try:
        spss.Submit("OMSEND TAG=['%s']." % ETIKET)
    except Exception:
        pass


def baslat(klasor, ad='spss_cikti.spv'):
    """Kaydi baslatir, dosya yolunu doner. Onceki calismadan kalan dosya silinir."""
    f = os.path.join(klasor, ad)
    if os.path.exists(f):
        try:
            os.remove(f)
        except OSError:
            print('Not: onceki %s silinemedi (SPSS\'te acik olabilir); bu calismanin ciktisi yazilamayabilir.' % ad)
    spss.Submit("OMS /SELECT ALL /DESTINATION FORMAT=SPV OUTFILE=%s /TAG='%s'." % (_q(f), ETIKET))
    _acik[0] = True
    atexit.register(bitir)  # spss modulunun kendi kapanisindan once calisir (atexit LIFO)
    return f

# -*- coding: utf-8 -*-
"""makale_denetle.py - araştırmacının makalesini (Word .docx ya da .md) projenin doğrulanmış tablolarına ve
kayıtlarına karşı mekanik olarak denetler. Editör (hakem) okumasının ilk adımıdır: metni değiştirmez, veri
dosyasına dokunmaz, hesap yapmaz; yalnızca makaledeki sayıları ve yöntem adlarını kayıtlarda arar ve
bölüme özgü dil kalıplarını listeler.

Bulgu sınıfları:
  KESIN  kayıtlarla karşılaştırmada kesin tespit: sayı doğrulanmış tabloların hiçbirinde yok (Bulgular, makale
         tabloları, Özet'in bulgular kısmı) ya da Yöntem'de bu projede kullanılmamış bir yöntem adı geçiyor.
  SOR    betiğin karar veremediği durum (yuvarlama, literatür sayısı, Özet/Sonuç-gövde uyumu, dil kalıbı,
         atıf düzeni, raporlanmamış analiz); araştırmacı ya da editör bakar. Çıkış kodunu etkilemez.

Bölüme göre denetim:
  Bulgular, makale tabloları  sayılar tablolara karşı sıkı (KESIN); "(Tablo N)" atfı varsa ve bulgular adımının
                              secim.json'u bulunursa, sayı atıf yapılan tablonun kaynağında aranır (yoksa SOR).
  Özet                        "Bulgular:" kısmı sıkı (KESIN); diğer kısımlar SOR. Ayrıca Bulgular'da olmayan sayı SOR.
  Sonuç                       tablolarda ya da Bulgular'da olmayan sayı SOR.
  Tartışma                    atıfsız cümlede tablolarda olmayan sayı SOR (literatür mü, kendi bulgunuz mu?).
  Giriş, Yöntem, Kaynaklar    sayı denetimi yok. Yöntem'de yöntem adları kayıtla karşılaştırılır (yontem_topla).
  Dil (yalnız Türkçe)         Bulgular: bulgular_yaz kuralları (sayıya ek hariç); Özet: neden-sonuç, eğilim, "fark yok",
                              NS / p=0, GA-test, olasılık yorumu, gündelik "anlamlı"; Tartışma ve Sonuç: aynısı,
                              gündelik "anlamlı" hariç, atıflı cümleler hariç. Hepsi SOR.

Kullanım: makale_denetle.py analiz/<ad> makale.docx [--plan plan.json] [--cikti KLASOR]
Çıktı:    <cikti>/makale.md (bölüm ve paragraf kimlikli metin), <cikti>/denetim.md (rapor);
          varsayılan klasör analiz/<ad>/_calisma/editor/<makale adı>/
Çıkış: 0 KESIN bulgu yok, 1 KESIN bulgu var (rapor yine yazılır), 2 girdi hatası (dosya, bölüm bulunamadı).
"""
import os, re, io, sys, glob, json, argparse, zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bulgular_yaz as BY  # noqa: E402
import yontem_topla as YT  # noqa: E402
from xlsx_oku import fold  # noqa: E402
from tablo_yorumla import etiketleri_yukle  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
q = lambda t: '{%s}%s' % (W, t)
BOLUM = {'baslik': ('Başlık ve yazarlar', 'X'), 'ozet': ('Özet', 'Ö'), 'giris': ('Giriş', 'G'), 'yontem': ('Yöntem', 'Y'),
         'bulgular': ('Bulgular', 'B'), 'tartisma': ('Tartışma', 'T'), 'sonuc': ('Sonuç', 'S'), 'kaynak': ('Kaynaklar', 'K'),
         'ek': ('Diğer (teşekkür, etik, çıkar çatışması)', 'E')}
SIRA = list(BOLUM)
ANA = ('giris', 'yontem', 'bulgular', 'tartisma', 'sonuc')


def _b(anahtar, dil, *adlar):
    return {a: (anahtar, dil) for a in adlar}


BASLIK = {}
BASLIK.update(_b('ozet', 'tr', 'oz', 'ozet', 'turkce ozet', 'yapilandirilmis ozet'))
BASLIK.update(_b('ozet', 'en', 'abstract', 'summary', 'structured abstract'))
BASLIK.update(_b('amac', 'tr', 'amac', 'amac ve kapsam'))
BASLIK.update(_b('amac', 'en', 'objective', 'objectives', 'aim', 'aims', 'purpose'))
BASLIK.update(_b('giris', 'tr', 'giris', 'giris ve amac'))
BASLIK.update(_b('giris', 'en', 'introduction', 'background'))
BASLIK.update(_b('yontem', 'tr', 'gerec ve yontem', 'gerec ve yontemler', 'gerecler ve yontemler', 'gerec-yontem',
                 'materyal ve metot', 'materyal ve metod', 'materyal ve yontem', 'yontem', 'yontemler',
                 'hastalar ve yontem', 'hastalar ve yontemler', 'yontem ve gerecler'))
BASLIK.update(_b('yontem', 'en', 'method', 'methods', 'materials and methods', 'patients and methods', 'subjects and methods'))
BASLIK.update(_b('bulgular', 'tr', 'bulgular'))
BASLIK.update(_b('bulgular', 'en', 'results'))
BASLIK.update(_b('tartisma', 'tr', 'tartisma'))
BASLIK.update(_b('tartisma', 'en', 'discussion'))
BASLIK.update(_b('sonuc', 'tr', 'sonuc', 'sonuclar', 'sonuc ve oneriler'))
BASLIK.update(_b('sonuc', 'en', 'conclusion', 'conclusions'))
BASLIK.update(_b('kaynak', 'tr', 'kaynaklar', 'kaynakca'))
BASLIK.update(_b('kaynak', 'en', 'references', 'bibliography'))
BASLIK.update(_b('ek', 'tr', 'tesekkur', 'cikar catismasi', 'finansman', 'finansal destek', 'etik kurul onayi', 'yazar katkilari'))
BASLIK.update(_b('ek', 'en', 'acknowledgement', 'acknowledgements', 'acknowledgment', 'acknowledgments', 'conflict of interest',
                 'conflicts of interest', 'funding', 'author contributions'))
OZET_ETIKET = re.compile(r"(?:^|(?<=[.!?])\s+)(amaç|amac|giriş|giris|gereç ve yöntem(?:ler)?|materyal ve metot|yöntem(?:ler)?|"
                         r"bulgular|sonuç(?:lar)?|objectives?|aims?|purpose|background|materials and methods|methods?|"
                         r"results|conclusions?)\s*:", re.I)
OZET_ALT = {'amac': 'amac', 'giris': 'amac', 'objective': 'amac', 'objectives': 'amac', 'aim': 'amac', 'aims': 'amac',
            'purpose': 'amac', 'background': 'amac', 'bulgular': 'bulgular', 'results': 'bulgular', 'sonuc': 'sonuc',
            'sonuclar': 'sonuc', 'conclusion': 'sonuc', 'conclusions': 'sonuc'}
SAYI_RX = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(?!\w)")
ATIF_RX = re.compile(r"\[[^\]]*\d[^\]]*\]|\(\s*\d+(?:\s*[-–,;]\s*\d+)*\s*\)|\bve ark\.|\bet al\.|\(\s*[A-ZÇĞİÖŞÜ][^()]*\b(?:19|20)\d\d[a-z]?\s*\)")
YIL_BAG = re.compile(r"yıl|yil|year|ocak|şubat|subat|mart|nisan|mayıs|mayis|haziran|temmuz|ağustos|agustos|eylül|eylul|ekim|"
                     r"kasım|kasim|aralık|aralik|january|february|march|april|june|july|august|september|october|november|"
                     r"december|ark\.|et al|tarih|between|arasında|arasinda|dönem|donem|period|since|itibaren", re.I)
TS_RX = re.compile(r"(?i)\b(tablo|table|şekil|sekil|figure|fig\.)(?:lar|ler|s)?\s*(\d+[a-z]?(?:\s*(?:,|ve|and|-|–)\s*\d+[a-z]?)*)")
BASLIK_RX = re.compile(r"(?i)^\s*(tablo|table|şekil|sekil|figure|fig\.)\s*(\d+)\s*[.:]")
P_ESIK = re.compile(r"(?i)\bp\s*[<>≤≥]\s*0[.,](?:05|01)\b")


def dur(m):
    print('HATA: ' + m)
    sys.exit(2)


# ---------------------------------------------------------------- okuma
def docx_oku(yol):
    try:
        with zipfile.ZipFile(yol) as z:
            kok = ET.fromstring(z.read('word/document.xml'))
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as e:
        dur('Word dosyası okunamadı (%s): %s' % (type(e).__name__, yol))

    def ptxt(p):
        out = []
        for r in p.iter(q('r')):
            rpr = r.find(q('rPr'))
            va = rpr.find(q('vertAlign')) if rpr is not None else None
            t = ''
            for el in r:
                if el.tag == q('t'):
                    t += el.text or ''
                elif el.tag in (q('tab'), q('br'), q('cr')):
                    t += ' '
            # üst simge rakamlar (Vancouver atıfı 3,4 / 5–7) köşeli parantez atıfına çevrilir; 1,2 sayı sanılmasın
            if va is not None and va.get(q('val')) == 'superscript' and re.search(r'\d', t) and re.fullmatch(r'[\d\s,;\-–]+', t):
                t = ' [' + t.strip() + ']'
            out.append(t)
        return re.sub(r'\s+', ' ', ''.join(out)).strip()

    bloklar = []
    for el in kok.find(q('body')):
        if el.tag == q('p'):
            bloklar.append(('p', ptxt(el)))
        elif el.tag == q('tbl'):
            bloklar.append(('t', [[' '.join(ptxt(p) for p in tc.iter(q('p'))).strip() for tc in tr.findall(q('tc'))]
                                  for tr in el.findall(q('tr'))]))
        elif el.tag == q('sdt'):
            bloklar += [('p', ptxt(p)) for p in el.iter(q('p'))]
    return bloklar


def md_oku(yol):
    bloklar, para, tablo = [], [], []

    def bitir():
        if para:
            bloklar.append(('p', re.sub(r'\*\*|__', '', ' '.join(para)).strip()))
            del para[:]
        if tablo:
            bloklar.append(('t', [list(r) for r in tablo]))
            del tablo[:]
    for s in io.open(yol, encoding='utf-8-sig').read().splitlines():
        st = s.strip()
        if st.startswith('|'):
            if para:
                bloklar.append(('p', re.sub(r'\*\*|__', '', ' '.join(para)).strip()))
                del para[:]
            if not re.fullmatch(r'[\s:|\-]+', st):
                tablo.append([c.replace('&nbsp;', ' ').strip() for c in st.strip('|').split('|')])
            continue
        if tablo:
            bitir()
        m = re.match(r'^#{1,6}\s+(.*)$', st)
        if m:
            bitir()
            bloklar.append(('p', re.sub(r'\*\*|__', '', m.group(1)).strip()))
        elif not st:
            bitir()
        else:
            para.append(st)
    bitir()
    return [b for b in bloklar if b[0] == 't' or b[1]]


def baslik_anahtari(metin):
    s = re.sub(r'^\s*(?:\d+(?:\.\d+)*|[IVX]+)[.)]?\s+', '', metin.strip()).strip().rstrip(':.').strip()
    if not s or len(s) > 60:
        return None
    return BASLIK.get(re.sub(r'\s+', ' ', fold(s)))


def bolumle(bloklar):
    """[(bölüm, alt, tip, içerik)] ve dil. Özetin alt başlıkları (Amaç, Yöntem, Bulgular, Sonuç ...) ayrı satırda
    olabilir: özetteyken gelen bir ana başlık, metinde daha sonra yeniden geçiyorsa özetin alt başlığı sayılır."""
    bas = {i: baslik_anahtari(b[1]) for i, b in enumerate(bloklar) if b[0] == 'p'}
    bas = {i: k for i, k in bas.items() if k}
    dil = Counter(k[1] for k in bas.values())
    out, bolum, alt = [], 'baslik', None
    for i, (tip, ic) in enumerate(bloklar):
        k = bas.get(i)
        if k:
            key = k[0]
            if key == 'ozet':
                bolum, alt = 'ozet', None
            elif bolum == 'ozet' and (key == 'amac' or (key in ANA and any(j > i and kk[0] == key for j, kk in bas.items()))):
                alt = OZET_ALT.get(key, key)
            elif key != 'amac':
                bolum, alt = key, None
            continue
        if tip == 'p' and bolum in ('baslik', 'ozet'):
            parcalar = list(OZET_ETIKET.finditer(ic))
            if parcalar and bolum == 'baslik' and parcalar[0].start(1) == 0:
                bolum = 'ozet'  # başlıksız yapılandırılmış özet
            if bolum == 'ozet' and parcalar:
                bas_ = ic[:parcalar[0].start(1)].strip()
                if bas_:
                    out.append(('ozet', alt, 'p', bas_))
                for n, m in enumerate(parcalar):
                    son = parcalar[n + 1].start(1) if n + 1 < len(parcalar) else len(ic)
                    et = re.sub(r'\s+', ' ', fold(m.group(1)))
                    alt = OZET_ALT.get(et, 'yontem' if ('yontem' in et or 'method' in et or 'metot' in et) else et)
                    out.append(('ozet', alt, 'p', ic[m.start(1):son].strip()))
                continue
        out.append((bolum, alt, tip, ic))
    return out, ('en' if dil['en'] > dil['tr'] else 'tr')


# ---------------------------------------------------------------- sayılar
def cumleler(metin):
    return [c for c in re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ(\[])", metin) if c.strip()]


def sayilar(metin, bolum, dil):
    s = metin.replace(' ', ' ')
    s = re.sub(r"\[[^\]]*\d[^\]]*\]", ' ', s)
    if bolum in ('giris', 'yontem', 'tartisma'):
        s = re.sub(r"\(\s*\d+(?:\s*[-–,;]\s*\d+)*\s*\)", ' ', s)
    s = TS_RX.sub(' ', s)
    s = BY.virgul_nokta(s) if dil == 'tr' else re.sub(r"(?<=\d),(?=\d{3}\b)", '', s)
    out = []
    for m in SAYI_RX.finditer(s):
        x = m.group(1)
        if re.fullmatch(r"(?:19|20)\d\d", x):
            if (YIL_BAG.search(s[max(0, m.start() - 30):m.end() + 30]) or re.search(r"(?:19|20)\d\d\s*[-–/]\s*$", s[:m.start()])
                    or re.match(r"^\s*[-–/]\s*(?:19|20)\d\d", s[m.end():])):
                continue
        if m.start() >= 2 and re.match(r"[^\W\d_]-$", s[m.start() - 2:m.start()]):
            continue  # IL-6, COVID-19
        out.append(x)
    return out


def ondalik(x):
    return len(x.split('.')[1]) if '.' in x else 0


def var_mi(x, kume):
    return x in kume or Decimal(x) in kume


def yuvarlama(x, kaynak):
    """x'e yuvarlanabilen kaynak sayılar (en yakını önce, en çok 3) metin olarak; yoksa ''."""
    dx = ondalik(x)
    hedef = Decimal(x)
    adim = Decimal(1).scaleb(-dx)
    aday = [t for t in kaynak if ondalik(t) > dx and Decimal(t).quantize(adim, rounding=ROUND_HALF_UP) == hedef]
    return ' ya da '.join(sorted(aday, key=lambda t: (abs(Decimal(t) - hedef), t))[:3])


def kume(sayilar_):
    k = set(sayilar_)
    k |= {Decimal(x) for x in sayilar_}
    return k


# ---------------------------------------------------------------- denetim
class Rapor:
    def __init__(self):
        self.b = []

    def ekle(self, sinif, yer, mesaj, alinti=''):
        a = re.sub(r'\s+', ' ', alinti).strip()
        if len(a) > 220:
            a = a[:217] + '…'
        anahtar = (sinif, yer, mesaj, a)
        if anahtar not in self.b:
            self.b.append(anahtar)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('proje')
    ap.add_argument('makale')
    ap.add_argument('--plan')
    ap.add_argument('--cikti')
    a = ap.parse_args()
    P_ = os.path.abspath(a.proje)
    C = os.path.join(P_, '_calisma')
    if not os.path.isdir(C):
        dur('_calisma klasörü yok: %s' % C)
    if not os.path.isfile(a.makale):
        dur('makale dosyası yok: %s' % a.makale)
    uz = os.path.splitext(a.makale)[1].lower()
    if uz == '.docx':
        bloklar = docx_oku(a.makale)
    elif uz in ('.md', '.txt'):
        bloklar = md_oku(a.makale)
    else:
        dur('makale .docx ya da .md olmalı (Word\'de "Farklı kaydet > Word Belgesi (.docx)"): %s' % a.makale)
    parcalar, dil = bolumle(bloklar)
    bulunan = [k for k in SIRA if any(p[0] == k for p in parcalar)]
    if 'bulgular' not in bulunan:
        bas = [b[1] for b in bloklar if b[0] == 'p' and len(b[1]) <= 60][:15]
        dur('makalede "Bulgular" / "Results" başlığı bulunamadı; bölüm başlıkları ayrı bir satırda olmalı. '
            'Kısa satırlar: ' + ' | '.join(bas))

    # kaynak tablolar
    plan = a.plan or os.path.join(C, 'kontrol', 'plan.json')
    et = etiketleri_yukle(plan) if os.path.isfile(plan) else {}
    kaynaklar = []
    for tur in BY.TURLER:
        for f in sorted(glob.glob(os.path.join(C, tur, '*', 'tanimlayici.md' if tur == 'tanimlayici' else 'tablo.md'))):
            metin = io.open(f, encoding='utf-8').read().replace('&nbsp;', ' ')
            satir = '\n'.join(s for s in metin.splitlines() if s.startswith('|'))
            bas = next((s.strip('# *') for s in metin.splitlines() if s.startswith(('**Tablo', 'Tablo', '#'))), '')
            kaynaklar.append(dict(ad='%s/%s' % (tur, os.path.basename(os.path.dirname(f))), metin=metin,
                                  sayi=BY.SAYI.findall(metin), satir_sayi=BY.SAYI.findall(satir), baslik=bas))
    if not kaynaklar:
        dur('_calisma altında doğrulanmış analiz tablosu yok; makale ancak eklentiyle yapılmış analizlere karşı denetlenebilir')
    tum = [x for k in kaynaklar for x in k['sayi']] + [x for v in et.values() for x in BY.SAYI.findall(v)] + sorted(BY.IZINLI)
    KAY = kume(tum)
    KAY_LISTE = sorted(set(tum))
    tablo_kaynak = {}
    sj = os.path.join(C, 'bulgular', 'secim.json')
    if os.path.isfile(sj):
        try:
            s_ = json.load(io.open(sj, encoding='utf-8'))
            adlar = {k['ad']: k for k in kaynaklar}
            for sec, nolar in s_.get('tablolar', {}).items():
                for n in nolar:
                    if sec in adlar:
                        tablo_kaynak[str(n)] = sec
        except (ValueError, KeyError, TypeError):
            tablo_kaynak = {}
    birlesik = '\n'.join(k['metin'] for k in kaynaklar)
    mk = BY.maske_kelimeleri(birlesik, et)

    # paragraf kimlikleri
    sayac, tsay, P = Counter(), 0, []
    for bolum, alt, tip, ic in parcalar:
        if tip == 't':
            tsay += 1
            P.append(dict(id='Tab%d' % tsay, bolum=bolum, alt=alt, tip='t', ic=ic))
        else:
            sayac[bolum] += 1
            P.append(dict(id='%s%d' % (BOLUM[bolum][1], sayac[bolum]), bolum=bolum, alt=alt, tip='p', ic=ic))
    R = Rapor()

    # 1. sayılar
    govde = []
    for p in P:
        if p['bolum'] == 'bulgular' or p['tip'] == 't':
            metinler = [p['ic']] if p['tip'] == 'p' else [c for r in p['ic'] for c in r]
            for m in metinler:
                govde += sayilar(m, 'bulgular', dil)
    GOVDE = kume(govde)
    makale_sayilari = set(govde)
    for p in P:
        b = p['bolum']
        if p['tip'] == 't':
            for ri, r in enumerate(p['ic'], 1):
                for c in r:
                    for x in sayilar(c, 'bulgular', dil):
                        if not var_mi(x, KAY):
                            t = yuvarlama(x, KAY_LISTE)
                            if t:
                                R.ekle('SOR', p['id'], 'makale tablosunda %s: doğrulanmış tabloda %s; yuvarlanmış olabilir, tabloyla aynı basamak kullanılmalı' % (x, t), '%d. satır: %s' % (ri, c))
                            else:
                                R.ekle('KESIN', p['id'], 'makale tablosundaki %s doğrulanmış tabloların hiçbirinde yok' % x, '%d. satır: %s' % (ri, c))
            continue
        if b not in ('bulgular', 'ozet', 'sonuc', 'tartisma'):
            continue
        atiflar = [n for g in re.findall(r"(?i)\b(?:tablo|table)(?:lar|ler|s)?\s*(\d+(?:\s*(?:,|ve|and)\s*\d+)*)", p['ic'])
                   for n in re.findall(r'\d+', g)]
        atiflar = list(dict.fromkeys(atiflar))
        dar = None
        if b == 'bulgular' and atiflar and all(n in tablo_kaynak for n in atiflar):
            secilen = {tablo_kaynak[n] for n in atiflar}
            dar = kume([x for k in kaynaklar if k['ad'] in secilen for x in k['sayi']] + sorted(BY.IZINLI))
        for c in cumleler(p['ic']):
            atifli = bool(ATIF_RX.search(c))
            for x in sayilar(c, b, dil):
                bulundu = var_mi(x, KAY)
                if b == 'tartisma':
                    if not bulundu and not atifli and not yuvarlama(x, KAY_LISTE):
                        R.ekle('SOR', p['id'], 'Tartışmada %s doğrulanmış tablolarda yok ve cümlede atıf yok: literatürden alındıysa kaynak gösterilmeli, '
                               'kendi bulgunuzsa tabloyla uyuşmalı' % x, c)
                    continue
                if not bulundu:
                    t = yuvarlama(x, KAY_LISTE)
                    if t:
                        R.ekle('SOR', p['id'], '%s doğrulanmış tabloda %s; yuvarlanmış olabilir (tablo ile metin aynı basamakta olmalı)' % (x, t), c)
                    elif b == 'bulgular' or (b == 'ozet' and p['alt'] == 'bulgular'):
                        R.ekle('KESIN', p['id'], '%s doğrulanmış tabloların hiçbirinde yok%s' % (
                            x, '' if b == 'bulgular' else " (Özet'in Bulgular kısmı)"), c)
                    else:
                        R.ekle('SOR', p['id'], '%s doğrulanmış tablolarda yok (%s): dahil etme ölçütü gibi bir tasarım sayısı değilse kaynağı doğrulanmalı'
                               % (x, BOLUM[b][0]), c)
                    continue
                if dar is not None and not var_mi(x, dar):
                    R.ekle('SOR', p['id'], '%s atıf yapılan tablonun (Tablo %s; bulgular adımındaki numaralandırma) kaynağında yok, başka bir analizin tablosunda var: '
                           'atıf ya da sayı doğru mu?' % (x, ', '.join(atiflar)), c)
                if b in ('ozet', 'sonuc') and p['alt'] not in ('amac', 'yontem') and GOVDE and not var_mi(x, GOVDE) \
                        and ('.' in x or int(x) > 10):
                    R.ekle('SOR', p['id'], '%s %s bölümünde var, Bulgular bölümünde ve makale tablolarında yok (özet ve sonuç gövdedeki sonuçları yansıtmalı) [ICMJE]'
                           % (x, BOLUM[b][0]), c)
            if dil == 'tr' and b in ('bulgular', 'ozet') and P_ESIK.search(c):
                R.ekle('SOR', p['id'], 'kesin p değeri yerine eşik verilmiş (ör. p<0,05); kesin p yazılmalı, çok küçükse p<0,001 [ASSEL 4.1]', c)

    # 2. dil (yalnız Türkçe)
    neden = [n for _, n in BY.YASAK]
    temel = set(neden[:6])
    izin = {'bulgular': temel | {neden[6], neden[7]}, 'ozet': temel, 'tartisma': temel, 'sonuc': temel}
    anlamli_bolum = ('bulgular', 'ozet')
    if dil == 'tr':
        for p in P:
            b = p['bolum']
            if p['tip'] != 'p' or b not in izin:
                continue
            for c in cumleler(p['ic']):
                if b == 'tartisma' and ATIF_RX.search(c):
                    continue
                for ifade, n in BY.dil_denetimi(BY.maskele(c, mk)):
                    if n in izin[b] or (b in anlamli_bolum and n.startswith('"anlamlı"')):
                        R.ekle('SOR', p['id'], 'dil: "%s" -> %s' % (ifade.strip(), n), c)

    # 3. yöntem adları
    A = YT.analizler(C)
    izinli = set().union(*[x['izin'] for x in A]) if A else set()
    kullanilan = YT.bul(' '.join(t for x in A for t in x['testler']))
    ytext = ' '.join(p['ic'] for p in P if p['bolum'] == 'yontem' and p['tip'] == 'p')
    if ytext:
        gecen = YT.bul(ytext)
        for k in gecen:
            if k not in izinli:
                yer = next((p['id'] for p in P if p['bolum'] == 'yontem' and p['tip'] == 'p' and k in YT.bul(p['ic'])), 'Yöntem')
                R.ekle('KESIN', yer, "Yöntem'de bu projede kullanılmamış (ya da eklentide olmayan) yöntem: %s" % YT.AD[k])
        for k in kullanilan:
            if k not in gecen:
                R.ekle('SOR', 'Yöntem', "kayıtta kullanılan test Yöntem'de anlatılmamış: %s [ICMJE d.iii]" % YT.AD[k])
    else:
        R.ekle('SOR', '-', "Yöntem bölümü bulunamadı; yöntem adları kayıtla karşılaştırılamadı")

    # 4. raporlanmamış analizler
    for k in kaynaklar:
        # yalnız bu analize özgü ondalıklı sayılar (başka tablolarda da geçen p=0.001 gibi değerler ayırt edici değil)
        diger = {x for j in kaynaklar if j is not k for x in j['satir_sayi']}
        ozgun = {x for x in k['satir_sayi'] if '.' in x and x not in BY.IZINLI and x not in diger and x != '0.001'}
        if ozgun and not (ozgun & makale_sayilari):
            R.ekle('SOR', '-', 'bu analizin tablosundaki sonuçların hiçbiri Bulgular\'da ya da makale tablolarında geçmiyor: %s%s. '
                   'Bilerek dışarıda bırakıldıysa gerekçesi yazılmalı; hipotez planındaysa raporlanmalı' % (k['ad'], (' (%s)' % k['baslik']) if k['baslik'] else ''))

    # 5. tablo / şekil atıf düzeni
    notlar = []
    for tur, adlar in (('Tablo', ('tablo', 'table')), ('Şekil', ('şekil', 'sekil', 'figure', 'fig.'))):
        bas_no, atif_no = set(), set()
        for p in P:
            if p['tip'] != 'p' or p['bolum'] in ('kaynak',):
                continue
            mb = BASLIK_RX.match(p['ic'])
            if mb and mb.group(1).lower() in adlar:
                bas_no.add(mb.group(2))
                continue
            for m in TS_RX.finditer(p['ic']):
                if m.group(1).lower() in adlar:
                    g = m.group(2)
                    for r1, r2 in re.findall(r"(\d+)\s*[-–]\s*(\d+)", g):
                        atif_no.update(str(i) for i in range(int(r1), int(r2) + 1))
                    atif_no.update(re.findall(r"\d+", g))
        if not bas_no:
            if atif_no:
                notlar.append('%s başlıkları ("%s 1. ...") makalede bulunamadı (ayrı dosyada olabilir); %s atıf düzeni denetlenmedi.' % (tur, tur, tur.lower()))
            continue
        for n in sorted(atif_no - bas_no, key=int):
            R.ekle('SOR', '-', '%s %s metinde atıf alıyor ama makalede başlığı yok' % (tur, n))
        for n in sorted(bas_no - atif_no, key=int):
            R.ekle('SOR', '-', '%s %s makalede var ama metinde atıf almıyor [ICMJE h]' % (tur, n))

    # ---------------------------------------------------------------- yazım
    ad = re.sub(r'[^a-z0-9]+', '_', fold(os.path.splitext(os.path.basename(a.makale))[0])).strip('_') or 'makale'
    out = os.path.abspath(a.cikti) if a.cikti else os.path.join(C, 'editor', ad)
    os.makedirs(out, exist_ok=True)
    m = ['# Makale metni (editör okuması için; makale_denetle.py çıkardı, değiştirilmedi)', '',
         'Kaynak: %s' % os.path.abspath(a.makale), 'Dil: %s' % ('İngilizce' if dil == 'en' else 'Türkçe'), '']
    onceki = None
    for p in P:
        if p['bolum'] != onceki:
            m += ['## ' + BOLUM[p['bolum']][0], '']
            onceki = p['bolum']
        alt = ' (%s)' % p['alt'] if p['bolum'] == 'ozet' and p['alt'] else ''
        if p['tip'] == 't':
            m.append('[%s]%s' % (p['id'], alt))
            for i, r in enumerate(p['ic']):
                m.append('| ' + ' | '.join(c.replace('|', '/') for c in r) + ' |')
                if i == 0:
                    m.append('|' + '---|' * len(r))
            m.append('')
        else:
            m += ['[%s]%s %s' % (p['id'], alt, p['ic']), '']
    io.open(os.path.join(out, 'makale.md'), 'w', encoding='utf-8').write('\n'.join(m))

    kesin = [x for x in R.b if x[0] == 'KESIN']
    sor = [x for x in R.b if x[0] == 'SOR']
    onek = {v[1]: k for k, v in BOLUM.items()}

    def sira(x):
        y = x[1]
        if y.startswith('Tab'):
            return (SIRA.index('bulgular') + 0.5, int(y[3:]))
        m_ = re.match(r'^(\D+)(\d+)$', y)
        if m_ and m_.group(1) in onek:
            return (SIRA.index(onek[m_.group(1)]), int(m_.group(2)))
        return (99, 0)
    r = ['# Makale denetimi (betik: makale_denetle.py)', '',
         'Makale: %s' % os.path.abspath(a.makale), 'Dil: %s' % ('İngilizce' if dil == 'en' else 'Türkçe'),
         'Bölümler: ' + ', '.join('%s %d paragraf' % (BOLUM[k][0], sum(1 for p in P if p['bolum'] == k and p['tip'] == 'p')) for k in bulunan)
         + '; makale tablosu: %d' % tsay,
         'Kaynak: %d doğrulanmış analiz tablosu (%s)' % (len(kaynaklar), ', '.join(k['ad'] for k in kaynaklar)), '',
         'Bu rapor yalnızca mekanik karşılaştırmadır. Bulgu çıkmaması makalenin doğru olduğu anlamına gelmez; aşağıdaki '
         '"Denetlenmeyenler" bölümüne bakın.', '',
         '## KESİN (kayıtlarla karşılaştırma: %d)' % len(kesin), '']
    r += ['- [%s] %s%s' % (y, ms, ('\n  > %s' % al) if al else '') for _, y, ms, al in sorted(kesin, key=sira)] or ['Yok.']
    r += ['', '## SOR (betik karar veremedi; araştırmacı ya da editör bakmalı: %d)' % len(sor), '']
    r += ['- [%s] %s%s' % (y, ms, ('\n  > %s' % al) if al else '') for _, y, ms, al in sorted(sor, key=sira)] or ['Yok.']
    den = ["Giriş ve Yöntem bölümlerindeki sayılar (literatür, dahil etme ölçütleri, tarihler) tablolarla karşılaştırılmadı.",
           "Atıflı cümlelerdeki sayılar ve kaynakların doğruluğu denetlenmedi; literatür değerleri doğrulanamaz.",
           "Sayının doğru bağlamda kullanıldığı (ör. doğru grubun, doğru değişkenin değeri mi) denetlenmez; yalnız sayının "
           "kayıtlarda bulunup bulunmadığı denetlenir. Kaynak tüm analiz tablolarının birleşimidir.",
           "Türetilmiş sayılar (fark, oran, yüzde değişim) tablolarda olmadığı için KESİN listesine düşer; doğrulanamazlar.",
           "Tarih bağlamındaki yıllar (1900–2100) ve harfe bitişik sayılar (IL-6, COVID-19, HbA1c) atlandı.",
           "Klinik yorumun, çalışma tasarımının ve sonuçların klinik önemi bu betiğin konusu değildir (editör okuması)."]
    if tablo_kaynak:
        den.append("Bulgular paragraflarındaki \"(Tablo N)\" atıfları bulgular adımının numaralandırmasına (secim.json) göre ilgili tabloya daraltıldı; "
                   "makaledeki numaralandırma farklıysa bu uyarılar geçersizdir.")
    if dil == 'en':
        den.insert(0, 'DİL DENETİMİ YAPILMADI: makale İngilizce; dil kuralları yalnız Türkçe metin için tanımlı.')
    eksik = [BOLUM[k][0] for k in ('ozet', 'giris', 'yontem', 'tartisma', 'sonuc') if k not in bulunan]
    if eksik:
        den.append('Bulunamayan bölümler (başlık tanınmadı ya da yok): ' + ', '.join(eksik) + '.')
    den += notlar
    r += ['', '## Denetlenmeyenler', ''] + ['- ' + d for d in den] + ['']
    io.open(os.path.join(out, 'denetim.md'), 'w', encoding='utf-8').write('\n'.join(r))

    print('Makale: %s (dil: %s)' % (os.path.basename(a.makale), 'İngilizce' if dil == 'en' else 'Türkçe'))
    print('Bölümler: ' + ', '.join(BOLUM[k][0] for k in bulunan) + '; makale tablosu: %d' % tsay)
    if dil == 'en':
        print('UYARI: dil denetimi yapılmadı (İngilizce metin)')
    print('KESIN: %d, SOR: %d' % (len(kesin), len(sor)))
    print('Rapor: ' + os.path.join(out, 'denetim.md'))
    print('Metin: ' + os.path.join(out, 'makale.md'))
    sys.exit(1 if kesin else 0)


if __name__ == '__main__':
    main()

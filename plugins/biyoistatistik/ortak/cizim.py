# -*- coding: utf-8 -*-
"""cizim.py - makale sekilleri icin kucuk, bagimsiz cizim motoru (yalnizca standart kutuphane).

Bir Sekil, punto (pt, 1/72 inc) cinsinden bir oge listesidir. Ayni liste uc bicime yazilir:
  - SVG  (vektor; Python'da yazilir)
  - PNG ve TIFF (600 dpi; Windows'ta hazir gelen System.Drawing ile cizim.ps1 cizer, kurulum gerekmez)
  - Word (.docx): baslik + PNG + sekil aciklamasi
Sayilar burada hesaplanmaz; cagiran betik dogrulanmis degerleri verir. Eksen sayilarinin ondalik
ayraci 'virgul' ya da 'nokta' secilir (tablo_hazirla ile ayni varsayilan: virgul).
"""
import io, json, os, re, subprocess, struct, zipfile, zlib
from xml.sax.saxutils import escape

MM = 72 / 25.4  # 1 mm kac punto
YAZI = 'Arial'
# Okabe-Ito renk korlugu dostu palet; gri baskida da ayrilsin diye her seride ayri cizgi deseni kullanilir
RENKLER = ['#000000', '#0072B2', '#D55E00', '#009E73', '#CC79A7', '#E69F00', '#56B4E9']
GRILER = ['#000000', '#555555', '#888888', '#333333', '#AAAAAA', '#666666', '#999999']
DESENLER = [None, [4, 2], [1.2, 1.6], [6, 2, 1.2, 2], [2.5, 2.5], [8, 3], [1.2, 1.2, 4, 1.2]]

# Arial (Helvetica ile ayni) karakter genislikleri, 1000 birim/em; yalniz yerlesim tahmini icindir,
# hizalamayi cizici (SVG text-anchor, GDI StringFormat) kendisi yapar.
_GEN = dict(zip(' !"#$%&\'()*+,-./0123456789:;<=>?@', [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278]
               + [556] * 10 + [278, 278, 584, 584, 584, 556, 1015]))
_GEN.update(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', [667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611]))
_GEN.update(zip('abcdefghijklmnopqrstuvwxyz', [556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500]))
_GEN.update({'[': 278, ']': 278, '_': 556, '|': 260, '–': 556, '—': 1000, '−': 584, '≥': 549, '≤': 549, '±': 584, '·': 278, '×': 584,
             'ç': 500, 'ğ': 556, 'ı': 222, 'ö': 556, 'ş': 500, 'ü': 556, 'Ç': 722, 'Ğ': 778, 'İ': 278, 'Ö': 778, 'Ş': 667, 'Ü': 722,
             'χ': 556, '²': 333, 'α': 556, 'β': 556})


def metin_genisligi(s, boyut):
    return sum(_GEN.get(c, 556) for c in s) * boyut / 1000.0 * 1.06  # GDI tipografik genislik payi


def sayi(x, ondalik='virgul', basamak=None):
    """Eksen ve etiket sayisi: basamak verilmezse gereksiz sifirlar atilir."""
    if basamak is None:
        s = ('%.6f' % x).rstrip('0').rstrip('.')
    else:
        s = '%.*f' % (basamak, x)
    if s in ('-0', '-0.0', '-0.00', '-0.000'):
        s = s[1:]
    s = s.replace('-', '−')
    return s.replace('.', ',') if ondalik == 'virgul' else s


def guzel_adim(aralik, hedef=5):
    """aralik icin 'guzel' eksen adimi (1, 2, 2.5, 5 x 10^k)."""
    import math
    if aralik <= 0:
        return 1.0
    ham = aralik / hedef
    us = 10 ** math.floor(math.log10(ham))
    for c in (1, 2, 2.5, 5, 10):
        if ham <= c * us + 1e-12:
            return c * us
    return 10 * us


def eksen_araligi(alt, ust, hedef=5, sifirdan=False):
    """(baslangic, bitis, adim, isaretler)"""
    import math
    if sifirdan:
        alt = min(0.0, alt)
    if ust == alt:
        ust = alt + 1.0
    adim = guzel_adim(ust - alt, hedef)
    b = math.floor(alt / adim + 1e-9) * adim
    e = math.ceil(ust / adim - 1e-9) * adim
    isaret, x = [], b
    while x <= e + adim * 1e-6:
        isaret.append(round(x, 10))
        x += adim
    return b, e, adim, isaret


def basamak_sayisi(adim):
    for k in range(0, 6):
        if abs(adim * 10 ** k - round(adim * 10 ** k)) < 1e-9:
            return k
    return 6


class Sekil:
    def __init__(self, genislik_mm, yukseklik_mm, gri=False):
        self.w = genislik_mm * MM
        self.h = yukseklik_mm * MM
        self.oge = []
        self.gri = gri

    def renk(self, i):
        return (GRILER if self.gri else RENKLER)[i % len(RENKLER)]

    def desen(self, i):
        return DESENLER[i % len(DESENLER)]

    # -------- ogeler
    def cizgi(self, noktalar, kalinlik=0.75, renk='#000000', desen=None):
        self.oge.append({'t': 'cizgi', 'p': [[round(x, 3), round(y, 3)] for x, y in noktalar], 'w': kalinlik, 'r': renk, 'k': desen})

    def dikdortgen(self, x, y, gen, yuk, cizgi_renk='#000000', dolgu=None, kalinlik=0.75):
        self.oge.append({'t': 'dikdortgen', 'x': round(x, 3), 'y': round(y, 3), 'gen': round(gen, 3), 'yuk': round(yuk, 3),
                         'r': cizgi_renk, 'd': dolgu, 'w': kalinlik, 'k': None})

    def daire(self, x, y, r, cizgi_renk='#000000', dolgu=None, kalinlik=0.6):
        self.oge.append({'t': 'daire', 'x': round(x, 3), 'y': round(y, 3), 'yc': r, 'r': cizgi_renk, 'd': dolgu, 'w': kalinlik, 'k': None})

    def metin(self, x, y, s, boyut=8, yatay='s', dikey='m', aci=0, kalin=False, renk='#000000'):
        """yatay: s (sol) | m (orta) | e (sag); dikey: t (ust) | m (orta) | b (alt)"""
        self.oge.append({'t': 'metin', 'x': round(x, 3), 'y': round(y, 3), 's': s, 'b': boyut, 'h': yatay, 'v': dikey,
                         'a': aci, 'k': kalin, 'r': renk})

    # -------- yazicilar
    def svg(self):
        L = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<svg xmlns="http://www.w3.org/2000/svg" width="%.2fpt" height="%.2fpt" viewBox="0 0 %.2f %.2f" font-family="%s">'
             % (self.w, self.h, self.w, self.h, YAZI),
             '<rect x="0" y="0" width="%.2f" height="%.2f" fill="#FFFFFF"/>' % (self.w, self.h)]
        for o in self.oge:
            t = o['t']
            cz = lambda: ' stroke="%s" stroke-width="%s"%s' % (o['r'], o['w'], (' stroke-dasharray="%s"' % ','.join('%g' % d for d in o['k'])) if o.get('k') else '') if o['r'] else ' stroke="none"'
            if t == 'cizgi':
                L.append('<polyline points="%s" fill="none" stroke-linejoin="round"%s/>' % (' '.join('%g,%g' % tuple(p) for p in o['p']), cz()))
            elif t == 'dikdortgen':
                L.append('<rect x="%g" y="%g" width="%g" height="%g" fill="%s"%s/>' % (o['x'], o['y'], o['gen'], o['yuk'], o['d'] or 'none', cz()))
            elif t == 'daire':
                L.append('<circle cx="%g" cy="%g" r="%g" fill="%s"%s/>' % (o['x'], o['y'], o['yc'], o['d'] or 'none', cz()))
            elif t == 'metin':
                anc = {'s': 'start', 'm': 'middle', 'e': 'end'}[o['h']]
                bl = {'t': 'hanging', 'm': 'central', 'b': 'alphabetic'}[o['v']]
                tr = ' transform="rotate(%g %g %g)"' % (o['a'], o['x'], o['y']) if o['a'] else ''
                L.append('<text x="%g" y="%g" font-size="%g" text-anchor="%s" dominant-baseline="%s" fill="%s"%s%s>%s</text>'
                         % (o['x'], o['y'], o['b'], anc, bl, o['r'], ' font-weight="bold"' if o['k'] else '', tr, escape(o['s'])))
        L.append('</svg>')
        return '\n'.join(L)

    def yaz(self, klasor, ad, dpi=600, tif=True):
        """ad.svg, ad.png (ve ad.tif) yazar. Donus: {'svg','png','tif'} yollar; PNG cizilemezse 'hata'."""
        os.makedirs(klasor, exist_ok=True)
        yol = {'svg': os.path.join(klasor, ad + '.svg')}
        io.open(yol['svg'], 'w', encoding='utf-8').write(self.svg())
        png, tf = os.path.join(klasor, ad + '.png'), os.path.join(klasor, ad + '.tif')
        for f in (png, tf):
            if os.path.exists(f):
                os.remove(f)
        js = os.path.join(klasor, '_' + ad + '_oge.json')
        json.dump({'w': self.w, 'h': self.h, 'dpi': dpi, 'yazi': YAZI, 'png': png, 'tif': tf if tif else None, 'oge': self.oge},
                  io.open(js, 'w', encoding='utf-8'), ensure_ascii=False)
        ps = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cizim.ps1')
        try:
            r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', ps, js],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
            cikti = (r.stdout or b'').decode('utf-8', 'replace') + (r.stderr or b'').decode('utf-8', 'replace')
        except Exception as e:  # powershell yok ya da calismadi
            cikti = str(e)
        if os.path.isfile(png):
            yol['png'] = png
            if tif and os.path.isfile(tf):
                yol['tif'] = tf
            os.remove(js)
        else:
            yol['hata'] = 'PNG cizilemedi (PowerShell/System.Drawing): ' + cikti.strip()[:500]
        return yol


def png_boyut(yol):
    with open(yol, 'rb') as f:
        b = f.read(33)
    if b[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('PNG degil: ' + yol)
    w, h = struct.unpack('>II', b[16:24])
    return w, h


# ---------------------------------------------------------------- Word (.docx)
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def _par(parcalar, sonra=120, orta=False):
    """parcalar: [(metin, kalin, italik)]"""
    ppr = '<w:pPr>%s<w:spacing w:before="0" w:after="%d"/></w:pPr>' % ('<w:jc w:val="center"/>' if orta else '', sonra)
    runs = ''.join('<w:r><w:rPr>%s%s</w:rPr><w:t xml:space="preserve">%s</w:t></w:r>'
                   % ('<w:b/>' if k else '', '<w:i/>' if i else '', escape(m)) for m, k, i in parcalar if m)
    return '<w:p>%s%s</w:p>' % (ppr, runs)


def sekil_docx(yol, png, etiket, baslik, aciklama, genislik_mm, ondalik='virgul'):
    """Word dosyasi: 'Sekil N.' (kalin) + baslik, gorsel (genislik_mm), aciklama paragraflari.
    aciklama: str listesi. Dosya geri okunur; metin beklenenle ayni degilse ValueError."""
    pw, ph = png_boyut(png)
    cx = int(genislik_mm * 36000)  # EMU
    cy = int(cx * ph / float(pw))
    resim = ('<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="0" w:after="120"/></w:pPr><w:r><w:drawing>'
             '<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="%d" cy="%d"/><wp:docPr id="1" name="Sekil"/>'
             '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
             '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
             '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
             '<pic:nvPicPr><pic:cNvPr id="1" name="sekil.png"/><pic:cNvPicPr/></pic:nvPicPr>'
             '<pic:blipFill><a:blip r:embed="rId2"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
             '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
             '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>' % (cx, cy, cx, cy))
    govde = [_par([(etiket + ' ', True, False), (baslik, False, False)]), resim]
    govde += [_par([(a, False, False)], sonra=60) for a in aciklama]
    sect = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1417" w:right="1417" w:bottom="1417" w:left="1417" '
            'w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>')
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="%s" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
           'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"><w:body>%s%s</w:body></w:document>'
           % (W, ''.join(govde), sect))
    stiller = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<w:styles xmlns:w="%s"><w:docDefaults><w:rPrDefault><w:rPr>'
               '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
               '<w:sz w:val="20"/><w:szCs w:val="20"/><w:lang w:val="tr-TR"/></w:rPr></w:rPrDefault>'
               '<w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
               '</w:docDefaults></w:styles>' % W)
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
          '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
    drels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
             '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/sekil.png"/>'
             '</Relationships>')
    with zipfile.ZipFile(yol, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ct)
        z.writestr('_rels/.rels', rels)
        z.writestr('word/_rels/document.xml.rels', drels)
        z.writestr('word/document.xml', doc)
        z.writestr('word/styles.xml', stiller)
        z.write(png, 'word/media/sekil.png')
    # geri okuma: metin ve gorsel birebir mi
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(yol) as z:
        kok = ET.fromstring(z.read('word/document.xml'))
        gomulu = z.read('word/media/sekil.png')
    q = lambda t: '{%s}%s' % (W, t)
    pler = [''.join(x.text or '' for x in p.iter(q('t'))) for p in kok.iter(q('p'))]
    bekle = [etiket + ' ' + baslik, ''] + list(aciklama)
    if pler != bekle or gomulu != open(png, 'rb').read():
        os.remove(yol)
        raise ValueError('Word geri okumasi uyusmadi')
    return yol


# ---------------------------------------------------------------- ortak eksen cizimi
class Eksen:
    """Dikdortgen cizim alani: veri koordinati -> sayfa koordinati."""

    def __init__(self, sekil, x0, y0, gen, yuk, xmin, xmax, ymin, ymax):
        self.s, self.x0, self.y0, self.gen, self.yuk = sekil, x0, y0, gen, yuk
        self.xmin, self.xmax, self.ymin, self.ymax = xmin, xmax, ymin, ymax

    def X(self, x):
        return self.x0 + (x - self.xmin) / float(self.xmax - self.xmin) * self.gen

    def Y(self, y):
        return self.y0 + self.yuk - (y - self.ymin) / float(self.ymax - self.ymin) * self.yuk

    def cerceve(self, kalinlik=0.75, tam=False):
        s = self
        if tam:
            s.s.dikdortgen(s.x0, s.y0, s.gen, s.yuk, kalinlik=kalinlik)
        else:  # yalniz sol ve alt eksen (dergilerde yaygin sade gorunum)
            s.s.cizgi([(s.x0, s.y0), (s.x0, s.y0 + s.yuk), (s.x0 + s.gen, s.y0 + s.yuk)], kalinlik)

    def x_isaret(self, degerler, etiketler, boyut=8, uzunluk=3):
        for v, e in zip(degerler, etiketler):
            x = self.X(v)
            self.s.cizgi([(x, self.y0 + self.yuk), (x, self.y0 + self.yuk + uzunluk)], 0.75)
            self.s.metin(x, self.y0 + self.yuk + uzunluk + 1.5, e, boyut, 'm', 't')

    def y_isaret(self, degerler, etiketler, boyut=8, uzunluk=3):
        for v, e in zip(degerler, etiketler):
            y = self.Y(v)
            self.s.cizgi([(self.x0 - uzunluk, y), (self.x0, y)], 0.75)
            self.s.metin(self.x0 - uzunluk - 1.5, y, e, boyut, 'e', 'm')

    def x_baslik(self, s, boyut=8.5, bosluk=18):
        self.s.metin(self.x0 + self.gen / 2, self.y0 + self.yuk + bosluk, s, boyut, 'm', 't')

    def y_baslik(self, s, boyut=8.5, bosluk=28):
        self.s.metin(self.x0 - bosluk, self.y0 + self.yuk / 2, s, boyut, 'm', 'm', aci=-90)

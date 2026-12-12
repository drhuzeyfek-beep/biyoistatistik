# -*- coding: utf-8 -*-
"""tablo_hazirla.py - markdown tablolari Turkce Word (.docx) ve Excel (.xlsx) dosyasina cevirir.

Sadece standart kutuphane. Sayilar hesaplanmaz/yuvarlanmaz; yalnizca bicim degisir:
  - ondalik nokta -> virgul (--ondalik virgul, varsayilan)
  - yuzde isareti one alinir: 32.7% -> %32,7
  - --plan verilirse ilk sutundaki / dipnottaki spss_ad -> orijinal baslik
Her cikti dosyasi geri okunup beklenen metinle birebir karsilastirilir.

Kullanim:
  python tablo_hazirla.py tablo.md [diger.md ...] --cikti KLASOR [--plan plan.json]
         [--ondalik virgul|nokta] [--ad tablo] [--baslik "Baslik 1" --baslik "Baslik 2"]
  python tablo_hazirla.py yorum.md --metin --cikti KLASOR [--ad yorum] [--tablo tablo.md --plan plan.json]
         (metin -> yalnizca docx; --tablo: kaynaktaki ilk tablo dipnotlariyla yorumun altina eklenir)
  Sekiller (yalnizca Word): --sekiller  tablonun klasorundeki tum sekil_*.png (sekil numarasi sirasiyla)
                            --sekil YOL.png  (tekrarlanabilir; or. kutu/<klasor>/sekil_kutu_crp.png)
         Her sekil tablolarin altina basligi ve aciklamasiyla (sekil.py'nin yazdigi <ad>.md) eklenir.
         Kaynak kaydindan (ayni klasordeki tablo.md ya da *.json) eski sekil eklenmez (cikis 2).

Cikis kodlari: 0 basarili, 1 dogrulama uyusmazligi (dosyalar silinir), 2 girdi hatasi.
"""
import argparse, html, io, json, os, re, sys, zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
S = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
NBSP = ' '
SUP = '⁰¹²³⁴⁵⁶⁷⁸⁹'
RE_SEP = re.compile(r'^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$')
RE_DEC = re.compile(r'(?<![0-9.,])(\d+)\.(\d+)(?![0-9]|\.[0-9])')
RE_PCT = re.compile(r'(?<![0-9.%])(\d+(?:\.\d+)?)%')
RE_COMMA_DIGIT = re.compile(r'\d,\d')
RE_NUM_SRC = re.compile(r'\d+(?:\.\d+)?')
RE_NUM_OUT = re.compile(r'\d+(?:[.,]\d+)?')
RE_FOOT = re.compile(r'^([' + SUP + r']+\s*)([A-Za-z_][A-Za-z0-9_]*)(:)')


def hata(msg, kod):
    sys.stderr.write('HATA: ' + msg + '\n')
    sys.exit(kod)


# ---------------------------------------------------------------- markdown
def temizle(s):
    s = s.replace('&nbsp;', NBSP)
    s = html.unescape(s)
    s = re.sub(r'\*\*(.+?)\*\*', r'\1', s)
    s = s.replace('`', '')
    return s


def hucreler(satir):
    t = satir.strip()
    if t.startswith('|'):
        t = t[1:]
    if t.endswith('|'):
        t = t[:-1]
    out = []
    for ham in t.split('|'):
        ham = ham.rstrip()
        if ham.startswith(' '):
            ham = ham[1:]
        ham2 = ham.replace('&nbsp;', NBSP)
        girinti = ham2.startswith(NBSP) or ham2.startswith(' ')
        out.append((temizle(ham).strip(' ' + NBSP), girinti))
    return out


def md_oku(yol):
    """Donus: tablolar = [{'baslik','ust','satirlar':[[(metin,girinti)]],'notlar':[str]}]"""
    with open(yol, encoding='utf-8-sig') as f:
        satirlar = f.read().splitlines()
    tablolar, bekleyen_baslik, onceki_notlar = [], None, []
    para = []
    i = 0

    def not_ekle(metin):
        if tablolar:
            tablolar[-1]['notlar'].append(metin)
        else:
            onceki_notlar.append(metin)

    def para_bitir():
        if para:
            not_ekle(temizle(' '.join(para)).strip())
            del para[:]

    while i < len(satirlar):
        s = satirlar[i]
        if s.strip().startswith('|') and i + 1 < len(satirlar) and RE_SEP.match(satirlar[i + 1]):
            para_bitir()
            ust = hucreler(s)
            i += 2
            govde = []
            while i < len(satirlar) and satirlar[i].strip().startswith('|'):
                h = hucreler(satirlar[i])
                if len(h) != len(ust):
                    hata('%s satir %d: hucre sayisi (%d) baslikla (%d) uyusmuyor' % (yol, i + 1, len(h), len(ust)), 2)
                govde.append(h)
                i += 1
            tablolar.append({'baslik': bekleyen_baslik, 'ust': [c for c, _ in ust], 'satirlar': govde, 'notlar': []})
            bekleyen_baslik = None
            continue
        if s.lstrip().startswith('>'):
            # '> ' ile baslayan arastirmaciya not yalnizca tablo.md'de kalir; Word/Excel'e aktarilmaz
            para_bitir()
            i += 1
            continue
        m = re.match(r'^\s*#{1,6}\s+(.*)$', s)
        if m:
            para_bitir()
            if bekleyen_baslik:
                not_ekle(bekleyen_baslik)
            bekleyen_baslik = temizle(m.group(1)).strip()
        elif not s.strip():
            para_bitir()
        elif re.match(r'^\s*[-*]\s+', s):
            para_bitir()
            not_ekle(temizle(re.sub(r'^\s*[-*]\s+', '', s)).strip())
        else:
            para.append(s.strip())
        i += 1
    para_bitir()
    if bekleyen_baslik:
        not_ekle(bekleyen_baslik)
    if tablolar and onceki_notlar:
        tablolar[0]['notlar'] = onceki_notlar + tablolar[0]['notlar']
    return tablolar


# ---------------------------------------------------------------- donusumler
def etiket_haritasi(plan_yolu):
    if not plan_yolu:
        return {}
    with open(plan_yolu, encoding='utf-8') as f:
        plan = json.load(f)
    return {d['spss_ad']: d['baslik'] for d in plan.get('degiskenler', []) if d.get('spss_ad')}


def etiketle(tablo, harita, eksik):
    for r in tablo['satirlar']:
        metin, gir = r[0]
        if not gir and harita:
            if metin in harita:
                r[0] = (harita[metin], gir)
            elif re.match(r'^[a-z_][a-z0-9_]*$', metin):
                eksik.add(metin)
    yeni = []
    for n in tablo['notlar']:
        m = RE_FOOT.match(n)
        if m and m.group(2) in harita:
            n = m.group(1) + harita[m.group(2)] + n[m.end(2):]
        yeni.append(n)
    tablo['notlar'] = yeni


def tr_bicim(s, ondalik):
    if ondalik != 'virgul':
        return s
    s = RE_PCT.sub(r'%\1', s)
    return RE_DEC.sub(r'\1,\2', s)


def iskelet(s):
    return re.sub(r'[0-9.,%]', '', s)


def sayilar(s, cikti):
    if cikti:
        return [x.replace(',', '.') for x in RE_NUM_OUT.findall(s)]
    return RE_NUM_SRC.findall(s)


def donusum_dogrula(once, sonra):
    if once == sonra:
        return True
    return iskelet(once) == iskelet(sonra) and sayilar(once, False) == sayilar(sonra, True)


# ---------------------------------------------------------------- docx
def w_par(metin, kalin=False, girinti=False, orta=False, boyut=None, sonra=None):
    ppr = ''
    if orta:
        ppr += '<w:jc w:val="center"/>'
    if girinti:
        ppr += '<w:ind w:left="284"/>'
    if sonra is not None:
        ppr += '<w:spacing w:before="0" w:after="%d"/>' % sonra
    rpr = ''
    if kalin:
        rpr += '<w:b/>'
    if boyut:
        rpr += '<w:sz w:val="%d"/><w:szCs w:val="%d"/>' % (boyut, boyut)
    run = ''
    if metin:
        run = '<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r>' % (
            '<w:rPr>%s</w:rPr>' % rpr if rpr else '', escape(metin))
    return '<w:p>%s%s</w:p>' % ('<w:pPr>%s</w:pPr>' % ppr if ppr else '', run)


GORSEL = ('<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="120" w:after="120"/></w:pPr><w:r><w:drawing>'
          '<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="%d" cy="%d"/><wp:docPr id="%d" name="Sekil %d"/>'
          '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
          '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
          '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
          '<pic:nvPicPr><pic:cNvPr id="%d" name="sekil%d.png"/><pic:cNvPicPr/></pic:nvPicPr>'
          '<pic:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
          '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
          '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')


def png_bilgi(yol):
    """(genislik_px, yukseklik_px, dpi); dpi PNG pHYs alanindan, yoksa 600"""
    import struct
    b = open(yol, 'rb').read()
    if b[:8] != b'\x89PNG\r\n\x1a\n':
        hata('PNG degil: ' + yol, 2)
    w, h = struct.unpack('>II', b[16:24])
    i = b.find(b'pHYs')
    dpi = round(struct.unpack('>I', b[i + 4:i + 8])[0] * 0.0254) if i > 0 else 600
    return w, h, dpi or 600


def docx_yaz(yol, bloklar, yatay):
    gen, yuk = (16838, 11906) if yatay else (11906, 16838)
    kenar = 1134 if yatay else 1417
    kul = gen - 2 * kenar
    govde = []
    medya = []  # (rId, png yolu)
    for tip, veri in bloklar:
        if tip == 'img':
            w, h, dpi = png_bilgi(veri)
            cx = int(w / float(dpi) * 914400)
            en_cok = int(kul / 1440.0 * 914400)
            if cx > en_cok:
                cx = en_cok
            cy = int(cx * h / float(w))
            k = len(medya) + 1
            rid = 'rId%d' % (k + 1)
            medya.append((rid, veri))
            govde.append(GORSEL % (cx, cy, k, k, k, k, rid, cx, cy))
            continue
        if tip == 'p':
            metin, stil = veri
            if stil == 'baslik':
                govde.append(w_par(metin, kalin=True, sonra=120))
            elif stil == 'not':
                govde.append(w_par(metin, boyut=18, sonra=60))
            elif stil == 'b1':
                govde.append(w_par(metin, kalin=True, boyut=28, sonra=160))
            elif stil == 'b2':
                govde.append(w_par(metin, kalin=True, boyut=24, sonra=120))
            elif stil == 'b3':
                govde.append(w_par(metin, kalin=True, sonra=120))
            elif stil == 'para':
                govde.append(w_par(metin, boyut=24, sonra=160))
            elif stil == 'madde':
                govde.append(w_par(metin, girinti=True, boyut=24, sonra=60))
            else:
                govde.append(w_par(metin))
            continue
        ust, satirlar = veri
        nc = len(ust)
        agir = []
        for c in range(nc):
            L = max([len(ust[c])] + [len(r[c][0]) for r in satirlar])
            agir.append(max(6, min(L, 40)) * (1.4 if c == 0 else 1.0))
        top = sum(agir)
        gw = [int(kul * a / top) for a in agir]
        t = ['<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:tblLayout w:type="autofit"/>'
             '<w:tblBorders><w:top w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
             '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="000000"/></w:tblBorders>'
             '<w:tblCellMar><w:left w:w="57" w:type="dxa"/><w:right w:w="57" w:type="dxa"/></w:tblCellMar>'
             '</w:tblPr><w:tblGrid>']
        t += ['<w:gridCol w:w="%d"/>' % g for g in gw]
        t.append('</w:tblGrid>')
        t.append('<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>')
        for c, h in enumerate(ust):
            t.append('<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/><w:tcBorders><w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/></w:tcBorders></w:tcPr>%s</w:tc>'
                     % (gw[c], w_par(h, kalin=True, orta=c > 0, sonra=0)))
        t.append('</w:tr>')
        for r in satirlar:
            t.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>')
            for c, (m, gir) in enumerate(r):
                t.append('<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/></w:tcPr>%s</w:tc>'
                         % (gw[c], w_par(m, girinti=gir and c == 0, orta=c > 0, sonra=0)))
            t.append('</w:tr>')
        t.append('</w:tbl>')
        govde.append(''.join(t))
    sect = ('<w:sectPr><w:pgSz w:w="%d" w:h="%d"%s/><w:pgMar w:top="%d" w:right="%d" w:bottom="%d" w:left="%d" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
            % (gen, yuk, ' w:orient="landscape"' if yatay else '', kenar, kenar, kenar, kenar))
    ns_ek = (' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
             ' xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"') if medya else ''
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="%s"%s><w:body>%s%s</w:body></w:document>' % (W, ns_ek, ''.join(govde), sect))
    stiller = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<w:styles xmlns:w="%s"><w:docDefaults><w:rPrDefault><w:rPr>'
               '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
               '<w:sz w:val="20"/><w:szCs w:val="20"/><w:lang w:val="tr-TR"/></w:rPr></w:rPrDefault>'
               '<w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
               '</w:docDefaults></w:styles>' % W)
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          + ('<Default Extension="png" ContentType="image/png"/>' if medya else '') +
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
             + ''.join('<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/sekil%d.png"/>'
                       % (rid, i) for i, (rid, _) in enumerate(medya, 1)) +
             '</Relationships>')
    with zipfile.ZipFile(yol, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ct)
        z.writestr('_rels/.rels', rels)
        z.writestr('word/_rels/document.xml.rels', drels)
        z.writestr('word/document.xml', doc)
        z.writestr('word/styles.xml', stiller)
        for i, (_, png) in enumerate(medya, 1):
            z.write(png, 'word/media/sekil%d.png' % i)


def docx_geri_oku(yol):
    with zipfile.ZipFile(yol) as z:
        kok = ET.fromstring(z.read('word/document.xml'))
    q = lambda t: '{%s}%s' % (W, t)
    ptxt = lambda p: ''.join(x.text or '' for x in p.iter(q('t')))
    out = []
    for el in kok.find(q('body')):
        if el.tag == q('p'):
            out.append(('p', ptxt(el)))
        elif el.tag == q('tbl'):
            out.append(('t', [[ptxt(tc) for tc in tr.findall(q('tc'))] for tr in el.findall(q('tr'))]))
    return out


# ---------------------------------------------------------------- xlsx
def xlsx_kolon(n):
    s = ''
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def xlsx_yaz(yol, sayfalar):
    # stil: 0 varsayilan, 1 baslik kalin, 2 ust satir (kalin, ust+alt kenar, ilk sol), 3 ust satir orta,
    #       4 govde sol, 5 govde girintili, 6 govde orta, 7/8/9 = 4/5/6 + alt kenar, 10 not (kucuk)
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="%s"><fonts count="3">'
              '<font><sz val="10"/><name val="Times New Roman"/></font>'
              '<font><b/><sz val="10"/><name val="Times New Roman"/></font>'
              '<font><sz val="9"/><name val="Times New Roman"/></font></fonts>'
              '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
              '<borders count="3"><border><left/><right/><top/><bottom/><diagonal/></border>'
              '<border><left/><right/><top style="thin"/><bottom style="thin"/><diagonal/></border>'
              '<border><left/><right/><top/><bottom style="thin"/><diagonal/></border></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="11">'
              '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
              '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
              '<xf numFmtId="0" fontId="1" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1"/>'
              '<xf numFmtId="0" fontId="1" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" wrapText="1"/></xf>'
              '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
              '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment horizontal="left" indent="1"/></xf>'
              '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment horizontal="center"/></xf>'
              '<xf numFmtId="0" fontId="0" fillId="0" borderId="2" xfId="0" applyBorder="1"/>'
              '<xf numFmtId="0" fontId="0" fillId="0" borderId="2" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="left" indent="1"/></xf>'
              '<xf numFmtId="0" fontId="0" fillId="0" borderId="2" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="center"/></xf>'
              '<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
              '</cellXfs></styleSheet>' % S)
    sheets_xml, ad_list = [], []
    for si, (ad, baslik, ust, satirlar, notlar) in enumerate(sayfalar, 1):
        rows, r = [], 1

        def satir(hucreler):
            nonlocal r
            cs = ''.join('<c r="%s%d" s="%d" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>'
                         % (xlsx_kolon(c + 1), r, st, escape(m)) for c, (m, st) in enumerate(hucreler) if m != '' or st)
            rows.append('<row r="%d">%s</row>' % (r, cs))
            r += 1
        satir([(baslik, 1)])
        satir([(h, 2 if c == 0 else 3) for c, h in enumerate(ust)])
        for i, rr in enumerate(satirlar):
            son = 3 if i == len(satirlar) - 1 else 0
            satir([(m, (6 if c else (5 if g else 4)) + son) for c, (m, g) in enumerate(rr)])
        r += 1
        for n in notlar:
            satir([(n, 10)])
        gen = []
        for c in range(len(ust)):
            L = max([len(ust[c])] + [len(x[c][0]) for x in satirlar])
            gen.append(max(8, min(L + 2, 60)))
        cols = ''.join('<col min="%d" max="%d" width="%d" customWidth="1"/>' % (c + 1, c + 1, w) for c, w in enumerate(gen))
        sheets_xml.append('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                          '<worksheet xmlns="%s"><cols>%s</cols><sheetData>%s</sheetData></worksheet>' % (S, cols, ''.join(rows)))
        ad_list.append(ad)
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
          + ''.join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' % i
                    for i in range(1, len(sayfalar) + 1)) + '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="%s" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>%s</sheets></workbook>'
          % (S, ''.join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (escape(a), i, i) for i, a in enumerate(ad_list, 1))))
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              + ''.join('<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet%d.xml"/>' % (i, i)
                        for i in range(1, len(sayfalar) + 1))
              + '<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>' % (len(sayfalar) + 1))
    with zipfile.ZipFile(yol, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ct)
        z.writestr('_rels/.rels', rels)
        z.writestr('xl/workbook.xml', wb)
        z.writestr('xl/_rels/workbook.xml.rels', wbrels)
        z.writestr('xl/styles.xml', styles)
        for i, sx in enumerate(sheets_xml, 1):
            z.writestr('xl/worksheets/sheet%d.xml' % i, sx)


def xlsx_geri_oku(yol, n):
    out = []
    with zipfile.ZipFile(yol) as z:
        for i in range(1, n + 1):
            kok = ET.fromstring(z.read('xl/worksheets/sheet%d.xml' % i))
            grid = {}
            for c in kok.iter('{%s}c' % S):
                m = re.match(r'([A-Z]+)(\d+)', c.get('r'))
                col = 0
                for ch in m.group(1):
                    col = col * 26 + ord(ch) - 64
                grid[(int(m.group(2)), col)] = ''.join(t.text or '' for t in c.iter('{%s}t' % S))
            out.append(grid)
    return out


# ---------------------------------------------------------------- metin kipi
def metin_oku(yol):
    """--metin kipi: baslik / paragraf / madde bloklari. Tablo varsa girdi hatasi."""
    with open(yol, encoding='utf-8-sig') as f:
        satirlar = f.read().splitlines()
    bloklar, para = [], []

    def bitir():
        if para:
            bloklar.append((temizle(' '.join(para)).strip(), 'para'))
            del para[:]
    for s in satirlar:
        if s.strip().startswith('|'):
            hata('%s: --metin kipinde tablo olamaz (tablolar icin --metin vermeyin)' % yol, 2)
        m = re.match(r'^\s*(#{1,6})\s+(.*)$', s)
        if m:
            bitir()
            bloklar.append((temizle(m.group(2)).strip(), 'b%d' % min(len(m.group(1)), 3)))
        elif not s.strip():
            bitir()
        elif re.match(r'^\s*[-*]\s+', s):
            bitir()
            bloklar.append(('• ' + temizle(re.sub(r'^\s*[-*]\s+', '', s)).strip(), 'madde'))
        else:
            para.append(s.strip())
    bitir()
    return bloklar


def metin_main(a):
    bloklar = []
    for g in a.girdiler:
        if bloklar:
            bloklar.append(('', 'bos'))
        bloklar += metin_oku(g)
    if not any(m for m, _ in bloklar):
        hata('girdilerde metin bulunamadi', 2)
    tablo = None
    if a.tablo:
        # yorumun altina ilgili tablo: kaynaktaki ilk (ana) tablo ve dipnotlari; '>' arastirmaciya not alinmaz
        if not os.path.isfile(a.tablo):
            hata('tablo dosyasi yok: ' + a.tablo, 2)
        tl = md_oku(a.tablo)
        if not tl:
            hata('%s: markdown tablo bulunamadi' % a.tablo, 2)
        tablo = tl[0]
        etiketle(tablo, etiket_haritasi(a.plan), set())
        b = re.sub(r'^\s*Tablo\s+\d+\s*[.:]\s*', '', tablo['baslik'] or '')
        tablo['baslik_son'] = ('Tablo 1. %s' % b).strip() if b else 'Tablo 1.'
    tmetin = [] if tablo is None else [tablo['baslik_son']] + tablo['ust'] + [m for r in tablo['satirlar'] for m, _ in r] + tablo['notlar']
    if a.ondalik == 'virgul':
        for m in [m for m, _ in bloklar] + tmetin:
            if RE_COMMA_DIGIT.search(m):
                hata('kaynakta rakamlar arasinda virgul var (zaten donusturulmus olabilir): ' + m[:80], 2)
    son, uyusmaz = [], []
    for k, (m, st) in enumerate(bloklar, 1):
        y = tr_bicim(m, a.ondalik)
        if not donusum_dogrula(m, y):
            uyusmaz.append('blok %d: %r -> %r' % (k, m[:80], y[:80]))
        son.append(('p', (y, st)))
    yatay = False
    if tablo is not None:
        def cevir(m, yer):
            y = tr_bicim(m, a.ondalik)
            if not donusum_dogrula(m, y):
                uyusmaz.append('%s: %r -> %r' % (yer, m[:80], y[:80]))
            return y
        son.append(('p', ('', 'bos')))
        son.append(('p', (cevir(tablo['baslik_son'], 'tablo baslik'), 'baslik')))
        son.append(('t', ([cevir(h, 'tablo ust') for h in tablo['ust']],
                          [[(cevir(m, 'tablo hucre'), g) for m, g in r] for r in tablo['satirlar']])))
        for n in tablo['notlar']:
            son.append(('p', (cevir(n, 'tablo not'), 'not')))
        yatay = len(tablo['ust']) > 6
    if uyusmaz:
        hata('bicim donusumu sayi/metin degistirdi:\n  ' + '\n  '.join(uyusmaz[:20]), 1)
    os.makedirs(a.cikti, exist_ok=True)
    docx_yol = os.path.join(a.cikti, a.ad + '.docx')
    docx_yaz(docx_yol, son, yatay)
    beklenen = [(tip, v[0]) if tip == 'p' else (tip, [v[0]] + [[m for m, _ in r] for r in v[1]]) for tip, v in son]
    okunan = docx_geri_oku(docx_yol)
    if okunan != beklenen:
        fark = next(('blok %d: beklenen %r, okunan %r' % (k, str(b)[:120], str(o)[:120])
                     for k, (b, o) in enumerate(zip(beklenen, okunan)) if b != o),
                    'blok sayisi %d != %d' % (len(okunan), len(beklenen)))
        try:
            os.remove(docx_yol)
        except OSError:
            pass
        hata('geri okuma dogrulamasi basarisiz:\n  ' + fark, 1)
    say = lambda *t: sum(1 for tip, (m, st) in son if tip == 'p' and st in t and m)
    print('Metin bloklari: %d (baslik %d, paragraf %d, madde %d)' % (
        say('b1', 'b2', 'b3', 'para', 'madde'), say('b1', 'b2', 'b3'), say('para'), say('madde')))
    if tablo is not None:
        print('Ek tablo: %s (%d satir, %d dipnot)' % (a.tablo, len(tablo['satirlar']), len(tablo['notlar'])))
    print('Ondalik: %s' % a.ondalik)
    print('Dogrulama: docx geri okundu, tum metin ve sayilar birebir uyumlu.')
    print('DOCX: ' + docx_yol)


# ---------------------------------------------------------------- ana akis
def sekil_listesi(a):
    """[(png, 'Sekil N. baslik', [aciklama...])]; sekil.py'nin yazdigi <ad>.md'den. Bayat sekil -> hata 2."""
    import glob
    yollar = []
    if a.sekiller:
        yollar += sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(a.girdiler[0])), 'sekil_*.png')))
        if not yollar:
            hata('--sekiller: tablonun klasorunde sekil yok (once /biyoistatistik:grafik)', 2)
    for p in a.sekil:
        if not os.path.isfile(p):
            hata('sekil yok: ' + p, 2)
        if os.path.abspath(p) not in [os.path.abspath(x) for x in yollar]:
            yollar.append(p)
    out = []
    for p in yollar:
        if not p.lower().endswith('.png'):
            hata('sekil PNG olmali: ' + p, 2)
        md = p[:-4] + '.md'
        if not os.path.isfile(md):
            hata('sekil aciklamasi yok: %s (sekil sekil.py ile cizilmeli)' % md, 2)
        d = os.path.dirname(os.path.abspath(p))
        kay = [os.path.join(d, 'tablo.md')] if os.path.isfile(os.path.join(d, 'tablo.md')) else sorted(glob.glob(os.path.join(d, '*.json')))
        eski = [k for k in kay if os.path.getmtime(p) + 1 < os.path.getmtime(k)]
        if eski:
            hata('%s kaynak kayittan (%s) eski; sekil yeniden cizilmeli' % (os.path.basename(p), os.path.basename(eski[0])), 2)
        L = [x.strip() for x in io.open(md, encoding='utf-8').read().split('\n\n') if x.strip()]
        m = re.match(r'^\*\*(.+?)\*\* (.+)$', L[0]) if L else None
        if not m:
            hata('sekil aciklamasi beklenen bicimde degil: ' + md, 2)
        out.append((p, m.group(1) + ' ' + m.group(2), L[1:]))
    no = lambda x: int(re.search(r'(\d+)\.', x[1]).group(1)) if re.search(r'(\d+)\.', x[1]) else 0
    return sorted(out, key=no) if a.sekiller and not a.sekil else out


def main():
    ap = argparse.ArgumentParser(description='Markdown tablolari Turkce docx/xlsx yapar.')
    ap.add_argument('girdiler', nargs='+')
    ap.add_argument('--cikti', required=True)
    ap.add_argument('--plan')
    ap.add_argument('--ondalik', choices=['virgul', 'nokta'], default='virgul')
    ap.add_argument('--ad', default='tablo')
    ap.add_argument('--baslik', action='append', default=[])
    ap.add_argument('--dil', choices=['tr', 'en'], default='tr')
    ap.add_argument('--metin', action='store_true', help='tablosuz metin (yorum.md): yalnizca docx')
    ap.add_argument('--tablo', help='--metin ile: yorumun altina eklenecek kaynak tablo (tablo.md / tanimlayici.md)')
    ap.add_argument('--sekiller', action='store_true', help='tablonun klasorundeki tum sekil_*.png Word dosyasina eklenir')
    ap.add_argument('--sekil', action='append', default=[], help='Word dosyasina eklenecek sekil (PNG); tekrarlanabilir')
    a = ap.parse_args()
    if (a.sekiller or a.sekil) and a.metin:
        hata('--sekiller/--sekil tablo belgesi icindir (--metin ile kullanilmaz)', 2)
    if a.tablo and not a.metin:
        hata('--tablo yalnizca --metin ile kullanilir', 2)
    if a.dil == 'en':
        hata('--dil en henuz desteklenmiyor', 2)
    for g in a.girdiler:
        if not os.path.isfile(g):
            hata('dosya yok: ' + g, 2)
    if a.plan and not os.path.isfile(a.plan):
        hata('plan dosyasi yok: ' + a.plan, 2)
    if a.metin:
        metin_main(a)
        return

    tablolar = []
    for g in a.girdiler:
        with open(g, encoding='utf-8-sig') as f:
            if a.ondalik == 'virgul' and RE_COMMA_DIGIT.search(f.read().replace('&nbsp;', ' ')):
                pass  # asagida hucre/not bazinda kontrol edilir (liste virgulleri '1, 2' bosluklu)
        tablolar += md_oku(g)
    if not tablolar:
        hata('girdilerde markdown tablo bulunamadi', 2)

    # zaten virgullu ondalik var mi?
    if a.ondalik == 'virgul':
        for t in tablolar:
            metinler = t['ust'] + [m for r in t['satirlar'] for m, _ in r] + t['notlar'] + [t['baslik'] or '']
            for m in metinler:
                if RE_COMMA_DIGIT.search(m):
                    hata('kaynakta rakamlar arasinda virgul var (zaten donusturulmus olabilir): ' + m[:80], 2)

    harita = etiket_haritasi(a.plan)
    eksik = set()
    for t in tablolar:
        etiketle(t, harita, eksik)

    # basliklar
    for i, t in enumerate(tablolar):
        ozel = a.baslik[i] if i < len(a.baslik) else None
        b = ozel if ozel is not None else t['baslik']
        b = re.sub(r'^\s*Tablo\s+\d+\s*[.:]\s*', '', b or '')
        t['baslik_son'] = ('Tablo %d. %s' % (i + 1, b)).strip() if b else 'Tablo %d.' % (i + 1)

    # bicim donusumu + dogrulama (etiketli asama -> son metin)
    uyusmaz = []

    def cevir(m, yer):
        y = tr_bicim(m, a.ondalik)
        if not donusum_dogrula(m, y):
            uyusmaz.append('%s: %r -> %r' % (yer, m, y))
        return y
    son = []
    for i, t in enumerate(tablolar, 1):
        son.append({
            'baslik': cevir(t['baslik_son'], 'T%d baslik' % i),
            'ust': [cevir(h, 'T%d ust' % i) for h in t['ust']],
            'satirlar': [[(cevir(m, 'T%d hucre' % i), g) for m, g in r] for r in t['satirlar']],
            'notlar': [cevir(n, 'T%d not' % i) for n in t['notlar']],
        })
    if uyusmaz:
        hata('bicim donusumu sayi/metin degistirdi:\n  ' + '\n  '.join(uyusmaz[:20]), 1)

    sekiller = sekil_listesi(a)
    os.makedirs(a.cikti, exist_ok=True)
    docx_yol = os.path.join(a.cikti, a.ad + '.docx')
    xlsx_yol = os.path.join(a.cikti, a.ad + '.xlsx')

    bloklar = []
    for i, t in enumerate(son):
        if i:
            bloklar.append(('p', ('', 'bos')))
        bloklar.append(('p', (t['baslik'], 'baslik')))
        bloklar.append(('t', (t['ust'], t['satirlar'])))
        for n in t['notlar']:
            bloklar.append(('p', (n, 'not')))
    for png, bas, ac in sekiller:
        bloklar.append(('p', ('', 'bos')))
        bloklar.append(('p', (bas, 'baslik')))
        bloklar.append(('img', png))
        for x in ac:
            bloklar.append(('p', (x, 'not')))
    yatay = any(len(t['ust']) > 6 for t in son)
    docx_yaz(docx_yol, bloklar, yatay)

    sayfalar = [('Tablo %d' % (i + 1), t['baslik'], t['ust'], t['satirlar'], t['notlar']) for i, t in enumerate(son)]
    xlsx_yaz(xlsx_yol, sayfalar)

    # geri okuma dogrulamasi
    hatalar = []
    beklenen = [(tip, v[0]) if tip == 'p' else ('p', '') if tip == 'img' else (tip, [v[0]] + [[m for m, _ in r] for r in v[1]]) for tip, v in bloklar]
    okunan = docx_geri_oku(docx_yol)
    with zipfile.ZipFile(docx_yol) as z:
        for i, (png, _, _) in enumerate(sekiller, 1):
            if z.read('word/media/sekil%d.png' % i) != open(png, 'rb').read():
                hatalar.append('docx gorsel %d kaynak PNG ile ayni degil' % i)
    if okunan != beklenen:
        for k, (b, o) in enumerate(zip(beklenen, okunan)):
            if b != o:
                hatalar.append('docx blok %d: beklenen %r, okunan %r' % (k, str(b)[:120], str(o)[:120]))
                break
        if len(okunan) != len(beklenen):
            hatalar.append('docx blok sayisi %d != %d' % (len(okunan), len(beklenen)))
    for i, (grid, t) in enumerate(zip(xlsx_geri_oku(xlsx_yol, len(son)), son), 1):
        bek = {(1, 1): t['baslik']}
        for c, h in enumerate(t['ust'], 1):
            bek[(2, c)] = h
        for r, rr in enumerate(t['satirlar'], 3):
            for c, (m, _) in enumerate(rr, 1):
                bek[(r, c)] = m
        base = 3 + len(t['satirlar']) + 1
        for k, n in enumerate(t['notlar']):
            bek[(base + k, 1)] = n
        for key in set(bek) | set(grid):
            if bek.get(key, '') != grid.get(key, ''):
                hatalar.append('xlsx sayfa %d %s%d: beklenen %r, okunan %r' % (i, xlsx_kolon(key[1]), key[0], bek.get(key, ''), grid.get(key, '')))
                break
    if hatalar:
        for y in (docx_yol, xlsx_yol):
            try:
                os.remove(y)
            except OSError:
                pass
        hata('geri okuma dogrulamasi basarisiz:\n  ' + '\n  '.join(hatalar), 1)

    hucre = sum(len(t['ust']) + sum(len(r) for r in t['satirlar']) for t in son)
    print('Tablo sayisi: %d, hucre: %d, dipnot: %d' % (len(son), hucre, sum(len(t['notlar']) for t in son)))
    print('Ondalik: %s, sayfa: %s' % (a.ondalik, 'yatay' if yatay else 'dikey'))
    if eksik:
        print('UYARI: plan icinde etiketi olmayan ilk sutun adlari (oldugu gibi birakildi): ' + ', '.join(sorted(eksik)))
    if sekiller:
        print('Sekil: %d sekil Word dosyasina eklendi (Excel\'e eklenmez): %s' % (len(sekiller), ', '.join(os.path.basename(p) for p, _, _ in sekiller)))
    print('Dogrulama: docx ve xlsx geri okundu, tum metin ve sayilar birebir uyumlu.')
    print('DOCX: ' + docx_yol)
    print('XLSX: ' + xlsx_yol)


if __name__ == '__main__':
    main()

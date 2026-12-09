# -*- coding: utf-8 -*-
# Ortak xlsx okuyucu - sadece standart kutuphane (SPSS Python 3.8 ile calisir).
import re, zipfile
import xml.etree.ElementTree as ET

NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
RELNS = '{http://schemas.openxmlformats.org/package/2006/relationships}'
DATE_IDS = set(range(14, 23)) | {45, 46, 47}
RE_ERR = re.compile(r'^#(DIV/0!|N/A|VALUE!|REF!|NAME\?|NUM!|NULL!)')
TR_LOWER = str.maketrans('IİÇĞÖŞÜ', 'ıiçğöşü')
FOLD = str.maketrans('çğıöşüÇĞİÖŞÜ', 'cgiosuCGIOSU')

def tr_lower(s):
    return str(s).translate(TR_LOWER).lower().strip()

def fold(s):
    """Turkce harfleri ASCII'ye indirger, kucuk harf."""
    return tr_lower(s).translate(FOLD)

def col_idx(ref):
    letters = re.match(r'[A-Z]+', ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return int(ref[len(letters):]), n

def col_name(n):
    s = ''
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s

def _load(z, name):
    try:
        return ET.fromstring(z.read(name))
    except KeyError:
        return None

def oku(path):
    """Her sayfa icin: name, state, cells{(satir,sutun):(tip,deger,formul_mu)}, hidden_rows, hidden_cols, merged"""
    z = zipfile.ZipFile(path)
    ss = []
    sst = _load(z, 'xl/sharedStrings.xml')
    if sst is not None:
        for si in sst.findall('m:si', NS):
            ss.append(''.join(t.text or '' for t in si.iter('{%s}t' % NS['m'])))
    date_styles = set()
    st = _load(z, 'xl/styles.xml')
    if st is not None:
        custom = {}
        nf = st.find('m:numFmts', NS)
        if nf is not None:
            for f in nf:
                code = re.sub(r'"[^"]*"|\[[^\]]*\]', '', f.get('formatCode', '').lower())
                custom[int(f.get('numFmtId'))] = bool(re.search(r'[dmy]', code)) and 'h' not in code[:1]
        xfs = st.find('m:cellXfs', NS)
        if xfs is not None:
            for i, xf in enumerate(xfs):
                fid = int(xf.get('numFmtId', 0))
                if fid in DATE_IDS or custom.get(fid):
                    date_styles.add(i)
    wb = _load(z, 'xl/workbook.xml')
    rels = _load(z, 'xl/_rels/workbook.xml.rels')
    rmap = {r.get('Id'): r.get('Target') for r in rels.iter(RELNS + 'Relationship')}
    out = []
    for s in wb.find('m:sheets', NS):
        tgt = rmap[s.get('{%s}id' % NS['r'])].lstrip('/')
        if not tgt.startswith('xl/'):
            tgt = 'xl/' + tgt
        sx = _load(z, tgt)
        cells = {}
        for c in sx.iter('{%s}c' % NS['m']):
            ref = c.get('r'); t = c.get('t', 'n'); sty = int(c.get('s', 0))
            v = c.find('m:v', NS); f = c.find('m:f', NS)
            if t == 'inlineStr':
                val = ''.join(x.text or '' for x in c.iter('{%s}t' % NS['m'])); typ = 'metin'
            elif v is None:
                continue
            elif t == 's':
                val = ss[int(v.text)]; typ = 'metin'
            elif t == 'str':
                val = v.text or ''; typ = 'metin'
            elif t == 'e':
                val = v.text; typ = 'hata'
            elif t == 'b':
                val = v.text; typ = 'mantiksal'
            else:
                val = float(v.text); typ = 'tarih' if sty in date_styles else 'sayi'
            if typ == 'metin' and RE_ERR.match(val or ''):
                typ = 'hata'
            if typ == 'metin' and val.strip() == '':
                continue
            cells[col_idx(ref)] = (typ, val, f is not None)
        hid_cols = []
        cols = sx.find('m:cols', NS)
        if cols is not None:
            for c in cols:
                if c.get('hidden') in ('1', 'true'):
                    hid_cols.extend(range(int(c.get('min')), int(c.get('max')) + 1))
        hid_rows = [int(r.get('r')) for r in sx.iter('{%s}row' % NS['m']) if r.get('hidden') in ('1', 'true')]
        mc = sx.find('m:mergeCells', NS)
        merged = [m.get('ref') for m in mc] if mc is not None else []
        out.append({'name': s.get('name'), 'state': s.get('state', 'visible'), 'cells': cells,
                    'hidden_rows': hid_rows, 'hidden_cols': hid_cols, 'merged': merged})
    return out

def tablo(sheet):
    """Ilk dolu satir baslik kabul edilir. Dondurur: headers{sutun:baslik}, rows{satir:{sutun:(tip,deger)}}, bos[satirlar], hdr_row"""
    cells = sheet['cells']
    if not cells:
        return {}, {}, [], None
    hdr = min(r for r, _ in cells)
    maxr = max(r for r, _ in cells); maxc = max(c for _, c in cells)
    headers = {c: (str(cells[(hdr, c)][1]).strip() if (hdr, c) in cells else '') for c in range(1, maxc + 1)}
    rows, bos = {}, []
    for r in range(hdr + 1, maxr + 1):
        d = {c: cells[(r, c)][:2] for c in range(1, maxc + 1) if (r, c) in cells}
        if d:
            rows[r] = d
        else:
            bos.append(r)
    return headers, rows, bos, hdr

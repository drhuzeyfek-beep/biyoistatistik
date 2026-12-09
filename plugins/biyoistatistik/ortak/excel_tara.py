# Ham Excel tarayici - SPSS acmadan once. Sadece standart kutuphane (Python 3.8).
# Kullanim: python excel_tara.py dosya.xlsx [rapor.txt]
import sys, re, zipfile, io, json
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
RELNS = '{http://schemas.openxmlformats.org/package/2006/relationships}'
DATE_IDS = set(range(14, 23)) | {45, 46, 47}
PLACEHOLDER = {'-', '--', '?', 'yok', 'na', 'n/a', 'nan', 'null', 'bilinmiyor', 'bilinmeyen', 'belirsiz', '.', 'x', 'yapilmadi', 'yapılmadı'}
MISS_CODES = {9, 99, 999, 9999, -1, -9, -99, -999, 88, 888, 777}
PII_PAT = re.compile(r'(^|_)(ad|adi|adı|soyad|soyadi|soyadı|isim|ad_?soyad|tc|tckn|kimlik|telefon|tel|gsm|adres|e-?posta|email|protokol)($|_)', re.I)
RE_COMMA = re.compile(r'^\s*[-+]?\d+,\d+\s*$')
RE_LOD = re.compile(r'^\s*[<>]=?\s*[-+]?\d+([.,]\d+)?\s*$')
RE_NUMTXT = re.compile(r'^\s*[-+]?\d+(\.\d+)?\s*$')
RE_ERR = re.compile(r'^#(DIV/0!|N/A|VALUE!|REF!|NAME\?|NUM!|NULL!)')
TR_LOWER = str.maketrans('IİÇĞÖŞÜ', 'ıiçğöşü')

def tr_lower(s):
    return s.translate(TR_LOWER).lower().strip()

def col_idx(ref):
    letters = re.match(r'[A-Z]+', ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return int(ref[len(letters):]), n  # (satir, sutun)

def col_name(n):
    s = ''
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s

def load(z, name):
    try:
        return ET.fromstring(z.read(name))
    except KeyError:
        return None

def tara(path):
    z = zipfile.ZipFile(path)
    rap = []
    out = rap.append
    # shared strings
    ss = []
    sst = load(z, 'xl/sharedStrings.xml')
    if sst is not None:
        for si in sst.findall('m:si', NS):
            ss.append(''.join(t.text or '' for t in si.iter('{%s}t' % NS['m'])))
    # styles -> tarih bicimli stiller
    date_styles = set()
    st = load(z, 'xl/styles.xml')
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
    # sayfalar
    wb = load(z, 'xl/workbook.xml')
    rels = load(z, 'xl/_rels/workbook.xml.rels')
    rmap = {r.get('Id'): r.get('Target') for r in rels.iter(RELNS + 'Relationship')}
    sheets = []
    for s in wb.find('m:sheets', NS):
        tgt = rmap[s.get('{%s}id' % NS['r'])].lstrip('/')
        if not tgt.startswith('xl/'):
            tgt = 'xl/' + tgt
        sheets.append((s.get('name'), s.get('state', 'visible'), tgt))
    out('DOSYA: %s' % path)
    out('SAYFALAR: ' + ', '.join('%s (%s)' % (n, st_) for n, st_, _ in sheets))
    for n, st_, _ in sheets:
        if st_ != 'visible':
            out('  ! GIZLI SAYFA: "%s" - icinde veri olabilir, kontrol edin.' % n)

    for sname, state, tgt in sheets:
        sx = load(z, tgt)
        out('\n' + '=' * 60 + '\nSAYFA: %s' % sname)
        cells = {}  # (row,col) -> (tip, deger)
        for c in sx.iter('{%s}c' % NS['m']):
            ref = c.get('r'); t = c.get('t', 'n'); s = int(c.get('s', 0))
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
                val = float(v.text); typ = 'tarih' if s in date_styles else 'sayi'
            if typ == 'metin' and RE_ERR.match(val or ''):
                typ = 'hata'
            if typ == 'metin' and val.strip() == '':
                continue
            cells[col_idx(ref)] = (typ, val, f is not None)
        if not cells:
            out('  (bos sayfa)'); continue
        mc = sx.find('m:mergeCells', NS)
        if mc is not None and len(mc):
            out('  ! BIRLESTIRILMIS HUCRE: ' + ', '.join(m.get('ref') for m in mc)[:300])
        hid_cols = []
        cols = sx.find('m:cols', NS)
        if cols is not None:
            for c in cols:
                if c.get('hidden') in ('1', 'true'):
                    hid_cols.append('%s-%s' % (col_name(int(c.get('min'))), col_name(int(c.get('max')))))
        if hid_cols:
            out('  ! GIZLI SUTUN: ' + ', '.join(hid_cols))
        hid_rows = [r.get('r') for r in sx.iter('{%s}row' % NS['m']) if r.get('hidden') in ('1', 'true')]
        if hid_rows:
            out('  ! GIZLI SATIR: ' + ', '.join(hid_rows))
        hdr_row = min(r for r, _ in cells)
        maxr = max(r for r, _ in cells); maxc = max(c for _, c in cells)
        headers = {c: str(cells[(hdr_row, c)][1]).strip() if (hdr_row, c) in cells else '' for c in range(1, maxc + 1)}
        for c, h in headers.items():
            if not h:
                out('  ! BASLIKSIZ SUTUN: %s' % col_name(c))
        hc = Counter(h for h in headers.values() if h)
        for h, k in hc.items():
            if k > 1:
                out('  ! AYNI BASLIK %d KEZ: "%s"' % (k, h))
        for c, h in headers.items():
            if h and (re.search(r'\s|[^\w]', h) or re.match(r'\d', h) or len(h) > 64):
                out('  - Baslik SPSS adina donusturulecek: "%s"' % h)
        # satirlar
        rows = {}
        for r in range(hdr_row + 1, maxr + 1):
            rows[r] = tuple(cells.get((r, c), (None, None, False))[1] for c in range(1, maxc + 1))
        bos = [r for r, v in rows.items() if all(x is None for x in v)]
        if bos:
            out('  ! BOS SATIR (vaka olarak eklenir): ' + ', '.join(map(str, bos)))
        seen = defaultdict(list)
        for r, v in rows.items():
            if r not in bos:
                seen[v].append(r)
        for v, rs in seen.items():
            if len(rs) > 1:
                out('  ! BIREBIR AYNI SATIRLAR: ' + ', '.join(map(str, rs)))
        # ID tekrari (ilk sutun ID benzeri ise)
        first = headers.get(1, '')
        if re.search(r'(^|_)(id|no|hasta|sira|sıra|protokol)', tr_lower(first)):
            idc = defaultdict(list)
            for r in rows:
                if (r, 1) in cells:
                    idc[cells[(r, 1)][1]].append(r)
            for k, rs in idc.items():
                if len(rs) > 1:
                    out('  ! TEKRARLANAN KIMLIK "%s" (%s): satir %s' % (first, k if not isinstance(k, float) else int(k), ', '.join(map(str, rs))))
        n_case = len(rows) - len(bos)
        out('  Vaka sayisi (bos satirlar haric): %d | Sutun: %d' % (n_case, maxc))
        # sutun profili
        for c in range(1, maxc + 1):
            h = headers[c] or col_name(c)
            pii = bool(PII_PAT.search(tr_lower(h)))
            vals = [(r, cells[(r, c)]) for r in rows if (r, c) in cells]
            tc = Counter(x[1][0] for x in vals)
            eks = n_case - len([1 for r, _ in vals if r not in bos])
            out('\n  [%s] %s  -> sayi:%d metin:%d tarih:%d hata:%d bos:%d%s' % (
                col_name(c), h, tc['sayi'], tc['metin'], tc['tarih'], tc['hata'], eks,
                '  (KISISEL VERI - icerik yazilmadi)' if pii else ''))
            if pii:
                continue
            others = [v[1] for _, v in vals if v[0] == 'sayi' and v[1] not in MISS_CODES]
            is_id = (c == 1 and bool(re.search(r'(^|_)(id|no|hasta|sira|sıra|protokol)', tr_lower(h))))
            def kod_mu(x):
                if is_id or x not in MISS_CODES:
                    return False
                if not others:
                    return True
                return x > 1.5 * max(others) or (x < 0 <= min(others))
            sor = defaultdict(list)
            for r, (typ, val, isf) in vals:
                a = '%s%d' % (col_name(c), r)
                if typ == 'hata':
                    sor['Excel hatasi'].append('%s=%s' % (a, val))
                elif typ == 'metin':
                    sv = str(val)
                    if RE_COMMA.match(sv):
                        sor['Virgullu ondalik (metin)'].append('%s=%s' % (a, sv))
                    elif RE_LOD.match(sv):
                        sor['Tespit siniri (<,>)'].append('%s=%s' % (a, sv))
                    elif tr_lower(sv) in PLACEHOLDER:
                        sor['Yer tutucu'].append('%s=%s' % (a, sv))
                    elif RE_NUMTXT.match(sv):
                        sor['Metin olarak saklanan sayi'].append('%s=%s' % (a, sv))
                    elif sv != sv.strip():
                        sor['Basinda/sonunda bosluk'].append('%s="%s"' % (a, sv))
                elif typ == 'sayi' and kod_mu(val):
                    sor['Eksik veri kodu adayi'].append('%s=%g' % (a, val))
            if tc['sayi'] and tc['metin']:
                out('     ! KARISIK TIP: SPSS bu sutunun TAMAMINI metin okuyabilir.')
            if tc['tarih'] and (tc['sayi'] or tc['metin']):
                out('     ! Tarih sutununda tarih olmayan hucreler var.')
            for k, lst in sor.items():
                out('     - %s (%d): %s%s' % (k, len(lst), ', '.join(lst[:12]), ' ...' if len(lst) > 12 else ''))
            # kategori yazim farklari
            txt = [str(v[1]) for _, v in vals if v[0] == 'metin']
            if txt and tc['metin'] >= max(tc['sayi'], 1):
                grp = defaultdict(Counter)
                for t in txt:
                    grp[tr_lower(t)][t] += 1
                if len(grp) <= 20:
                    out('     Kategoriler: ' + ', '.join('%s(%d)' % (k, sum(v.values())) for k, v in grp.items()))
                    for k, v in grp.items():
                        if len(v) > 1:
                            out('     ! YAZIM FARKI ayni kategori: ' + ' / '.join('"%s"x%d' % kv for kv in v.items()))
                else:
                    out('     (%d farkli metin degeri - serbest metin olabilir)' % len(grp))
            nums = [v[1] for _, v in vals if v[0] == 'sayi']
            if nums:
                out('     Sayisal aralik: min=%g max=%g (mantik kontrolu SPSS asamasinda)' % (min(nums), max(nums)))
    return '\n'.join(rap)

if __name__ == '__main__':
    txt = tara(sys.argv[1])
    if len(sys.argv) > 2:
        with io.open(sys.argv[2], 'w', encoding='utf-8') as f:
            f.write(txt)
    print(txt.encode('ascii', 'backslashreplace').decode('ascii'))

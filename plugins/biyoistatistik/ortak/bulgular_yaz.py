# -*- coding: utf-8 -*-
"""bulgular_yaz.py - araştırmacının seçtiği analizlerin doğrulanmış tablolarından makalenin Bulgular bölümünü
tek bir belge olarak (bulgular.md + bulgular.docx) akademik dille yazar.

Kaynak: yalnızca analiz/<ad>/_calisma/<tür>/<klasör>/tablo.md (tanımlayıcıda tanimlayici.md). Hesap yapılmaz;
her sayı tablodan aynen alınır ve her paragraf yalnızca kendi kaynak tablosuyla denetlenir.

Yazım kuralları (kaynaklar; kurallar özetlenmiştir, cümle kopyalanmamıştır):
  [ICMJE] International Committee of Medical Journal Editors, Recommendations, "A. Preparing a Manuscript for
          Submission": d.iii Statistics, e Results, f Discussion, h Tables alt bölümleri (etiketler sayfadaki gibidir).
          https://www.icmje.org/recommendations/browse/manuscript-preparation/preparing-for-submission.html
  [ASSEL] Assel M, Sjoberg D, Elders A, ve ark. Guidelines for reporting of statistics for clinical research in
          urology. J Urol 2019;201(3):595-604. doi:10.1097/JU.0000000000000001, PMC6600813. (European Urology,
          J Urol, Urology ve BJUI istatistik editörlerinin birlikte hazırladığı kılavuz; numaralar kılavuzun maddeleri.)
  1. Ana bulgu önce; her soru için etki tahmini ve %95 GA, p değeriyle birlikte; yalnız "anlamlı" demek yetmez
     [ICMJE d.iii; ASSEL 4.4, 4.5].
  2. Yüzdeler, hesaplandıkları mutlak sayılarla birlikte verilir [ICMJE e].
  3. Tablodaki her değer metinde tekrarlanmaz; metin en önemli gözlemleri özetler ve tabloya atıf yapar
     "(Tablo N)" [ICMJE e, h]. Bu yüzden anlamlı olmayan sonuçlar tek cümlede, tahmin ve p ile verilir.
  4. Anlamlı olmayan sonuç "fark yoktu" ya da "etkisizdi" diye değil, "istatistiksel olarak anlamlı fark
     saptanmadı" diye yazılır [ASSEL 3.1].
  5. p=0.07 gibi değerler "eğilim", "anlamlılığa yaklaştı", "sınırda anlamlı" diye anlatılmaz [ASSEL 3.2].
  6. "NS" ya da p=0.000 yazılmaz; kesin p, çok küçükse p<0.001 [ASSEL 4.1]. (Biçim tablodakiyle aynıdır.)
  7. "Anlamlı", "normal", "korelasyon" gibi istatistik terimleri gündelik anlamda kullanılmaz [ICMJE e];
     bu belgede "anlamlı" yalnız "istatistiksel olarak anlamlı" biçiminde geçer.
  8. Güven aralığı hipotez testi gibi kullanılmaz ("GA 1'i içermediği için" yazılmaz) [ASSEL 3.4].
  9. İlişki neden-sonuç diliyle anlatılmaz; veri ile desteklenmeyen sonuç ve klinik hüküm yazılmaz
     [ICMJE f: veriyle yeterince desteklenmeyen sonuç]. Cox ve lojistik modellerde "ile ilişkiliydi" kullanılır, "riski artırdı" kullanılmaz.
 10. Sağkalımda ham olay oranı değil olay sayısı ve Kaplan-Meier tahminleri (medyan, belirli zamanda sağkalım)
     verilir [ASSEL 4.11].
 11. Çok sayıda test yapıldığında çoklu karşılaştırmanın etkisi belirtilir [ASSEL 3.5] (Holm sonucu, kayıttaysa).
 Bulgular bölümünün yaygın geleneği olarak geçmiş zaman kipi kullanılır. Değerlendirici sıfatlar (çarpıcı, dikkat
 çekici, önemli ölçüde, güçlü), kalıp geçişler ("sonuç olarak", "ayrıca belirtmek gerekir") ve sayılara ek
 (58'inde gibi; Türkçede ünlü uyumu hatası makine metnini ele verir) kullanılmaz: cümleler eksiz kalıplarla kurulur.

Kullanım:
  bulgular_yaz.py analiz/<ad> --sec "tanimlayici/grup,karsilastirma/grup,sagkalim/tedavi" [--plan plan.json]
                  [--ilk-tablo 1] [--cikti KLASOR] [--docx-yok]
  bulgular_yaz.py analiz/<ad> --sec "..." --denetle bulgular.md     elle düzeltilmiş metni denetler (dosya yazmaz)
Çıkış: 0 tamam, 1 sayı ya da dil denetimi kaldı (belge yazılmadı), 2 girdi hatası / desteklenmeyen tablo.
"""
import os, re, io, sys, glob, json, argparse, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tablo_yorumla as TY
from tablo_yorumla import (tablo_oku, satirlari_grupla, P_HUCRE, TIRE, SAYI, p_anlamli, p_yaz, hucre_coz, lejant_oku,
                           holm_notu, holm_satiri, ikinci_tablo, etiketleri_yukle, REG_BV, REG_MODEL, REG_REF, LOJ_BV,
                           LOJ_MODEL, SK_ALT, SK_LR, COX_MODEL)

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
YENI = None  # paragraf ayırıcı
TURLER = ('tanimlayici', 'karsilastirma', 'korelasyon', 'regresyon', 'lojistik', 'eslestirilmis', 'roc', 'sagkalim')
IZINLI = {'0.05', '0.5', '95'}  # kalıp cümlelerdeki sabitler


def dur(m):
    print('HATA: ' + m)
    sys.exit(2)


# ---------------------------------------------------------------- yasak ifadeler
# (kalıp, neden). Metin küçük harfe çevrilip aranır.
YASAK = [
    (r"\bneden ol|\byol aç|\bsebep ol|\betkiledi|\betkisiyle|\betkisi (vardı|bulundu|saptandı)|\bartırdı|\bazalttı|\bönledi|koruyucu (etki|faktör)|risk(ini|i)? artır|risk faktörü",
     'neden-sonuç dili (veriyle desteklenmeyen sonuç) [ICMJE f]'),
    (r"\btrend|eğilim|anlamlılığa yaklaş|sınırda anlamlı|marjinal|anlamlıya yakın|neredeyse anlamlı|anlamlılık sınırında",
     'eğilim / sınırda anlamlılık dili [ASSEL 3.2]'),
    (r"fark (yoktu|bulunmamaktadır|olmadığı)|farksız|benzerdi|etkisizdi|etkisiz olduğu|ilişki(si)? yoktu|eşdeğer(di)?\b",
     'anlamsız sonucun "fark yok" diye yazılması [ASSEL 3.1]'),
    (r"\bns\b|p\s*=\s*0[.,]000\b|p\s*=\s*0(?![.,]?\d)", '"NS" ya da p=0 [ASSEL 4.1]'),
    (r"içermediği için|içermediğinden|1'i kapsamadığı", 'güven aralığının test gibi kullanılması [ASSEL 3.4]'),
    (r"%95 olasılık|%95 ihtimal|şans eseri olma olasılığı", 'p ve GA için yanlış olasılık yorumu [ASSEL 3.3]'),
    (r"çarpıcı|dikkat çekici|dikkate değer|kayda değer|önemli ölçüde|belirgin (şekilde|biçimde)|açıkça göster|kanıtla|kanıt niteliğinde|"
     r"kritik öneme|önemli (bir )?rol|altını çiz|son derece|oldukça|güçlü bir şekilde|net bir şekilde|büyük ölçüde|derinlemesine|"
     r"yüksek düzeyde anlamlı|çok anlamlı|son derece anlamlı", 'değerlendirici sıfat / abartı'),
    (r"sonuç olarak|\bözetle(?!n)|ayrıca belirtmek|belirtmek gerekir|unutulmamalıdır|göz önünde bulundurul|bu bağlamda|bu doğrultuda|"
     r"ışık tut|yol gösterici|literatürle uyumlu|literatürde", 'kalıp geçiş / tartışma dili (Bulgular bölümüne ait değil)'),
    (r"\d'(?:[a-zçğıöşü]+)", 'sayıya ek (ünlü uyumu hatası riski; eksiz kalıp kullanılmalı)'),
]


def kucuk(s):
    return s.replace('İ', 'i').replace('I', 'ı').lower()


def dil_denetimi(metin):
    s = kucuk(metin)
    out = []
    for kalip, neden in YASAK:
        for m in re.finditer(kalip, s):
            out.append((m.group(0), neden))
    # "anlamlı" yalnızca "istatistiksel olarak anlamlı" / "istatistiksel anlamlılık" biçiminde
    for m in re.finditer(r"anlaml", s):
        once = s[max(0, m.start() - 22):m.start()]
        if not re.search(r"istatistiksel (olarak )?$", once):
            out.append((s[max(0, m.start() - 12):m.end() + 6], '"anlamlı" gündelik anlamda olabilir; "istatistiksel olarak anlamlı" yazılmalı [ICMJE e]'))
    return out


def maske_kelimeleri(kaynak, et):
    """Tablodan gelen adlar (değişken, düzey, grup, zaman, olay etiketi): dil denetiminden önce metinden çıkarılır.
    'Anlamlı darlık', 'Eğilim skoru', 'Risk faktörü sayısı' gibi etiketler araştırmacınındır, betiğin üslubu değildir."""
    m = set(et.values())
    for satir in kaynak.splitlines():
        if satir.startswith('|'):
            for h in satir.strip().strip('|').split('|'):
                h = h.replace('&nbsp;', '').strip()
                mr = REG_REF.match(h)
                mn = re.match(r"^(.+?)\s*\(n=\d+\)$", h)
                m.update(x for x in (h, mr and mr.group(1), mr and mr.group(2), mn and mn.group(1)) if x)
                m.update(x.strip() for x in re.split(r'\s+–\s+|,', h))
    for rx in (SK_ALT, LOJ_BV, REG_BV, re.compile(r"^Pozitif durum:\s*(.+?)\s*=\s*(.+?)\.", re.M)):
        for g in rx.findall(kaynak):
            m.update(x.strip() for x in ((g,) if isinstance(g, str) else g))
    return sorted((x for x in m if len(x) >= 2 and not SAYI.fullmatch(x)), key=len, reverse=True)


def maskele(metin, kelimeler):
    for k in kelimeler:
        metin = re.sub(r"(?<!\w)" + re.escape(k) + r"(?!\w)", " ", metin)
    return metin


def virgul_nokta(metin):
    """Word'de düzeltilmiş metin: 8,10 -> 8.10 (tablo_hazirla ondalık virgüle çevirir)."""
    return re.sub(r"(?<=\d),(?=\d)", ".", metin)


def sayi_denetimi(paragraf, kaynak, ek=()):
    ks = set(SAYI.findall(kaynak)) | IZINLI | set(ek)
    return sorted({s for s in SAYI.findall(paragraf) if s not in ks})


# ---------------------------------------------------------------- yardımcılar
def hc(r, i):
    return r[i].strip() if i is not None and i < len(r) else ''


def p_of(c):
    return P_HUCRE.match(c.strip()).group(1).strip()


def yuzde(c):
    """'36 (32.7%)' -> '36 (%32.7)'"""
    return re.sub(r"\((\d+(?:\.\d+)?)%\)", r"(%\1)", c.strip())


def ga(c):
    return re.sub(r"\s*–\s*", "–", c.strip())


def ilk_sayi(c):
    m = re.search(r"-?\d+(?:\.\d+)?", c)
    return float(m.group()) if m else None


def liste(o):
    return o[0] if len(o) == 1 else ', '.join(o[:-1]) + ' ve ' + o[-1]


def etki_yaz(e):
    """'d=0.22 (-0.05–0.50); g=...' -> 'd=0.22, %95 GA -0.05–0.50'; 'OR=0.99 (0.56–1.75)' -> 'OR=0.99, %95 GA 0.56–1.75'"""
    e = e.split(';')[0].strip()
    m = re.match(r"^(.+?=\S+)\s*\((.+)\)$", e)
    return f"{m.group(1)}, %95 GA {ga(m.group(2))}" if m else e


def etiket_ad(ad, et):
    return et.get(ad, ad)


def deger_turu(c):
    t = hucre_coz(c)['tur']
    return {'ortalama ± standart sapma': 'ortalama ± SS', 'medyan (Ç1–Ç3)': 'medyan [Ç1–Ç3]', 'medyan (min–maks)': 'medyan [min–maks]'}[t]


def kp(c):
    """parantez içindeki parantez köşeli olur: '4.18 (2.37–8.03)' -> '4.18 [2.37–8.03]', '36 (%32.7)' -> '36 [%32.7]'"""
    return c.replace('(', '[').replace(')', ']')


def buyuk(s):
    """Cümle başı büyük harf; 'pH', 'eGFR' gibi içinde büyük harf olan ilk sözcüğe dokunulmaz (Türkçe i -> İ)."""
    if not s or not s[0].islower() or any(c.isupper() for c in s.split(' ')[0]):
        return s
    return {'i': 'İ', 'ı': 'I'}.get(s[0], s[0].upper()) + s[1:]


def grup_basliklari(bas, son):
    """['Kontrol (n=110)', ...] -> [('Kontrol', '110'), ...]"""
    out = []
    for h in bas[1:son]:
        m = re.match(r"^(.+?)\s*\(n=(\d+)\)$", h)
        out.append((m.group(1).strip(), m.group(2)) if m else (h, None))
    return out


def holm_cumlesi(holm, anlamli_adlar, et):
    if holm is None or not anlamli_adlar:
        return None
    if not holm:
        return "Holm yöntemiyle çoklu karşılaştırma düzeltmesi uygulandığında istatistiksel anlamlılık kararlarının hiçbiri değişmedi."
    return ("Holm yöntemiyle çoklu karşılaştırma düzeltmesi uygulandığında " + liste([etiket_ad(a, et) for a in holm])
            + " için gözlenen farklılık istatistiksel olarak anlamlı kalmadı.")


# ---------------------------------------------------------------- tanımlayıcı
def tanimlayici(kaynak, et, no):
    bas, govde = tablo_oku(kaynak)
    gr = grup_basliklari(bas, len(bas))
    top = next(((g, n) for g, n in gr if g.lower() == 'toplam'), None)
    alt = [(g, n) for g, n in gr if g.lower() != 'toplam' and n]
    if top and top[1]:
        c = f"Çalışmaya toplam {top[1]} katılımcı alındı"
        if alt:
            c += " (" + "; ".join(f"{g} grubunda {n}" for g, n in alt) + ")"
    elif alt:
        c = "Çalışmaya " + "; ".join(f"{g} grubunda {n}" for g, n in alt) + " katılımcı alındı"
    else:
        dur('tanimlayici.md başlığında n bilgisi okunamadı')
    return [c + f". Örneklemin tanımlayıcı özellikleri tabloda özetlendi (Tablo {no})."], 1


# ---------------------------------------------------------------- karşılaştırma
def karsilastirma(kaynak, et, no):
    bas, govde = tablo_oku(kaynak)
    if 'p' not in bas:
        dur('karşılaştırma tablosunda p sütunu yok')
    i_p = bas.index('p')
    i_ik = bas.index('Anlamlı ikili farklar') if 'Anlamlı ikili farklar' in bas else None
    i_e = next((i for i, h in enumerate(bas) if h.startswith('Etki büyüklüğü')), None)
    son = min(x for x in (i_p, i_ik, i_e) if x is not None)
    gr = grup_basliklari(bas, son)
    if len(gr) < 2:
        dur('karşılaştırma tablosunda en az iki grup sütunu olmalı')
    holm = holm_notu(kaynak)
    adlar_g = [g for g, _ in gr]
    giris = (liste([f"{g} (n={n})" if n else g for g, n in gr]) + " grupları karşılaştırıldı" + f" (Tablo {no}).")
    P, degil, anl_adlar = [giris], [], []
    for o in satirlari_grupla(govde):
        r = o['satir']
        ad_ham = r[0].strip()
        ad = etiket_ad(ad_ham, et)
        pc = hc(r, i_p)
        if not pc or pc in TIRE:
            continue
        p = p_of(pc)
        e = etki_yaz(hc(r, i_e)) if i_e is not None and hc(r, i_e) not in TIRE else ''
        ist = '; '.join(x for x in (e, p_yaz(p)) if x)
        if not p_anlamli(p):
            degil.append(f"{ad} ({ist})")
            continue
        anl_adlar.append(ad_ham)
        if o['alt']:  # kategorik
            parca = []
            for a in o['alt']:
                hucreler = [yuzde(hc(a, j + 1)) for j in range(len(gr))]  # cümle içinde, parantez dışında
                parca.append(f"{a[0]}: " + ", ".join(f"{g} grubunda {h}" for g, h in zip(adlar_g, hucreler)))
            P.append(f"{ad} dağılımı gruplar arasında farklılık gösterdi ({ist}). " + "; ".join(parca) + ".")
            continue
        vals = [kp(hc(r, j + 1)) for j in range(len(gr))]
        tur = deger_turu(hc(r, 1))
        vs = [ilk_sayi(v) for v in vals]
        if len(gr) == 2:
            if vs[0] is not None and vs[1] is not None and vs[0] != vs[1]:
                yi, di = (1, 0) if vs[1] > vs[0] else (0, 1)
                c = (f"{ad} değeri {adlar_g[yi]} grubunda {adlar_g[di]} grubuna göre daha yüksekti "
                     f"({tur}: {vals[yi]} ve {vals[di]}; {ist}).")
            else:
                c = f"{ad} değeri gruplar arasında farklılık gösterdi ({tur}: " + " ve ".join(vals) + f"; {ist})."
        else:
            c = (f"{ad} değeri gruplar arasında farklılık gösterdi ({ist}; {tur}: "
                 + "; ".join(f"{g} {v}" for g, v in zip(adlar_g, vals)) + ").")
            ik = hc(r, i_ik)
            if ik and ik not in TIRE:
                if ik.lower() == 'yok':
                    c += " İkili karşılaştırmalarda hiçbir grup çifti arasında istatistiksel olarak anlamlı fark saptanmadı."
                else:
                    ciftler = [x.strip().replace('–', ' ile ', 1) for x in ik.split(',')]
                    c += " İkili karşılaştırmalarda istatistiksel olarak anlamlı fark " + liste(ciftler) + " arasında saptandı."
        P.append(c)
    if degil:
        P.append(liste(degil) + " bakımından gruplar arasında istatistiksel olarak anlamlı fark saptanmadı.")
    h = holm_cumlesi(holm, anl_adlar, et)
    if h:
        P.append(h)
    return P, 1


# ---------------------------------------------------------------- korelasyon
def korelasyon(kaynak, et, no):
    bas, govde = tablo_oku(kaynak)
    i_n, i_k, i_p = bas.index('n'), bas.index('Katsayı'), bas.index('p')
    lej = lejant_oku(kaynak)
    holm = holm_notu(kaynak)
    P = [f"Değişken çiftleri arasındaki ilişki korelasyon analiziyle incelendi (Tablo {no})."]
    degil, anl = [], []
    for r in govde:
        mp = P_HUCRE.match(hc(r, i_p))
        p, harf = mp.group(1).strip(), mp.group(2)[:1]
        k = hc(r, i_k)
        if p in TIRE or k in TIRE:
            continue
        sm = re.search(r"katsayı:\s*(\S+?)\)", (lej.get(harf) or {}).get('test', '') or '')
        sim = sm.group(1) if sm else 'r'
        x, _, y = r[0].partition(' – ')
        ist = f"{sim}={k}; n={hc(r, i_n)}; {p_yaz(p)}"
        if p_anlamli(p):
            anl.append(r[0])
            yon = 'negatif' if k.startswith('-') else 'pozitif'
            P.append(f"{etiket_ad(x.strip(), et)} ile {etiket_ad(y.strip(), et)} arasında {yon} yönde korelasyon saptandı ({ist}).")
        else:
            degil.append(f"{etiket_ad(x.strip(), et)} ile {etiket_ad(y.strip(), et)} ({ist})")
    if degil:
        P.append(("Şu çiftlerde istatistiksel olarak anlamlı korelasyon saptanmadı: " if len(degil) > 1 else "")
                 + "; ".join(degil) + (" arasında istatistiksel olarak anlamlı korelasyon saptanmadı." if len(degil) == 1 else "."))
    h = holm_cumlesi(holm, anl, et)
    if h:
        P.append(h)
    return P, 1


# ---------------------------------------------------------------- regresyon / lojistik / Cox katsayıları
def katsayilar(bas, govde, et, i_tah, i_ga, i_p, sembol):
    """[(gorunen, kat, ref, tahmin, ga, p, b)] — sabit atlanır."""
    i_b = bas.index('B')
    out = []
    for o in satirlari_grupla(govde):
        r = o['satir']
        ad = r[0].strip()
        if ad.lower().startswith('sabit'):
            continue
        mr = REG_REF.match(ad)
        if o['alt'] or mr:
            if not mr:
                dur(f'{ad}: kategorik değişkende (ref: ...) yok; tablo elle değiştirilmiş olabilir')
            kat, ref = etiket_ad(mr.group(1).strip(), et), mr.group(2).strip()
            for a in o['alt']:
                out.append((a[0].strip(), kat, ref, hc(a, i_tah), ga(hc(a, i_ga)), p_of(hc(a, i_p)), hc(a, i_b)))
        else:
            out.append((etiket_ad(ad, et), None, None, hc(r, i_tah), ga(hc(r, i_ga)), p_of(hc(r, i_p)), hc(r, i_b)))
    return out


def kats_cumleleri(K, sembol, artis, azalis, ozne_surekli, notr):
    """artis/azalis: anlamlı katsayının yönüne göre yüklem; B tabloda 0.000 görünüyorsa yön yazılmaz (notr)."""
    P, degil = [], []
    for ad, kat, ref, t, g, p, b in K:
        if t in TIRE or p in TIRE:
            continue
        gor = f"{kat}: {ad}" if kat else ad
        ist = f"{sembol}={t}" + (f", %95 GA {g}" if g not in TIRE else "") + f"; {p_yaz(p)}"
        if not p_anlamli(p):
            degil.append(f"{gor} ({ist})")
            continue
        bf = ilk_sayi(b.replace('−', '-')) or 0.0
        yuk = artis if bf > 0 else azalis if bf < 0 else notr
        if kat:
            P.append(f"{kat} değişkeninde {ad} düzeyi, {ref} düzeyiyle karşılaştırıldığında {yuk} ({ist}).")
        else:
            P.append(f"Modeldeki diğer değişkenler sabit tutulduğunda {ozne_surekli.format(ad=ad)} {yuk} ({ist}).")
    return P, degil


def regresyon(kaynak, et, no):
    bas, govde = tablo_oku(kaynak)
    mb, mm = REG_BV.search(kaynak), REG_MODEL.search(kaynak)
    if not mb or not mm:
        dur("regresyon tablosunda '**Bağımlı değişken: ...**' ya da 'Model:' satırı yok")
    bv = etiket_ad(mb.group(1), et)
    r2, r2d, df1, df2, F, pis, pd_, n = mm.groups()
    pm = ('<' + pd_) if pis == '<' else pd_
    P = [f"{bv} ile açıklayıcı değişkenler arasındaki ilişki çoklu doğrusal regresyonla incelendi (n={n}; Tablo {no}). "
         f"Model {'istatistiksel olarak anlamlıydı' if p_anlamli(pm) else 'istatistiksel olarak anlamlı değildi'} "
         f"(F({df1}, {df2})={F}; {p_yaz(pm)}; R²={r2}; düzeltilmiş R²={r2d})."]
    K = katsayilar(bas, govde, et, bas.index('B'), next(i for i, h in enumerate(bas) if 'GA' in h), bas.index('p'), 'B')
    c, degil = kats_cumleleri(K, 'B', f"{bv} değerinde artışla ilişkiliydi", f"{bv} değerinde azalmayla ilişkiliydi",
                              "{ad} değerindeki bir birimlik artış", f"{bv} ile ilişkiliydi")
    P += c
    if degil:
        P.append(liste(degil) + f" ile {bv} arasında istatistiksel olarak anlamlı ilişki saptanmadı.")
    return P, 1


def lojistik(kaynak, et, no):
    bas, govde = tablo_oku(kaynak)
    mb, mm = LOJ_BV.search(kaynak), LOJ_MODEL.search(kaynak)
    if not mb or not mm:
        dur("lojistik tablosunda '**Bağımlı değişken: ...** (olay: ...; referans: ...)' ya da 'Model:' satırı yok")
    bv, olay, refb = etiket_ad(mb.group(1), et), mb.group(2).strip(), mb.group(3).strip()
    g = mm.groups()
    df, ki, pis, pd_, _m2, cs, ng, hl_df, hl_ki, hl_is, hl_d, _dogru, n, n_olay = g
    pm = ('<' + pd_) if pis == '<' else pd_
    c = (f"{bv} değişkeninde {olay} durumuyla ilişkili değişkenler ikili lojistik regresyonla incelendi "
         f"(n={n}; {olay} n={n_olay}; referans: {refb}; Tablo {no}). "
         f"Model {'istatistiksel olarak anlamlıydı' if p_anlamli(pm) else 'istatistiksel olarak anlamlı değildi'} "
         f"(χ²({df})={ki}; {p_yaz(pm)}; Nagelkerke R²={ng})")
    if hl_df:
        hp = ('<' + hl_d) if hl_is == '<' else hl_d
        c += f"; Hosmer-Lemeshow testi χ²({hl_df})={hl_ki}, {p_yaz(hp)}"
    P = [c + "."]
    K = katsayilar(bas, govde, et, bas.index('OR'), next(i for i, h in enumerate(bas) if 'GA' in h), bas.index('p'), 'OR')
    cc, degil = kats_cumleleri(K, 'OR', f"{olay} durumu için daha yüksek odds ile ilişkiliydi",
                               f"{olay} durumu için daha düşük odds ile ilişkiliydi", "{ad} değerindeki bir birimlik artış",
                               f"{olay} durumu ile ilişkiliydi")
    P += cc
    if degil:
        P.append(liste(degil) + f" ile {olay} durumu arasında istatistiksel olarak anlamlı ilişki saptanmadı.")
    return P, 1


# ---------------------------------------------------------------- eşleştirilmiş
def eslestirilmis(kaynak, et, no):
    bas, govde = tablo_oku(kaynak)
    i_n, i_p = bas.index('n'), bas.index('p')
    i_f = bas.index('Fark (%95 GA)') if 'Fark (%95 GA)' in bas else None
    i_ik = bas.index('Anlamlı ikili farklar') if 'Anlamlı ikili farklar' in bas else None
    i_e = bas.index('Etki büyüklüğü') if 'Etki büyüklüğü' in bas else None
    son = min(x for x in (i_f, i_ik, i_e, i_p) if x is not None)
    zam = bas[2:son]
    holm = holm_notu(kaynak)
    P = [f"{liste(zam)} ölçümleri aynı katılımcılarda karşılaştırıldı (Tablo {no})."]
    degil, anl = [], []
    for o in satirlari_grupla(govde):
        r = o['satir']
        ad_ham = r[0].strip()
        ad = etiket_ad(ad_ham, et)
        pc = hc(r, i_p)
        if not pc or pc in TIRE:
            continue
        p = p_of(pc)
        e = etki_yaz(hc(r, i_e)) if i_e is not None and hc(r, i_e) not in TIRE else ''
        n = hc(r, i_n)
        ist = '; '.join(x for x in (e, p_yaz(p), f"n={n}" if n else '') if x)
        if not p_anlamli(p):
            degil.append(f"{ad} ({ist})")
            continue
        anl.append(ad_ham)
        if o['alt']:
            parca = [f"{a[0]}: " + ", ".join(f"{z} {yuzde(hc(a, 2 + j))}" for j, z in enumerate(zam)) for a in o['alt']]
            P.append(f"{ad} dağılımı zamanlar arasında farklılık gösterdi ({ist}). " + "; ".join(parca) + ".")
            continue
        vals = [kp(hc(r, 2 + j)) for j in range(len(zam))]
        tur = deger_turu(hc(r, 2))
        if len(zam) == 2 and i_f is not None:
            f = hc(r, i_f)
            fs = ilk_sayi(f)
            mf = re.match(r"^(-?[\d.]+)\s*\((.+)\)$", f)
            fark = (f"ortalama fark {mf.group(1)}, %95 GA {ga(mf.group(2))}" if tur.startswith('ortalama')
                    else f"farkın medyanı {mf.group(1)}, Ç1–Ç3 {ga(mf.group(2))}") if mf else kp(f)
            yon = 'daha düşüktü' if fs is not None and fs < 0 else 'daha yüksekti' if fs else 'farklılık gösterdi'
            P.append(f"{ad} değeri {zam[1]} ölçümünde {zam[0]} ölçümüne göre {yon} ({tur}: {vals[1]} ve {vals[0]}; {fark}; {ist}).")
        else:
            c = (f"{ad} değeri zamanlar arasında farklılık gösterdi ({ist}; {tur}: "
                 + "; ".join(f"{z} {v}" for z, v in zip(zam, vals)) + ").")
            ik = hc(r, i_ik)
            if ik and ik not in TIRE:
                if ik.lower() == 'yok':
                    c += " İkili karşılaştırmalarda hiçbir zaman çifti arasında istatistiksel olarak anlamlı fark saptanmadı."
                else:
                    c += (" İkili karşılaştırmalarda istatistiksel olarak anlamlı fark "
                          + liste([x.strip().replace('–', ' ile ', 1) for x in ik.split(',')]) + " arasında saptandı.")
            P.append(c)
    if degil:
        P.append(liste(degil) + " için zamanlar arasında istatistiksel olarak anlamlı fark saptanmadı.")
    h = holm_cumlesi(holm, anl, et)
    if h:
        P.append(h)
    return P, 1


# ---------------------------------------------------------------- ROC
def roc(kaynak, et, no):
    bas, govde = tablo_oku(kaynak)
    if not TY.roc_mu(bas):
        dur('ROC tablosu beklenen düzende değil')
    ix = {g: bas.index(g) for g in ('n (pozitif/negatif)', 'AUC (%95 GA)', 'p', 'Kesim noktası', 'Duyarlılık (%)', 'Özgüllük (%)', 'PPV (%)', 'NPV (%)')}
    mp_ = re.search(r"^Pozitif durum:\s*(.+?)\s*=\s*(.+?)\.", kaynak, re.M)
    if not mp_:
        dur("ROC tablosunda 'Pozitif durum: ...' satırı yok")
    durum, poz = mp_.group(1).strip(), mp_.group(2).strip()
    hb, hk = holm_satiri(kaynak, 'belirteç'), holm_satiri(kaynak, 'karşılaştırma')
    P = [f"Belirteçlerin {durum} durumunu ({poz}) ayırt etme performansı ROC analiziyle değerlendirildi (Tablo {no})."]
    for r in govde:
        ad = r[0].strip()
        h = lambda g: hc(r, ix[g])
        m = re.match(r"^(-?[\d.]+)\s*\((.*)\)$", h('AUC (%95 GA)'))
        auc, g_ = m.group(1), m.group(2).strip()
        p = p_of(h('p'))
        c = (f"{ad} için AUC {auc} idi (" + (f"%95 GA {ga(g_)}; " if g_ not in TIRE else "") + f"{p_yaz(p)}; pozitif/negatif n={h('n (pozitif/negatif)')}).")
        if p_anlamli(p) and float(auc) >= 0.5:
            c += (f" Youden indeksine göre belirlenen {h('Kesim noktası')} kesim değerinde duyarlılık %{h('Duyarlılık (%)')}, "
                  f"özgüllük %{h('Özgüllük (%)')}, pozitif kestirim değeri %{h('PPV (%)')} ve negatif kestirim değeri %{h('NPV (%)')} bulundu.")
            if hb and ad in hb:
                c += " Holm yöntemiyle çoklu karşılaştırma düzeltmesi uygulandığında bu sonuç istatistiksel olarak anlamlı kalmadı."
        elif p_anlamli(p):
            c += " AUC değeri 0.5 değerinin altındaydı; ayırım, tabloda belirtilen yönün tersine gerçekleşti."
        else:
            c += " AUC değerinin 0.5 değerinden farkı istatistiksel olarak anlamlı değildi."
        P.append(c)
    kul = 1
    t2 = ikinci_tablo(kaynak, 'Karşılaştırma')
    if t2:
        P.append(YENI)
    if t2:
        b2, g2 = t2
        kul = 2
        an, de = [], []
        for r in g2:
            p = p_of(hc(r, b2.index('p')))
            m = re.match(r"^(-?[\d.]+)\s*\((.*)\)$", hc(r, b2.index('AUC farkı (%95 GA)')))
            s = f"{r[0].strip()} (fark {m.group(1)}, %95 GA {ga(m.group(2))}; {p_yaz(p)})" if m else f"{r[0].strip()} ({p_yaz(p)})"
            if p_anlamli(p) and not (hk and r[0].strip() in hk):
                an.append(s)
            elif p_anlamli(p):
                an.append(s[:-1] + "; Holm düzeltmesi sonrasında istatistiksel olarak anlamlı değil)")
            else:
                de.append(s)
        n2 = hc(g2[0], b2.index('n (pozitif/negatif)')) if g2 else ''
        c = f"AUC değerleri, tüm belirteçleri olan katılımcılarda (pozitif/negatif n={n2}) DeLong testiyle karşılaştırıldı (Tablo {no + 1})."
        if an:
            c += " AUC farkı istatistiksel olarak anlamlı bulunan çiftler: " + "; ".join(an) + "."
        if de:
            c += " AUC farkı istatistiksel olarak anlamlı bulunmayan çiftler: " + "; ".join(de) + "."
        P.append(c)
    return P, kul


# ---------------------------------------------------------------- sağkalım
BIRIM_EK = {'ay': 'ayda', 'gün': 'günde', 'hafta': 'haftada', 'yıl': 'yılda'}


def sagkalim(kaynak, et, no):
    bas, govde = tablo_oku(kaynak)
    if not TY.sagkalim_mu(bas):
        dur('sağkalım tablosu beklenen düzende değil')
    ma = SK_ALT.search(kaynak)
    if not ma:
        dur("sağkalım tablosunda 'Sağkalım Kaplan-Meier yöntemiyle kestirilmiştir. Olay: ...' satırı yok")
    olay_d, olay_k, sure = ma.group(1).strip(), ma.group(2).strip(), ma.group(3).strip()
    mb = re.search(r"\(([^()]+)\)\s*$", sure)
    birim = mb.group(1).strip().lower() if mb else None
    i_n, i_o, i_m = bas.index('n'), bas.index('Olay, n (%)'), bas.index('Medyan sağkalım (%95 GA)')
    zam = [(i, re.match(r"^Sağkalım t=([\d.]+),", h).group(1)) for i, h in enumerate(bas) if h.startswith('Sağkalım t=')]
    gruplu = 'p' in bas
    gad = bas[0]
    P = []
    c = (f"Kaplan-Meier yöntemiyle kestirilen sağkalım {gad} gruplarına göre incelendi" if gruplu else "Sağkalım Kaplan-Meier yöntemiyle kestirildi")
    c += f" (olay: {olay_d} = {olay_k}; Tablo {no})."
    olaylar = []
    for r in govde:
        mo = re.match(r"^(\d+) \(", hc(r, i_o))
        olaylar.append((r[0].strip(), hc(r, i_n), mo.group(1) if mo else hc(r, i_o)))
    if gruplu:
        c += " İzlem süresince " + ", ".join(f"{g} grubunda ({n} katılımcı) {o} olay" for g, n, o in olaylar) + " gözlendi."
    else:
        c += f" İzlem süresince {olaylar[0][1]} katılımcıda {olaylar[0][2]} olay gözlendi."
    P.append(c)
    med, ulasilmadi = [], []
    for r in govde:
        g = r[0].strip()
        m = hc(r, i_m)
        if m.startswith('Ulaşılmadı'):
            ulasilmadi.append(g)
            continue
        mm = re.match(r"^([\d.]+)\s*\((.*)\)$", m)
        if mm:
            birim_s = f" {birim}" if birim else ""
            med.append((f"{g} grubunda " if gruplu else "") + f"{mm.group(1)}{birim_s}"
                       + (f" (%95 GA {ga(mm.group(2))})" if mm.group(2).strip() not in TIRE else ""))
    c = ""
    if med:
        c = "Medyan sağkalım " + "; ".join(med) + " idi."
    if ulasilmadi:
        c += (" " if c else "") + (liste(ulasilmadi) + " grubunda" if gruplu else "Örneklemde") + " sağkalım olasılığı izlem süresince 0.5 değerinin altına inmediği için medyan sağkalıma ulaşılmadı."
    if zam:
        zs = []
        for i, z in zam:
            ne = (f"{z}. {BIRIM_EK[birim]}" if birim in BIRIM_EK else f"t={z} zamanında")
            parc = []
            for r in govde:
                mz = re.match(r"^([\d.]+)\s*\((.*)\)$", hc(r, i))
                if mz:
                    parc.append((f"{r[0].strip()} grubunda " if gruplu else "") + f"%{mz.group(1)}"
                                + (f" (%95 GA {ga(mz.group(2))})" if mz.group(2).strip() not in TIRE else ""))
            if parc:
                zs.append(f"{ne} " + ", ".join(parc))
        c += (" " if c else "") + "Kestirilen sağkalım " + "; ".join(zs) + " idi."
    if gruplu:
        p = p_of(hc(govde[0], bas.index('p')))
        ml = SK_LR.search(kaynak)
        ist = (f"log-rank χ²({ml.group(1)})={ml.group(2)}; " if ml else "") + p_yaz(p)
        if len(govde) > 2:
            ist = "genel karşılaştırma; " + ist
        c += (" " if c else "") + (f"Sağkalım {gad} grupları arasında farklılık gösterdi ({ist})." if p_anlamli(p)
                                   else f"Sağkalım bakımından {gad} grupları arasında istatistiksel olarak anlamlı fark saptanmadı ({ist}).")
    if c:
        P.append(c)
    kul = 1
    t2 = ikinci_tablo(kaynak, 'Değişken')
    if t2:
        kul = 2
        P.append(YENI)
        b2, g2 = t2
        mm = COX_MODEL.search(kaynak)
        if not mm:
            dur("Cox tablosunda 'Model: χ²(..)=.., p..; −2LL=..; n=.. (olay ..)' satırı yok")
        df, ki, pis, pd_, n, n_ol = mm.groups()
        pm = ('<' + pd_) if pis == '<' else pd_
        c = (f"Cox orantılı hazard modeli (n={n}; {n_ol} olay; Tablo {no + 1}) "
             f"{'istatistiksel olarak anlamlıydı' if p_anlamli(pm) else 'istatistiksel olarak anlamlı değildi'} (χ²({df})={ki}; {p_yaz(pm)}).")
        notlar = ' '.join(l for l in kaynak.splitlines() if l.startswith('>'))
        if 'Hiçbir parametrede ihlal bulgusu' in notlar:
            c += " Orantılı hazard varsayımına ilişkin ihlal bulgusu saptanmadı."
        mi = re.search(r"Varsayımın ihlal edildiğini düşündüren \(p<0\.05\):\s*(.+?)\. Bu değişkenlerin", notlar)
        if mi:
            c += (f" Orantılı hazard varsayımı {mi.group(1)} için sağlanmadı (zamana bağlı terim p<0.05); bu değişkenlerin "
                  "hazard oranları izlem süresince sabit olmayabilir.")
        P.append(c)
        K = katsayilar(b2, g2, et, b2.index('HR'), next(i for i, h in enumerate(b2) if 'GA' in h), b2.index('p'), 'HR')
        cc, degil = kats_cumleleri(K, 'HR', "daha yüksek olay hazard'ı ile ilişkiliydi", "daha düşük olay hazard'ı ile ilişkiliydi",
                                   "{ad} değerindeki bir birimlik artış", "olay hazard'ı ile ilişkiliydi")
        P += cc
        if degil:
            P.append(liste(degil) + " ile olay hazard'ı arasında istatistiksel olarak anlamlı ilişki saptanmadı.")
    return P, kul


def paragraflar(cumleler):
    """Bir analizin cümleleri tek paragrafta birleşir; YENI ikinci tabloya (Cox, ROC karşılaştırması) yeni paragraf açar."""
    out, cur = [], []
    for c in cumleler + [YENI]:
        if c is YENI:
            if cur:
                out.append(' '.join(buyuk(x) for x in cur))
            cur = []
        else:
            cur.append(c)
    return out


YAZICI = {'tanimlayici': tanimlayici, 'karsilastirma': karsilastirma, 'korelasyon': korelasyon, 'regresyon': regresyon,
          'lojistik': lojistik, 'eslestirilmis': eslestirilmis, 'roc': roc, 'sagkalim': sagkalim}


def kaynak_yolu(C, sec):
    tur, _, kl = sec.partition('/')
    if tur not in TURLER or not kl:
        dur(f"--sec öğesi '<tür>/<klasör>' olmalı (tür: {', '.join(TURLER)}): {sec}")
    f = os.path.join(C, tur, kl, 'tanimlayici.md' if tur == 'tanimlayici' else 'tablo.md')
    if not os.path.isfile(f):
        dur(f'{sec}: tablo yok ({f}); önce ilgili analiz çalıştırılmalı')
    return tur, f


def sekil_eksikleri(C, secim):
    """Secilen analizlerden, eklentinin cizebildigi ama henuz cizilmemis sekiller: [(secim, [sekil turu...])]"""
    kutu_var = bool(glob.glob(os.path.join(C, 'kutu', '*', 'sekil_kutu_*.png')))
    out = []
    for s in secim:
        tur, _, kl = s.partition('/')
        d = os.path.join(C, tur, kl)
        var = lambda kalip: bool(glob.glob(os.path.join(d, kalip)))
        t = io.open(os.path.join(d, 'tanimlayici.md' if tur == 'tanimlayici' else 'tablo.md'), encoding='utf-8').read()
        kat = bool(re.search(r'\| \d+ \(\d+(?:\.\d+)?%\) \|', t))
        say = bool(re.search(r'\d ± \d|\| -?\d+\.\d+ \(-?\d+\.\d+–-?\d+\.\d+\) \|', t))
        e = []
        if tur in ('tanimlayici', 'karsilastirma') and say and not kutu_var:
            e.append('kutu grafiği (sayısal değişkenler)')
        if tur == 'karsilastirma' and kat and not var('sekil_cubuk_*.png'):
            e.append('yüzde çubuk grafiği (kategorik değişkenler)')
        if tur == 'korelasyon' and not var('sekil_sacilim_*.png'):
            e.append('saçılım grafiği')
        if tur == 'lojistik' and not var('sekil_orman*.png'):
            e.append('OR orman grafiği')
        if tur == 'eslestirilmis':
            if say and not var('sekil_profil_*.png'):
                e.append('önce-sonra grafiği (sayısal ölçümler)')
            if kat and not var('sekil_cubuk_*.png'):
                e.append('yüzde çubuk grafiği (kategorik ölçümler)')
        if tur == 'roc' and not var('sekil_roc*.png'):
            e.append('ROC eğrisi')
        if tur == 'sagkalim':
            if not var('sekil_km*.png'):
                e.append('Kaplan-Meier eğrisi')
            if os.path.isfile(os.path.join(d, 'cox.json')) and not var('sekil_orman*.png'):
                e.append('HR orman grafiği')
        if e:
            out.append((s, e))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('proje')
    ap.add_argument('--sec', required=True, help='virgülle ayrılmış <tür>/<klasör> listesi; belge bu sırayla yazılır')
    ap.add_argument('--plan')
    ap.add_argument('--ilk-tablo', type=int, default=1, dest='ilk')
    ap.add_argument('--cikti')
    ap.add_argument('--docx-yok', action='store_true')
    ap.add_argument('--denetle')
    a = ap.parse_args()
    P_ = os.path.abspath(a.proje)
    C = os.path.join(P_, '_calisma')
    if not os.path.isdir(C):
        dur(f'_calisma klasörü yok: {C}')
    plan = a.plan or os.path.join(C, 'kontrol', 'plan.json')
    et = etiketleri_yukle(plan) if os.path.isfile(plan) else {}
    secim = [s.strip() for s in a.sec.split(',') if s.strip()]
    if len(set(secim)) != len(secim):
        dur('--sec listesinde aynı analiz iki kez var')
    kaynaklar = [(s,) + kaynak_yolu(C, s) for s in secim]
    no = a.ilk
    bolumler, harita, tablo_nolar = [], [], set()
    for s, tur, f in kaynaklar:
        kaynak = io.open(f, encoding='utf-8').read()
        try:
            P, kul = YAZICI[tur](kaynak, et, no)
        except (AttributeError, ValueError, IndexError, KeyError, StopIteration, TypeError) as e:
            dur(f'{s}: tablo beklenen düzende değil ({type(e).__name__}: {e}); tablo elle değiştirilmiş ya da eski bir sürümle '
                'üretilmiş olabilir, ilgili analiz yeniden çalıştırılmalı')
        P = paragraflar(P)
        nolar = [str(no + i) for i in range(kul)]
        harita.append((s, nolar))
        tablo_nolar |= set(nolar)
        bolumler.append((s, kaynak, P))
        no += kul
    if a.denetle:
        metin = virgul_nokta(io.open(a.denetle, encoding='utf-8').read())
        birlesik = '\n'.join(k for _, k, _ in bolumler) + ' ' + ' '.join(et.values())
        yab = sayi_denetimi(metin, birlesik, tablo_nolar | {str(i) for i in range(a.ilk, no)})
        dil = list(dict.fromkeys(dil_denetimi(maskele(metin, maske_kelimeleri(birlesik, et)))))
        for s in yab:
            print('SAYI: tablolarda yok: ' + s)
        for ifade, neden in dil:
            print('DIL: "%s" -> %s' % (ifade, neden))
        print('DENETIM %s' % ('GECTI' if not yab and not dil else 'KALDI'))
        sys.exit(0 if not yab and not dil else 1)
    sorun = []
    for s, kaynak, P in bolumler:
        k_ = kaynak + ' ' + ' '.join(et.values())
        for par in P:
            for x in sayi_denetimi(par, k_, tablo_nolar):
                sorun.append(f'SAYI ({s}): "{x}" kaynak tabloda yok: {par[:90]}')
    metin = '## Bulgular\n\n' + '\n\n'.join(buyuk(par) for _, _, P in bolumler for par in P) + '\n'
    mk = maske_kelimeleri('\n'.join(k for _, k, _ in bolumler), et)
    for ifade, neden in dict.fromkeys(dil_denetimi(maskele(metin, mk))):
        sorun.append(f'DIL: "{ifade}" -> {neden}')
    if sorun:
        print('\n'.join(sorun))
        print('DURDURULDU: denetim kaldı, belge yazılmadı')
        sys.exit(1)
    out = os.path.abspath(a.cikti) if a.cikti else os.path.join(C, 'bulgular')
    os.makedirs(out, exist_ok=True)
    md = os.path.join(out, 'bulgular.md')
    io.open(md, 'w', encoding='utf-8').write(metin)
    io.open(os.path.join(out, 'secim.json'), 'w', encoding='utf-8').write(
        json.dumps({'sec': secim, 'ilk_tablo': a.ilk, 'tablolar': {s: n for s, n in harita}}, ensure_ascii=False, indent=1))
    print(metin)
    print('Yazıldı: ' + md + ' (sayı ve dil denetimi geçti)')
    print('TABLO NUMARALARI: ' + '; '.join(f"{s} -> Tablo {', '.join(n)}" for s, n in harita))
    yapilan = []
    for tur in TURLER:
        for f in sorted(glob.glob(os.path.join(C, tur, '*', 'tanimlayici.md' if tur == 'tanimlayici' else 'tablo.md'))):
            yapilan.append(f"{tur}/{os.path.basename(os.path.dirname(f))}")
    disari = [x for x in yapilan if x not in secim]
    if disari:
        print('SECILMEYEN ANALIZLER (belgede yok): ' + ', '.join(disari)
              + '. Hipotez planındaki bir analiz bilerek dışarıda bırakıldıysa bu, yayında gerekçesiyle belirtilmelidir.')
    eks = sekil_eksikleri(C, secim)
    if eks:
        print('SEKLI OLMAYAN ANALIZLER: ' + '; '.join('%s: %s' % (s, ', '.join(e)) for s, e in eks)
              + '. Araştırmacıya çizilmesini isteyip istemediği sorulmalı (/biyoistatistik:grafik).')
    if not a.docx_yok:
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tablo_hazirla.py'), md, '--metin',
                            '--cikti', out, '--ad', 'bulgular'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env=dict(os.environ, PYTHONIOENCODING='utf-8'))
        print(r.stdout.decode('utf-8', 'replace').strip())
        if r.returncode:
            print('HATA: Word dosyası üretilemedi (tablo_hazirla çıkış %d)' % r.returncode)
            sys.exit(2)


if __name__ == '__main__':
    main()

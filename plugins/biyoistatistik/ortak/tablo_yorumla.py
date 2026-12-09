#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tablo.md -> yorum.md

Doğrulanmış tablodaki GÖRÜNEN değerlerden Türkçe bulgular metni üretir.
Metindeki her sayı kaynak tabloda bulunmak zorundadır (sayı denetimi);
denetim başarısızsa yorum.md yazılmaz ve çıkış kodu 1 olur.

Karşılaştırma tablosu düzeni: | Değişken | Grup1 (n=..) | ... | [Anlamlı ikili farklar] | Etki büyüklüğü | p |
- p hücresindeki üst simge harf (ᵃ, ᵇ, ...) tablo altındaki dipnotla eşleşir:
  "ᵃ <test> [(ikili karşılaştırma: ...)]; değerler <değer türü>."
- Tablodaki p değerleri düzeltilmemiştir; anlamlılık p < 0.05 ile değerlendirilir.
- Holm sonucu araştırmacı notundan okunur ("Holm düzeltmesinden sonra anlamlılığını
  yitiren: ..." / "... anlamlılık kararı değişen değişken yoktur"); not yoksa metin
  bunu açıkça belirtir.
Eski düzen (Test / p (Holm) sütunları) artık desteklenmez.
"""
import argparse
import json
import re
import sys
from pathlib import Path

NBSP = "&nbsp;"
UST_HARF = "ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ"
P_HUCRE = re.compile(rf"^(.*?)\s*([{UST_HARF}]*)$")
LEJANT = re.compile(rf"^([{UST_HARF}])\s+(.+?)\s*$")
IZINLI = {"0.05", "95"}
SAYI = re.compile(r"\d+(?:\.\d+)?")
TIRE = {"", "–", "-", "—"}


def hata(msj):
    print("HATA: " + msj, file=sys.stderr)
    sys.exit(2)


# ---------------------------------------------------------------- etiketler
def etiketleri_yukle(plan_yolu):
    """plan.json içinden {ad: etiket} eşlemesi (yapıdan bağımsız arama)."""
    if not plan_yolu:
        return {}
    try:
        veri = json.loads(Path(plan_yolu).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        hata(f"plan okunamadı: {e}")
    es = {}

    def gez(o):
        if isinstance(o, dict):
            ad = next((o[k] for k in ("spss_ad", "ad", "isim", "name", "degisken") if isinstance(o.get(k), str)), None)
            et = next((o[k] for k in ("etiket", "baslik", "label") if isinstance(o.get(k), str)), None)
            if ad and et:
                es[ad] = et
            for v in o.values():
                gez(v)
        elif isinstance(o, list):
            for v in o:
                gez(v)

    gez(veri)
    return es


# ---------------------------------------------------------------- tablo
def tablo_oku(metin):
    bas, govde = None, []
    for l in metin.splitlines():
        s = l.strip()
        if s.startswith("|"):
            hs = s.strip("|").split("|")
            if bas is None:
                bas = [h.strip() for h in hs]
                continue
            if all(re.fullmatch(r"\s*:?-+:?\s*", h) for h in hs):
                continue
            satir = [h.strip() for h in hs]
            # girinti: &nbsp; ya da (markdown hücre boşluğu dışında) 2+ boşluk
            if not satir[0].startswith(NBSP) and re.match(r"^ ? {2,}\S", hs[0]):
                satir[0] = NBSP + satir[0]
            govde.append(satir)
        elif bas is not None and govde:
            break
    if bas is None:
        hata("girdide tablo bulunamadı")
    return bas, govde


def satirlari_grupla(govde):
    """Değişken satırı + girintili alt satırlar."""
    ogeler = []
    for r in govde:
        if r[0].startswith(NBSP):
            if not ogeler:
                continue
            ogeler[-1]["alt"].append([r[0].replace(NBSP, "").strip()] + r[1:])
        else:
            ogeler.append({"satir": r, "alt": []})
    return ogeler


def p_anlamli(s):
    s = s.strip()
    if s.startswith("<"):
        return True
    try:
        return float(s) < 0.05
    except ValueError:
        return False


def p_yaz(s, ad="p"):
    s = s.strip()
    return f"{ad}{s}" if s.startswith("<") else f"{ad}={s}"


def hucre_coz(c):
    c = c.strip()
    m = re.match(r"^(.*?)\s*\(n=(\d+)\)$", c)
    deger, n = (m.group(1).strip(), m.group(2)) if m else (c, None)
    if "±" in deger:
        tur = "ortalama ± standart sapma"
    elif "†" in deger:
        tur = "medyan (min–maks)"
    else:
        tur = "medyan (Ç1–Ç3)"
    deger = deger.replace("†", "").strip()
    ilk = re.match(r"-?\d+(?:\.\d+)?", deger)
    return {"deger": deger, "n": n, "tur": tur, "ilk": float(ilk.group()) if ilk else None}


def liste_yaz(ogeler):
    return ogeler[0] if len(ogeler) == 1 else ", ".join(ogeler[:-1]) + " ve " + ogeler[-1]


# ---------------------------------------------------------------- dipnot / Holm notu
def lejant_oku(metin):
    """{harf: {test, ikili, degerler}} — 'ᵃ Test (ikili karşılaştırma: X); değerler Y.'"""
    lej = {}
    for l in metin.splitlines():
        m = LEJANT.match(l.strip())
        if not m:
            continue
        govde = m.group(2).rstrip(".").strip()
        test_k, _, deg = govde.partition("; değerler ")
        test_k = test_k.strip()
        mi = re.match(r"^(.*?)\s*\(ikili karşılaştırma:\s*(.+)\)$", test_k)
        test, ikili = (mi.group(1).strip(), mi.group(2).strip()) if mi else (test_k, None)
        lej[m.group(1)] = {"test": test, "ikili": ikili, "degerler": deg.strip() or None}
    return lej


def holm_notu(metin):
    """None: not yok; []: karar değişmedi; [ad, ...]: Holm sonrası anlamlılığını yitirenler."""
    if re.search(r"Holm düzeltmesinden sonra anlamlılık kararı değişen (?:değişken|çift) yoktur", metin):
        return []
    m = re.search(r"Holm düzeltmesinden sonra anlamlılığını yitiren:\s*(.+?)\.?\s*$", metin, re.M)
    if m:
        return [s.strip() for s in m.group(1).split(",") if s.strip()]
    return None


# ---------------------------------------------------------------- karşılaştırma
def karsilastirma_yorumu(bas, govde, etiket, grup_ad, kaynak):
    if "p" not in bas:
        hata("p sütunu yok")
    i_p = bas.index("p")
    i_e = next((i for i, b in enumerate(bas) if b.startswith("Etki")), None)
    i_ik = next((i for i, b in enumerate(bas) if b.startswith("Anlamlı ikili")), None)
    son = min(i for i in (i_p, i_e, i_ik) if i is not None)
    gruplar, grup_n = [], []
    for h in bas[1:son]:
        m = re.match(r"^(.*?)\s*\(n=(\d+)\)$", h)
        gruplar.append(m.group(1).strip() if m else h)
        grup_n.append(m.group(2) if m else None)
    if len(gruplar) < 2:
        hata("karşılaştırma tablosunda en az iki grup sütunu olmalı")

    lej = lejant_oku(kaynak)
    holm = holm_notu(kaynak)
    holm_kayip = set(holm or [])
    holm_gorulen = set()

    anlamli, degil, hesapsiz, kayip, ozet = [], [], [], [], []
    for o in satirlari_grupla(govde):
        r = o["satir"]
        ad = r[0]
        ad_g = etiket.get(ad, ad)
        mp = P_HUCRE.match(r[i_p].strip() if i_p < len(r) else "")
        p, harf = mp.group(1).strip(), mp.group(2)[:1]
        if p in TIRE:
            hesapsiz.append(ad_g)
            ozet.append(f"- **{ad_g}**: p hesaplanmadı")
            continue
        if harf and harf not in lej:
            hata(f"{ad}: p dipnotu '{harf}' tablo altındaki açıklamalarda yok")
        bilgi = lej.get(harf, {"test": "", "ikili": None, "degerler": None})
        test = bilgi["test"]
        etki = r[i_e].strip() if i_e is not None and i_e < len(r) else ""
        ikili = r[i_ik].strip() if i_ik is not None and i_ik < len(r) else ""
        anl = p_anlamli(p)
        holm_d = ad in holm_kayip
        if holm_d:
            holm_gorulen.add(ad)
            if not anl:
                hata(f"{ad}: Holm notunda anlamlılığını yitirdiği yazıyor ama düzeltilmemiş p anlamlı değil")

        parantez = ", ".join(x for x in (test, p_yaz(p)) if x) + (f"; {etki}" if etki else "")
        karar = "anlamlı" if anl else "anlamlı değil"
        if holm_d:
            karar += " (Holm düzeltmesi sonrasında anlamlı değil)"
        ozet.append(f"- **{ad_g}**: " + (f"{test}, " if test else "") + f"{p_yaz(p)} → {karar}")

        if not anl:
            degil.append(f"{ad_g} ({p_yaz(p)})")
            continue
        if holm_d:
            kayip.append(ad_g)
        ek = " Bu fark Holm düzeltmesi sonrasında anlamlılığını yitirdi." if holm_d else ""

        if o["alt"]:  # kategorik
            parcalar = []
            for a in o["alt"]:
                hucreler = ", ".join(f"{g} {a[1 + k]}" for k, g in enumerate(gruplar))
                parcalar.append(f"{a[0]}: {hucreler}")
            anlamli.append(
                f"{ad_g} dağılımı gruplar arasında anlamlı farklılık gösterdi ({parantez}). "
                f"Dağılım [{bilgi['degerler'] or 'n (%)'}] — " + "; ".join(parcalar) + "." + ek)
            continue

        hc = [hucre_coz(r[1 + k]) for k in range(len(gruplar))]
        tur = bilgi["degerler"] or hc[0]["tur"]
        degerler = "; ".join(f"{g} {h['deger']}" + (f" (n={h['n']})" if h["n"] else "") for g, h in zip(gruplar, hc))
        cumle = f"{ad_g} gruplar arasında anlamlı farklılık gösterdi ({parantez})."
        if len(gruplar) == 2:
            a, b = hc
            if a["ilk"] is not None and b["ilk"] is not None and a["ilk"] != b["ilk"]:
                yuksek = gruplar[0] if a["ilk"] > b["ilk"] else gruplar[1]
                cumle += f" Değerler {yuksek} grubunda daha yüksekti"
            else:
                cumle += " Grup değerleri"
            cumle += f" [{tur}: {degerler}]."
        else:
            cumle += f" Grup değerleri [{tur}]: {degerler}."
            yontem = f" ({bilgi['ikili']})" if bilgi["ikili"] else ""
            if ikili and ikili not in TIRE and ikili != "yok":
                cumle += f" İkili karşılaştırmalarda{yontem} anlamlı fark saptanan çiftler: {ikili}."
            elif ikili == "yok":
                cumle += f" İkili karşılaştırmalarda{yontem} anlamlı fark saptanan çift bulunmadı."
        anlamli.append(cumle + ek)

    bilinmeyen = sorted(holm_kayip - holm_gorulen)
    if bilinmeyen:
        hata("Holm notundaki değişken(ler) tabloda yok: " + ", ".join(bilinmeyen))

    gl = [f"{g} (n={n})" if n else g for g, n in zip(gruplar, grup_n)]
    giris = (f"{liste_yaz(gl)} grupları" + (f" ({grup_ad} değişkenine göre)" if grup_ad else "")
             + " tablodaki değişkenler açısından karşılaştırıldı. Anlamlılık düzeltilmemiş p < 0.05 "
             "ile değerlendirildi; her değişken için kullanılan test tablo dipnotlarında belirtilmiştir.")
    parca = ["## Bulgular", "", giris, ""]
    if anlamli:
        for c in anlamli:
            parca += [c, ""]
    else:
        parca += ["Hiçbir değişkende gruplar arasında anlamlı fark saptanmadı.", ""]
    if degil:
        parca += ["Şu değişkenlerde gruplar arasında anlamlı fark saptanmadı: " + "; ".join(degil) + ".", ""]
    if hesapsiz:
        parca += ["Şu değişkenler için p değeri hesaplanmadı: " + ", ".join(hesapsiz) + ".", ""]

    if holm is None:
        parca += ["Not: Değişkenler arası çoklu karşılaştırma düzeltmesine ilişkin bilgi tabloda yer "
                  "almadığından sonuçlar düzeltilmemiş p değerlerine göre verilmiştir; çok sayıda değişken "
                  "test edildiğinde en az bir yanlış pozitif sonuç olasılığı artar.", ""]
    elif not holm:
        parca += ["Not: Değişkenler arası çoklu karşılaştırma için Holm düzeltmesi uygulandığında hiçbir "
                  "değişkenin anlamlılık kararı değişmedi.", ""]
    else:
        parca += ["Not: Değişkenler arası çoklu karşılaştırma için Holm düzeltmesi uygulandığında "
                  + liste_yaz(kayip) + " anlamlılığını yitirdi; bu sonuçlar keşif niteliğinde "
                  "yorumlanmalıdır.", ""]
    parca += ["### Özet", ""] + ozet + [""]
    return "\n".join(parca)


# ---------------------------------------------------------------- korelasyon
def korelasyon_yorumu(bas, govde, kaynak):
    """| Değişken çifti | n | Katsayı | p | — p hücresindeki harf: 'ᵃ Pearson ...' / 'ᵇ Spearman ...'."""
    try:
        i_n, i_k, i_p = bas.index("n"), bas.index("Katsayı"), bas.index("p")
    except ValueError:
        hata("korelasyon tablosunda n, Katsayı ve p sütunları olmalı")
    lej = lejant_oku(kaynak)
    holm = holm_notu(kaynak)
    holm_kayip, holm_gorulen = set(holm or []), set()
    anlamli, degil, hesapsiz, kayip, ozet = [], [], [], [], []
    for r in govde:
        if len(r) <= i_p:
            continue
        cift, n, k = r[0], r[i_n], r[i_k]
        mp = P_HUCRE.match(r[i_p].strip())
        p, harf = mp.group(1).strip(), mp.group(2)[:1]
        if p in TIRE or k in TIRE:
            hesapsiz.append(f"{cift} (n={n})")
            ozet.append(f"- **{cift}**: hesaplanmadı")
            continue
        if not harf or harf not in lej:
            hata(f"{cift}: p dipnotu '{harf}' tablo altındaki açıklamalarda yok")
        spearman = lej[harf]["test"].startswith("Spearman")
        test = "Spearman sıra korelasyonu" if spearman else "Pearson korelasyonu"
        s = "ρ" if spearman else "r"
        anl = p_anlamli(p)
        holm_d = cift in holm_kayip
        if holm_d:
            holm_gorulen.add(cift)
            if not anl:
                hata(f"{cift}: Holm notunda anlamlılığını yitirdiği yazıyor ama düzeltilmemiş p anlamlı değil")
        karar = ("anlamlı" if anl else "anlamlı değil") + (" (Holm düzeltmesi sonrasında anlamlı değil)" if holm_d else "")
        ozet.append(f"- **{cift}**: {test}, {s}={k}, {p_yaz(p)}, n={n} → {karar}")
        if not anl:
            degil.append(f"{cift} ({s}={k}, {p_yaz(p)})")
            continue
        yon = "negatif" if k.lstrip().startswith(("-", "−")) else "pozitif"
        ek = ""
        if holm_d:
            kayip.append(cift)
            ek = " Bu ilişki Holm düzeltmesi sonrasında anlamlılığını yitirdi."
        anlamli.append(f"{cift.replace(' – ', ' ile ')} arasında {yon} yönde anlamlı bir korelasyon saptandı "
                       f"({test}, {s}={k}, {p_yaz(p)}, n={n})." + ek)
    bilinmeyen = sorted(holm_kayip - holm_gorulen)
    if bilinmeyen:
        hata("Holm notundaki çift(ler) tabloda yok: " + ", ".join(bilinmeyen))
    if not (anlamli or degil or hesapsiz):
        hata("korelasyon tablosunda satır yok")
    giris = ("Sayısal değişken çiftleri arasındaki ilişki korelasyon analiziyle değerlendirildi. Her çift için "
             "kullanılan katsayı (Pearson ya da Spearman) tablo dipnotlarında belirtilmiştir; anlamlılık "
             "düzeltilmemiş p < 0.05 ile değerlendirildi.")
    parca = ["## Bulgular", "", giris, ""]
    if anlamli:
        for c in anlamli:
            parca += [c, ""]
    else:
        parca += ["Hiçbir değişken çifti arasında anlamlı korelasyon saptanmadı.", ""]
    if degil:
        parca += ["Şu çiftler arasında anlamlı korelasyon saptanmadı: " + "; ".join(degil) + ".", ""]
    if hesapsiz:
        parca += ["Şu çiftler için korelasyon hesaplanmadı: " + ", ".join(hesapsiz) + ".", ""]
    if holm is None:
        parca += ["Not: Çoklu karşılaştırma düzeltmesine ilişkin bilgi tabloda yer almadığından sonuçlar "
                  "düzeltilmemiş p değerlerine göre verilmiştir; çok sayıda çift test edildiğinde en az bir "
                  "yanlış pozitif sonuç olasılığı artar.", ""]
    elif not holm:
        parca += ["Not: Çoklu karşılaştırma için Holm düzeltmesi uygulandığında hiçbir çiftin anlamlılık kararı "
                  "değişmedi.", ""]
    else:
        parca += ["Not: Çoklu karşılaştırma için Holm düzeltmesi uygulandığında " + liste_yaz(kayip)
                  + " anlamlılığını yitirdi; bu sonuçlar keşif niteliğinde yorumlanmalıdır.", ""]
    parca += ["### Özet", ""] + ozet + [""]
    return "\n".join(parca)


# ---------------------------------------------------------------- tanımlayıcı
def tanimlayici_yorumu(bas, govde, etiket):
    i_t = bas.index("Toplam") if "Toplam" in bas else 1
    nm = re.search(r"n\s*=\s*(\d+)", bas[i_t])
    parca = ["## Tanımlayıcı istatistikler", ""]
    if nm:
        parca += [f"Çalışmaya toplam {nm.group(1)} katılımcı dahil edildi.", ""]
    def kucuk(s):
        s = s[:1].lower() + s[1:] if s else s
        return s.replace("–Maks", "–maks")

    def hucre(sat):
        return sat[i_t].replace("†", "").strip() if i_t < len(sat) else ""

    surekli, kategorik = [], []
    for o in satirlari_grupla(govde):
        r = o["satir"]
        kat_mi = bool(re.search(r",\s*n \(%\)$", r[0]))
        ad = re.sub(r",\s*(n \(%\)|n)$", "", r[0]).strip()
        ad_g = etiket.get(ad, ad)
        n = hucre(r)
        if kat_mi or (o["alt"] and not n):
            parcalar, eksik = [], None
            for a in o["alt"]:
                v = hucre(a)
                if not v:
                    continue
                if a[0].lower().startswith("eksik"):
                    eksik = v
                    continue
                v = re.sub(r"\((\d+(?:\.\d+)?)\)$", r"(\1%)", v)
                parcalar.append(f"{a[0]} {v}")
            if parcalar:
                c = f"{ad_g} [n (%)]: " + ", ".join(parcalar)
                if eksik:
                    c += f"; eksik {eksik}"
                kategorik.append(c + ".")
        elif o["alt"]:
            ist = "; ".join(f"{kucuk(a[0])} {hucre(a)}" for a in o["alt"] if hucre(a))
            surekli.append(f"{ad_g}" + (f" (n={n})" if n else "") + f": {ist}.")
        elif n:
            surekli.append(f"{ad_g}: {n}.")
    if surekli:
        parca += ["Sürekli değişkenler: " + " ".join(surekli), ""]
    if kategorik:
        parca += ["Kategorik değişkenler: " + " ".join(kategorik), ""]
    return "\n".join(parca)


# ---------------------------------------------------------------- denetim
def sayi_denetimi(cikti, kaynak):
    ks = set(SAYI.findall(kaynak))
    return sorted({s for s in SAYI.findall(cikti) if s not in ks and s not in IZINLI})


def main():
    ap = argparse.ArgumentParser(description="tablo.md'den Türkçe bulgular metni üretir.")
    ap.add_argument("tablo")
    ap.add_argument("--plan", help="değişken etiketleri için plan.json")
    ap.add_argument("--grup", help="gruplama değişkeninin adı (giriş cümlesi için)")
    ap.add_argument("-o", "--cikti", help="varsayılan: tablo ile aynı klasörde yorum.md")
    a = ap.parse_args()

    yol = Path(a.tablo)
    if not yol.exists():
        hata(f"dosya yok: {yol}")
    kaynak = yol.read_text(encoding="utf-8")
    etiket = etiketleri_yukle(a.plan)
    bas, govde = tablo_oku(kaynak)
    if "Test" in bas or "p (Holm)" in bas:
        hata("eski tablo düzeni (Test / p (Holm) sütunları) artık desteklenmiyor; tabloyu yeniden üretin")
    if bas and bas[0] == "Değişken çifti":
        metin = korelasyon_yorumu(bas, govde, kaynak)
    elif "p" in bas:
        metin = karsilastirma_yorumu(bas, govde, etiket, etiket.get(a.grup, a.grup) if a.grup else None, kaynak)
    else:
        metin = tanimlayici_yorumu(bas, govde, etiket)

    # etiketler kaynak dışı metindir; denetime dahil et
    kaynak_den = kaynak + "\n" + " ".join(etiket.values()) + (" " + a.grup if a.grup else "")
    yabanci = sayi_denetimi(metin, kaynak_den)
    if yabanci:
        print("SAYI DENETİMİ BAŞARISIZ — tabloda olmayan sayılar: " + ", ".join(yabanci), file=sys.stderr)
        sys.exit(1)

    cikti = Path(a.cikti) if a.cikti else yol.with_name("yorum.md")
    cikti.write_text(metin, encoding="utf-8")
    print(f"Yazıldı: {cikti} (sayı denetimi geçti)")


if __name__ == "__main__":
    main()

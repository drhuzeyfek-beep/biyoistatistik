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


# ---------------------------------------------------------------- eşleştirilmiş (tekrarlı ölçüm)
def eslestirilmis_mi(bas):
    return len(bas) > 3 and bas[0] == "Değişken" and bas[1] == "n" and (
        "Fark (%95 GA)" in bas or "Anlamlı ikili farklar" in bas)


def eslestirilmis_yorumu(bas, govde, etiket, kaynak):
    """| Değişken | n | Zaman1 | Zaman2 | [Zaman3 ...] | Fark (%95 GA) ya da Anlamlı ikili farklar | Etki büyüklüğü | p |"""
    i_p = bas.index("p")
    i_e = next((i for i, b in enumerate(bas) if b.startswith("Etki")), None)
    i_f = bas.index("Fark (%95 GA)") if "Fark (%95 GA)" in bas else None
    i_ik = bas.index("Anlamlı ikili farklar") if "Anlamlı ikili farklar" in bas else None
    son = min(i for i in (i_p, i_e, i_f, i_ik) if i is not None)
    zaman = bas[2:son]
    if len(zaman) < 2:
        hata("eşleştirilmiş tabloda en az iki zaman sütunu olmalı")
    lej = lejant_oku(kaynak)
    holm = holm_notu(kaynak)
    holm_kayip = set(holm or [])
    holm_gorulen = set()
    anlamli, degil, hesapsiz, kayip, ozet = [], [], [], [], []
    for o in satirlari_grupla(govde):
        r = o["satir"]
        ad = r[0]
        ad_g = etiket.get(ad, ad)
        n = r[1].strip()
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
        anl = p_anlamli(p)
        holm_d = ad in holm_kayip
        if holm_d:
            holm_gorulen.add(ad)
            if not anl:
                hata(f"{ad}: Holm notunda anlamlılığını yitirdiği yazıyor ama düzeltilmemiş p anlamlı değil")
        parantez = ", ".join(x for x in (test, f"n={n}" if n else "", p_yaz(p)) if x) + (f"; {etki}" if etki else "")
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
        ikili = r[i_ik].strip() if i_ik is not None and i_ik < len(r) else ""
        yontem = f" ({bilgi['ikili']})" if bilgi["ikili"] else ""
        ik_cumle = ""
        if i_ik is not None:
            if ikili and ikili not in TIRE and ikili != "yok":
                ik_cumle = f" İkili karşılaştırmalarda{yontem} anlamlı fark saptanan zaman çiftleri: {ikili}."
            elif ikili == "yok":
                ik_cumle = f" İkili karşılaştırmalarda{yontem} anlamlı fark saptanan zaman çifti bulunmadı."
        if o["alt"]:  # kategorik
            parcalar = [f"{a[0]}: " + ", ".join(f"{z} {a[2 + k]}" for k, z in enumerate(zaman)) for a in o["alt"]]
            anlamli.append(f"{ad_g} dağılımı zamanlar arasında anlamlı farklılık gösterdi ({parantez}). "
                           f"Dağılım [{bilgi['degerler'] or 'n (%)'}] — " + "; ".join(parcalar) + "." + ik_cumle + ek)
            continue
        hc = [hucre_coz(r[2 + k]) for k in range(len(zaman))]
        tur = bilgi["degerler"] or hc[0]["tur"]
        degerler = "; ".join(f"{z} {h['deger']}" for z, h in zip(zaman, hc))
        cumle = f"{ad_g} zamanlar arasında anlamlı değişim gösterdi ({parantez})."
        if len(zaman) == 2:
            a, b = hc
            if a["ilk"] is not None and b["ilk"] is not None and a["ilk"] != b["ilk"]:
                cumle += f" Değerler {zaman[1]} ölçümünde {'daha düşüktü' if b['ilk'] < a['ilk'] else 'daha yüksekti'}"
            else:
                cumle += " Ölçüm değerleri"
            cumle += f" [{tur}: {degerler}]."
            fark = r[i_f].strip() if i_f is not None and i_f < len(r) else ""
            if fark and fark not in TIRE:
                cumle += f" Fark ({zaman[1]} − {zaman[0]}): {fark}."
        else:
            cumle += f" Ölçüm değerleri [{tur}]: {degerler}." + ik_cumle
        anlamli.append(cumle + ek)
    bilinmeyen = sorted(holm_kayip - holm_gorulen)
    if bilinmeyen:
        hata("Holm notundaki değişken(ler) tabloda yok: " + ", ".join(bilinmeyen))
    giris = (f"Aynı hastalarda {liste_yaz(zaman)} ölçümleri karşılaştırıldı. Anlamlılık düzeltilmemiş p < 0.05 ile "
             "değerlendirildi; her değişken için kullanılan test ve analize giren hasta sayısı (n) tabloda belirtilmiştir.")
    parca = ["## Bulgular", "", giris, ""]
    if anlamli:
        for c in anlamli:
            parca += [c, ""]
    else:
        parca += ["Hiçbir değişkende zamanlar arasında anlamlı fark saptanmadı.", ""]
    if degil:
        parca += ["Şu değişkenlerde zamanlar arasında anlamlı fark saptanmadı: " + "; ".join(degil) + ".", ""]
    if hesapsiz:
        parca += ["Şu değişkenler için p değeri hesaplanmadı: " + ", ".join(hesapsiz) + ".", ""]
    if holm is None:
        parca += ["Not: Değişkenler arası çoklu karşılaştırma düzeltmesine ilişkin bilgi tabloda yer "
                  "almadığından sonuçlar düzeltilmemiş p değerlerine göre verilmiştir.", ""]
    elif not holm:
        parca += ["Not: Değişkenler arası çoklu karşılaştırma için Holm düzeltmesi uygulandığında hiçbir "
                  "değişkenin anlamlılık kararı değişmedi.", ""]
    else:
        parca += ["Not: Değişkenler arası çoklu karşılaştırma için Holm düzeltmesi uygulandığında "
                  + liste_yaz(kayip) + " anlamlılığını yitirdi; bu sonuçlar keşif niteliğinde "
                  "yorumlanmalıdır.", ""]
    parca += ["### Özet", ""] + ozet + [""]
    return "\n".join(parca)


# ---------------------------------------------------------------- ROC
def roc_mu(bas):
    return len(bas) > 3 and bas[0] == "Belirteç" and "AUC (%95 GA)" in bas


def ikinci_tablo(kaynak, ilk):
    """'| <ilk> |' ile başlayan ikinci tabloyu okur (yoksa None)."""
    satirlar = kaynak.splitlines()
    for i, l in enumerate(satirlar):
        if l.strip().startswith(f"| {ilk} |"):
            return tablo_oku("\n".join(satirlar[i:]))
    return None


def holm_satiri(kaynak, etiket_):
    """'Çoklu karşılaştırma (<etiket_>): ...' satırından Holm sonucu: None / [] / [ad, ...]"""
    for l in kaynak.splitlines():
        if f"Çoklu karşılaştırma ({etiket_})" in l:
            if "anlamlılık kararı değişen" in l:
                return []
            m = re.search(r"anlamlılığını yitiren:\s*(.+?)\.?\s*$", l)
            return [s.strip() for s in m.group(1).split(",")] if m else None
    return None


def roc_yorumu(bas, govde, kaynak):
    """| Belirteç | n (pozitif/negatif) | AUC (%95 GA) | p | Kesim noktası | Duyarlılık (%) | Özgüllük (%) | PPV (%) | NPV (%) |
    ve varsa | Karşılaştırma | n (pozitif/negatif) | AUC farkı (%95 GA) | p |"""
    gerek = ["n (pozitif/negatif)", "AUC (%95 GA)", "p", "Kesim noktası", "Duyarlılık (%)", "Özgüllük (%)", "PPV (%)", "NPV (%)"]
    eks = [g for g in gerek if g not in bas]
    if eks:
        hata("ROC tablosunda sütun eksik: " + ", ".join(eks) + " (tablo elle değiştirilmiş olabilir; roc yeniden çalıştırılmalı)")
    ix = {g: bas.index(g) for g in gerek}
    # araştırmacı notunda da "Pozitif durum:" var; tablo altındaki (makaleye giden) satır okunur
    mp_ = re.search(r"^Pozitif durum:\s*(.+?)\s*=\s*(.+?)\.", kaynak, re.M)
    if not mp_:
        hata("ROC tablosunda 'Pozitif durum: ...' satırı yok; roc yeniden çalıştırılmalı")
    durum, pozitif = mp_.group(1).strip(), mp_.group(2).strip()
    holm_b, holm_k = holm_satiri(kaynak, "belirteç"), holm_satiri(kaynak, "karşılaştırma")
    anlamli, degil, ozet = [], [], []
    for r in govde:
        ad = r[0]
        h = lambda g: r[ix[g]].strip()
        mp = P_HUCRE.match(h("p"))
        p = mp.group(1).strip()
        m_auc = re.match(r"^(-?[\d.]+)\s*\((.*)\)$", h("AUC (%95 GA)"))
        if not m_auc:
            hata(f"{ad}: AUC hücresi okunamadı: {h('AUC (%95 GA)')}")
        auc, ga = m_auc.group(1), m_auc.group(2).strip()
        ga_m = f"%95 GA {ga}" if ga not in TIRE else "tam ayırma; GA hesaplanamadı"
        n_ = h("n (pozitif/negatif)")
        holm_d = holm_b is not None and ad in holm_b
        anl = p_anlamli(p)
        karar = "anlamlı" if anl else "anlamlı değil"
        if holm_d:
            karar += " (Holm düzeltmesi sonrasında anlamlı değil)"
        ozet.append(f"- **{ad}**: AUC {auc}, {p_yaz(p)} → {karar}")
        if not anl:
            degil.append(f"{ad} (AUC {auc}, {p_yaz(p)})")
            continue
        c = (f"{ad} için eğri altında kalan alan (AUC) {auc} bulundu ({ga_m}; {p_yaz(p)}; pozitif/negatif n={n_}).")
        if float(auc) < 0.5:
            c += " AUC 0.5'in altındadır; belirteç, tabloda belirtilen yönün tersine ayırım yapmaktadır."
        else:
            c += (f" Youden indeksine göre kesim noktası {h('Kesim noktası')} olup bu noktada duyarlılık %{h('Duyarlılık (%)')}, "
                  f"özgüllük %{h('Özgüllük (%)')}, pozitif kestirim değeri %{h('PPV (%)')}, negatif kestirim değeri %{h('NPV (%)')} idi.")
        if holm_d:
            c += " Bu sonuç Holm düzeltmesi sonrasında anlamlılığını yitirdi."
        anlamli.append(c)
    parca = ["## Bulgular", "",
             f"Belirteçlerin {durum} durumunu (pozitif: {pozitif}) ayırt etme gücü ROC analiziyle değerlendirildi. "
             "AUC'nin 0.5'ten farkı düzeltilmemiş p < 0.05 ile değerlendirildi; kesim noktası Youden indeksine göre belirlendi.", ""]
    for c in anlamli:
        parca += [c, ""]
    if degil:
        parca += ["AUC'si 0.5'ten anlamlı farklı bulunmayan belirteç(ler): " + "; ".join(degil) + ".", ""]
    t2 = ikinci_tablo(kaynak, "Karşılaştırma")
    if t2:
        b2, g2 = t2
        k_anl, k_degil = [], []
        for r in g2:
            ad = r[0]
            p = P_HUCRE.match(r[b2.index("p")].strip()).group(1).strip()
            fark = r[b2.index("AUC farkı (%95 GA)")].strip()
            holm_d = holm_k is not None and ad in holm_k
            ozet.append(f"- **{ad}** (AUC farkı): {p_yaz(p)} → " + ("anlamlı" if p_anlamli(p) else "anlamlı değil")
                        + (" (Holm düzeltmesi sonrasında anlamlı değil)" if holm_d else ""))
            if p_anlamli(p):
                k_anl.append(f"{ad} (fark {fark.replace(' (', ', %95 GA ').rstrip(')')}; {p_yaz(p)})"
                             + (", Holm düzeltmesi sonrasında anlamlı değil" if holm_d else ""))
            else:
                k_degil.append(f"{ad} ({p_yaz(p)})")
        n2 = g2[0][b2.index("n (pozitif/negatif)")].strip() if g2 else ""
        parca += [f"AUC'ler tüm belirteçleri olan hastalarda (pozitif/negatif n={n2}) DeLong testiyle karşılaştırıldı; fark ilk belirteç − ikinci belirteç olarak verildi.", ""]
        if k_anl:
            parca += ["AUC farkı anlamlı bulunan çiftler: " + "; ".join(k_anl) + ".", ""]
        if k_degil:
            parca += ["AUC farkı anlamlı bulunmayan çiftler: " + "; ".join(k_degil) + ".", ""]
    if holm_b is None and len(govde) > 1:
        parca += ["Not: Çoklu karşılaştırma düzeltmesine ilişkin bilgi tabloda yer almadığından sonuçlar düzeltilmemiş p değerlerine göre verilmiştir.", ""]
    parca += ["### Özet", ""] + ozet + [""]
    return "\n".join(parca)


# ---------------------------------------------------------------- sağkalım
SK_ALT = re.compile(r"^Sağkalım Kaplan-Meier yöntemiyle kestirilmiştir\. Olay: (.+?) = (.+?); .*?Süre: (.+?)\.\s*$", re.M)
SK_LR = re.compile(r"^ᵃ Log-rank \(Mantel-Cox\) testi: χ²\((\d+)\)=([\d.]+)\.", re.M)
COX_MODEL = re.compile(r"^Model: χ²\((\d+)\)=([\d.]+), p(<|=)([\d.]+) \(olabilirlik oranı\); −2LL=[\d.]+; n=(\d+) \(olay (\d+)\)", re.M)


def sagkalim_mu(bas):
    return "Olay, n (%)" in bas and "Medyan sağkalım (%95 GA)" in bas


def sagkalim_yorumu(bas, govde, kaynak, etiket):
    """| <grup> | n | Olay, n (%) | Medyan sağkalım (%95 GA) | [Sağkalım t=.., % (%95 GA)] | [p] |
    + varsa Cox tablosu | Değişken | B | SH | Wald | p | HR | %95 GA (HR) |. HR'ler ilişki olarak yazılır."""
    ma = SK_ALT.search(kaynak)
    if not ma:
        hata("sağkalım tablosunda 'Sağkalım Kaplan-Meier yöntemiyle kestirilmiştir. Olay: ...' satırı yok; sagkalim yeniden çalıştırılmalı")
    olay_d, olay_k, sure = ma.group(1).strip(), ma.group(2).strip(), ma.group(3).strip()
    i_n, i_o, i_m = bas.index("n"), bas.index("Olay, n (%)"), bas.index("Medyan sağkalım (%95 GA)")
    zam = [(i, re.match(r"^Sağkalım t=([\d.]+),", h).group(1)) for i, h in enumerate(bas) if h.startswith("Sağkalım t=")]
    grup_ad = bas[0]
    gruplu = "p" in bas
    parca = ["## Bulgular", "",
             f"Sağkalım Kaplan-Meier yöntemiyle değerlendirildi (olay: {olay_d} = {olay_k}; süre: {sure})."
             + (f" {grup_ad} grupları log-rank testiyle karşılaştırıldı; anlamlılık p < 0.05 ile değerlendirildi." if gruplu else ""), ""]
    ozet = []
    for r in govde:
        ad = r[0].strip()
        n, ol = r[i_n].strip(), r[i_o].strip()
        mo = re.match(r"^(\d+) \(([\d.]+)\)$", ol)
        med = r[i_m].strip()
        c = (f"{ad} grubunda (n={n}) {mo.group(1)} hastada (%{mo.group(2)}) olay gözlendi" if mo and gruplu
             else f"{n} hastanın {mo.group(1)} tanesinde (%{mo.group(2)}) olay gözlendi" if mo else f"{ad}: olay {ol}")
        if med.startswith("Ulaşılmadı"):
            c += "; sağkalım olasılığı izlem süresince 0.5'in altına inmediği için medyan sağkalıma ulaşılmadı"
        else:
            mm_ = re.match(r"^([\d.]+)\s*\((.*)\)$", med)
            if mm_ and mm_.group(2).strip() not in TIRE:
                c += f"; medyan sağkalım {mm_.group(1)} (%95 GA {mm_.group(2).strip()}) idi"
            elif mm_:
                c += f"; medyan sağkalım {mm_.group(1)} idi (güven aralığı hesaplanamadı)"
        zs = []
        for i, z in zam:
            h = r[i].strip()
            mz = re.match(r"^([\d.]+)\s*\((.*)\)$", h)
            if mz:
                zs.append(f"t={z} için %{mz.group(1)}" + (f" (%95 GA {mz.group(2).strip()})" if mz.group(2).strip() not in TIRE else ""))
        if zs:
            c += ". Kestirilen sağkalım " + ", ".join(zs) + " olarak bulundu"
        parca += [c + ".", ""]
    if gruplu:
        p = P_HUCRE.match(govde[0][bas.index("p")].strip()).group(1).strip()
        ml = SK_LR.search(kaynak)
        ist = (f"log-rank χ²({ml.group(1)})={ml.group(2)}, " if ml else "") + p_yaz(p)
        genel = len(govde) > 2
        anl = p_anlamli(p)
        if genel:
            ist = "genel karşılaştırma; " + ist
        parca += [f"{grup_ad} grupları arasında sağkalım açısından {'anlamlı fark bulundu' if anl else 'anlamlı fark bulunmadı'} ({ist}).", ""]
        ozet.append(f"- **{grup_ad} (log-rank)**: {p_yaz(p)} → {'anlamlı' if anl else 'anlamlı değil'}")
    t2 = ikinci_tablo(kaynak, "Değişken")
    if t2:
        b2, g2 = t2
        try:
            i_b, i_p, i_hr = b2.index("B"), b2.index("p"), b2.index("HR")
        except ValueError:
            hata("Cox tablosunda B, p ve HR sütunları olmalı")
        i_ga = next((i for i, h in enumerate(b2) if "GA" in h), None)
        mm = COX_MODEL.search(kaynak)
        if not mm:
            hata("Cox tablosunda 'Model: χ²(..)=.., p..; −2LL=..; n=.. (olay ..)' satırı yok; sagkalim yeniden çalıştırılmalı")
        df, ki, p_is, p_d, n, n_ol = mm.groups()
        mp_ = ("<" + p_d) if p_is == "<" else p_d
        anlamli, degil = [], []

        def isle(ad, r, kat=None, ref=None):
            hr, b = r[i_hr].strip(), r[i_b].strip()
            p = P_HUCRE.match(r[i_p].strip()).group(1).strip()
            ga = r[i_ga].strip() if i_ga is not None else ""
            ga = re.sub(r"\s*–\s*", "–", ga)
            gor = f"{kat}: {ad}" if kat else ad
            ist = f"HR={hr}" + (f", %95 GA {ga}" if ga not in TIRE else "") + f", {p_yaz(p)}"
            anl = p_anlamli(p)
            ozet.append(f"- **{gor}" + (f" (ref: {ref})" if kat else "") + f"**: {ist} → {'anlamlı' if anl else 'anlamlı değil'}")
            if not anl:
                degil.append(f"{gor} (HR={hr}, {p_yaz(p)})")
                return
            try:
                bf = float(b.replace("−", "-"))
            except ValueError:
                bf = 0.0
            yon = f"daha {'yüksek' if bf > 0 else 'düşük'} olay hazard'ıyla anlamlı şekilde ilişkiliydi"
            if bf == 0:  # B tabloda 0.000 görünüyor: yön yazılmaz
                yon = "olay hazard'ıyla anlamlı bir ilişki gösterdi"
            if kat:
                anlamli.append(f"{kat} değişkeninde {ad} düzeyi, referans düzey ({ref}) ile karşılaştırıldığında ve modeldeki "
                               f"diğer değişkenler sabit tutulduğunda {yon} ({ist}).")
            else:
                anlamli.append(f"Modeldeki diğer değişkenler sabit tutulduğunda {ad} değerindeki her bir birimlik artış {yon} ({ist}).")

        kat_var = False
        for o in satirlari_grupla(g2):
            r = o["satir"]
            ad = r[0].strip()
            mr = REG_REF.match(ad)
            if o["alt"] or mr:
                if not mr:
                    hata(f"{ad}: kategorik değişkende referans düzey '(ref: ...)' belirtilmemiş")
                kat_var = True
                for a in o["alt"]:
                    isle(a[0], a, kat=etiket.get(mr.group(1).strip(), mr.group(1).strip()), ref=mr.group(2).strip())
            else:
                isle(etiket.get(ad, ad), r)
        g = (f"Açıklayıcı değişkenlerin olayla ilişkisi Cox orantılı hazard modeliyle incelendi (n={n}, olay {n_ol})."
             + (" Kategorik değişkenler referans düzeye göre kukla değişkenlerle kodlandı." if kat_var else "")
             + f" Model {'anlamlıydı' if p_anlamli(mp_) else 'anlamlı değildi'} (χ²({df})={ki}, {p_yaz(mp_)}).")
        parca += [g, ""]
        for c in anlamli:
            parca += [c, ""]
        if degil:
            parca += ["Olayla anlamlı ilişki göstermeyen değişken(ler): " + "; ".join(degil) + ".", ""]
    parca += ["### Özet", ""] + (ozet or ["- Karşılaştırma yapılmadı (tek grup)."]) + [""]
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


# ---------------------------------------------------------------- regresyon
REG_BV = re.compile(r"^\*\*Bağımlı değişken:\s*(.+?)\s*\*\*\s*$", re.M)
REG_MODEL = re.compile(
    r"^Model:\s*R²=(-?\d+(?:\.\d+)?),\s*düzeltilmiş R²=(-?\d+(?:\.\d+)?),\s*"
    r"F\((\d+),\s*(\d+)\)=(\d+(?:\.\d+)?),\s*p\s*([=<])\s*(\d+(?:\.\d+)?),\s*n=(\d+)\s*$", re.M)
REG_REF = re.compile(r"^(.*?)\s*\(ref:\s*(.+?)\)$")
REG_DISLANAN = re.compile(r"^(\d+) olgu eksik veri nedeniyle dışlandı \(toplam (\d+)\)")


def regresyon_mu(bas, kaynak):
    return ("B" in bas and "β" in bas) or kaynak.lstrip().startswith("**Bağımlı değişken:")


def arastirmaci_notlari(kaynak):
    """'**Araştırmacı notu**' başlığı altındaki '- ...' maddeleri (aynen)."""
    notlar, icinde = [], False
    for l in kaynak.splitlines():
        s = l.strip()
        if s.startswith("**") and s.endswith("**") and len(s) > 4:
            icinde = s.strip("*").strip().lower() == "araştırmacı notu"
            continue
        if icinde and s.startswith("- "):
            notlar.append(s[2:].strip())
    return notlar


def regresyon_yorumu(bas, govde, kaynak, etiket):
    """| Değişken | B | SH | β | %95 GA | p | VIF | + '**Bağımlı değişken: X**' + 'Model: R²=..., ...'.
    Katsayılar ilişki olarak yazılır (neden-sonuç dili kullanılmaz); çoklu test düzeltmesi yok."""
    mb = REG_BV.search(kaynak)
    if not mb:
        hata("regresyon tablosunda '**Bağımlı değişken: ...**' satırı yok")
    mm = REG_MODEL.search(kaynak)
    if not mm:
        hata("regresyon tablosunda 'Model: R²=..., düzeltilmiş R²=..., F(.., ..)=.., p=.., n=..' satırı yok")
    try:
        i_b, i_p = bas.index("B"), bas.index("p")
    except ValueError:
        hata("regresyon tablosunda B ve p sütunları olmalı")
    i_ga = next((i for i, h in enumerate(bas) if "GA" in h), None)
    bv = etiket.get(mb.group(1), mb.group(1))
    r2, r2d, df1, df2, f, p_isaret, p_deger, n = mm.groups()
    mp = ("<" + p_deger) if p_isaret == "<" else p_deger
    m_anl = p_anlamli(mp)
    model_ist = f"F({df1}, {df2})={f}, {p_yaz(mp)}; R²={r2}, düzeltilmiş R²={r2d}"

    def hucre(r, i):
        return r[i].strip() if i is not None and i < len(r) else ""

    def ist(b, p, ga):
        return f"B={b}" + (f", %95 GA {ga}" if ga not in TIRE else "") + f", {p_yaz(p)}"

    anlamli, degil, hesapsiz, ozet = [], [], [], []
    kategorik_var = False

    def isle(ad, r, kat=None, ref=None):
        b = hucre(r, i_b)
        p = P_HUCRE.match(hucre(r, i_p)).group(1).strip()
        ga = hucre(r, i_ga)
        gorunen = f"{kat}: {ad}" if kat else ad
        oz_ad = f"{kat}: {ad} (ref: {ref})" if kat else ad
        if b in TIRE or p in TIRE:
            hesapsiz.append(gorunen)
            ozet.append(f"- **{oz_ad}**: hesaplanmadı")
            return
        anl = p_anlamli(p)
        ozet.append(f"- **{oz_ad}**: {ist(b, p, ga)} → {'anlamlı' if anl else 'anlamlı değil'}")
        if not anl:
            degil.append(f"{gorunen} (B={b}, {p_yaz(p)})")
            return
        try:
            bf = float(b.replace("−", "-"))
        except ValueError:
            bf = 0.0
        if kat:
            if bf == 0:
                yon = f"{bv} ile anlamlı bir ilişki gösterdi"
            else:
                yon = f"daha {'yüksek' if bf > 0 else 'düşük'} {bv} değerleriyle anlamlı şekilde ilişkiliydi"
            anlamli.append(f"{kat} değişkeninde {ad} düzeyi, referans düzey ({ref}) ile karşılaştırıldığında ve "
                           f"modeldeki diğer değişkenler sabit tutulduğunda {yon} ({ist(b, p, ga)}).")
        else:
            yon = "" if bf == 0 else ("pozitif yönde " if bf > 0 else "negatif yönde ")
            anlamli.append(f"Modeldeki diğer değişkenler sabit tutulduğunda {ad} ile {bv} arasında {yon}anlamlı "
                           f"bir ilişki saptandı ({ist(b, p, ga)}).")

    for o in satirlari_grupla(govde):
        r = o["satir"]
        ad = r[0].strip()
        if ad.lower().startswith("sabit"):
            continue
        mr = REG_REF.match(ad)
        if o["alt"] or mr:
            if not mr:
                hata(f"{ad}: kategorik değişkende referans düzey '(ref: ...)' belirtilmemiş")
            kategorik_var = True
            kat = mr.group(1).strip()
            kat = etiket.get(kat, kat)
            for a in o["alt"]:
                isle(a[0], a, kat=kat, ref=mr.group(2).strip())
        else:
            isle(etiket.get(ad, ad), r)
    if not (anlamli or degil or hesapsiz):
        hata("regresyon tablosunda katsayı satırı yok")

    notlar = arastirmaci_notlari(kaynak)
    giris = (f"{bv} ile açıklayıcı değişkenler arasındaki ilişki çoklu doğrusal regresyon analiziyle "
             f"değerlendirildi (n={n}).")
    for nt in notlar:
        md = REG_DISLANAN.match(nt)
        if md:
            giris += f" Eksik veri nedeniyle {md.group(1)} olgu analiz dışında bırakıldı (toplam {md.group(2)})."
            break
    if kategorik_var:
        giris += " Kategorik değişkenler referans düzeye göre kukla değişkenlerle kodlandı."
    giris += " Anlamlılık p < 0.05 ile değerlendirildi."
    model_c = f"Model {'anlamlıydı' if m_anl else 'anlamlı değildi'} ({model_ist})."
    if not m_anl:
        model_c += (" Model bütün olarak anlamlı olmadığından tek tek katsayılara ilişkin sonuçlar dikkatle "
                    "yorumlanmalıdır.")

    parca = ["## Bulgular", "", giris, "", model_c, ""]
    for c in anlamli:
        parca += [c, ""]
    if degil:
        if anlamli:
            parca += [f"Şu değişkenler {bv} ile anlamlı bir ilişki göstermedi: " + "; ".join(degil) + ".", ""]
        else:
            parca += [f"Modeldeki değişkenlerin hiçbiri {bv} ile anlamlı bir ilişki göstermedi: "
                      + "; ".join(degil) + ".", ""]
    if hesapsiz:
        parca += ["Şu katsayılar hesaplanmadı: " + ", ".join(hesapsiz) + ".", ""]
    parca += ["Not: Regresyon katsayıları değişkenler arasındaki ilişkiyi gösterir; neden-sonuç ilişkisi olarak "
              "yorumlanmamalıdır.", ""]
    parca += ["### Özet", "", f"- **Model**: {model_ist}, n={n} → {'anlamlı' if m_anl else 'anlamlı değil'}"] + ozet + [""]
    if notlar:
        parca += ["### Araştırmacı notları", ""] + [f"- {x}" for x in notlar] + [""]
    return "\n".join(parca)


# ---------------------------------------------------------------- lojistik regresyon
LOJ_BV = re.compile(r"^\*\*Bağımlı değişken:\s*(.+?)\s*\*\*\s*\(olay:\s*(.+?);\s*referans:\s*(.+?)\)\s*$", re.M)
LOJ_MODEL = re.compile(
    r"^Model:\s*χ²\((\d+)\)=(\d+(?:\.\d+)?),\s*p\s*([=<])\s*(\d+(?:\.\d+)?);\s*−2LL=(-?\d+(?:\.\d+)?);\s*"
    r"Cox & Snell R²=(-?\d+(?:\.\d+)?);\s*Nagelkerke R²=(-?\d+(?:\.\d+)?)"
    r"(?:;\s*Hosmer-Lemeshow χ²\((\d+)\)=(\d+(?:\.\d+)?),\s*p\s*([=<])\s*(\d+(?:\.\d+)?))?"
    r";\s*doğru sınıflama %(\d+(?:\.\d+)?);\s*n=(\d+)\s*\(olay (\d+)\)\s*$", re.M)


def lojistik_mu(bas):
    return "OR" in bas and "Wald" in bas


def lojistik_yorumu(bas, govde, kaynak, etiket):
    """| Değişken | B | SH | Wald | p | OR | %95 GA (OR) | + '**Bağımlı değişken: X** (olay: ..; referans: ..)' + 'Model: χ²(..)=..'.
    OR'ler ilişki olarak yazılır (neden-sonuç ve 'risk' dili kullanılmaz); çoklu test düzeltmesi yok."""
    mb = LOJ_BV.search(kaynak)
    if not mb:
        hata("lojistik tablosunda '**Bağımlı değişken: ...** (olay: ...; referans: ...)' satırı yok")
    mm = LOJ_MODEL.search(kaynak)
    if not mm:
        hata("lojistik tablosunda 'Model: χ²(..)=.., p=..; −2LL=..; Cox & Snell R²=..; Nagelkerke R²=..; ...; n=.. (olay ..)' satırı yok")
    try:
        i_b, i_p, i_or = bas.index("B"), bas.index("p"), bas.index("OR")
    except ValueError:
        hata("lojistik tablosunda B, p ve OR sütunları olmalı")
    i_ga = next((i for i, h in enumerate(bas) if "GA" in h), None)
    bv = etiket.get(mb.group(1), mb.group(1))
    olay, ref_y = mb.group(2).strip(), mb.group(3).strip()
    (df, ki, p_is, p_d, _m2ll, cs, ng, hl_df, hl_ki, hl_is, hl_d, dogru, n, n_olay) = mm.groups()
    mp = ("<" + p_d) if p_is == "<" else p_d
    m_anl = p_anlamli(mp)
    model_ist = f"χ²({df})={ki}, {p_yaz(mp)}; Cox & Snell R²={cs}, Nagelkerke R²={ng}"
    olasilik = f"{bv} değişkeninde {olay} olma odds'unun"

    def hucre(r, i):
        return r[i].strip() if i is not None and i < len(r) else ""

    def ist(o, p, ga):
        return f"OR={o}" + (f", %95 GA {ga}" if ga not in TIRE else "") + f", {p_yaz(p)}"

    anlamli, degil, hesapsiz, ozet = [], [], [], []
    kategorik_var = False

    def isle(ad, r, kat=None, ref=None):
        b, o = hucre(r, i_b), hucre(r, i_or)
        p = P_HUCRE.match(hucre(r, i_p)).group(1).strip()
        ga = hucre(r, i_ga)
        gorunen = f"{kat}: {ad}" if kat else ad
        oz_ad = f"{kat}: {ad} (ref: {ref})" if kat else ad
        if b in TIRE or o in TIRE or p in TIRE:
            hesapsiz.append(gorunen)
            ozet.append(f"- **{oz_ad}**: hesaplanmadı")
            return
        anl = p_anlamli(p)
        ozet.append(f"- **{oz_ad}**: {ist(o, p, ga)} → {'anlamlı' if anl else 'anlamlı değil'}")
        if not anl:
            degil.append(f"{gorunen} (OR={o}, {p_yaz(p)})")
            return
        try:
            bf = float(b.replace("−", "-"))
        except ValueError:
            bf = 0.0
        yon = f"{olasilik} daha {'yüksek' if bf > 0 else 'düşük'} olmasıyla anlamlı şekilde ilişkiliydi"
        if bf == 0:
            yon = f"{bv} değişkeninde {olay} olma olasılığıyla anlamlı bir ilişki gösterdi"
        if kat:
            anlamli.append(f"{kat} değişkeninde {ad} düzeyi, referans düzey ({ref}) ile karşılaştırıldığında ve "
                           f"modeldeki diğer değişkenler sabit tutulduğunda {yon} ({ist(o, p, ga)}).")
        else:
            if bf != 0:
                yon = f"{ad} değerindeki her bir birimlik artış, {yon}"
            else:
                yon = f"{ad}, {yon}"
            anlamli.append(f"Modeldeki diğer değişkenler sabit tutulduğunda {yon} ({ist(o, p, ga)}).")

    for o in satirlari_grupla(govde):
        r = o["satir"]
        ad = r[0].strip()
        if ad.lower().startswith("sabit"):
            continue
        mr = REG_REF.match(ad)
        if o["alt"] or mr:
            if not mr:
                hata(f"{ad}: kategorik değişkende referans düzey '(ref: ...)' belirtilmemiş")
            kategorik_var = True
            kat = mr.group(1).strip()
            kat = etiket.get(kat, kat)
            for a in o["alt"]:
                isle(a[0], a, kat=kat, ref=mr.group(2).strip())
        else:
            isle(etiket.get(ad, ad), r)
    if not (anlamli or degil or hesapsiz):
        hata("lojistik tablosunda katsayı satırı yok")

    notlar = arastirmaci_notlari(kaynak)
    giris = (f"{bv} değişkeninde {olay} (referans: {ref_y}) olma olasılığı ile açıklayıcı değişkenler arasındaki "
             f"ilişki ikili lojistik regresyon analiziyle değerlendirildi (n={n}, olay {n_olay}).")
    for nt in notlar:
        md = REG_DISLANAN.match(nt)
        if md:
            giris += f" Eksik veri nedeniyle {md.group(1)} olgu analiz dışında bırakıldı (toplam {md.group(2)})."
            break
    if kategorik_var:
        giris += " Kategorik değişkenler referans düzeye göre kukla değişkenlerle kodlandı."
    giris += " Anlamlılık p < 0.05 ile değerlendirildi."
    model_c = f"Model {'anlamlıydı' if m_anl else 'anlamlı değildi'} ({model_ist})."
    if not m_anl:
        model_c += (" Model bütün olarak anlamlı olmadığından tek tek katsayılara ilişkin sonuçlar dikkatle "
                    "yorumlanmalıdır.")
    if hl_ki is not None:
        hp = ("<" + hl_d) if hl_is == "<" else hl_d
        model_c += f" Hosmer-Lemeshow uyum iyiliği testi: χ²({hl_df})={hl_ki}, {p_yaz(hp)}."
    model_c += f" Modelin doğru sınıflama oranı %{dogru} idi."

    parca = ["## Bulgular", "", giris, "", model_c, ""]
    for c in anlamli:
        parca += [c, ""]
    if degil:
        if anlamli:
            parca += [f"Şu değişkenler {bv} değişkeninde {olay} olma olasılığıyla anlamlı bir ilişki göstermedi: "
                      + "; ".join(degil) + ".", ""]
        else:
            parca += [f"Modeldeki değişkenlerin hiçbiri {bv} değişkeninde {olay} olma olasılığıyla anlamlı bir ilişki "
                      "göstermedi: " + "; ".join(degil) + ".", ""]
    if hesapsiz:
        parca += ["Şu katsayılar hesaplanmadı: " + ", ".join(hesapsiz) + ".", ""]
    parca += ["Not: Olasılık oranları (OR) değişkenler arasındaki ilişkiyi gösterir; neden-sonuç ilişkisi olarak "
              "yorumlanmamalıdır.", ""]
    parca += ["### Özet", "", f"- **Model**: {model_ist}, n={n} → {'anlamlı' if m_anl else 'anlamlı değil'}"] + ozet + [""]
    if notlar:
        parca += ["### Araştırmacı notları", ""] + [f"- {x}" for x in notlar] + [""]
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
    if lojistik_mu(bas):
        metin = lojistik_yorumu(bas, govde, kaynak, etiket)
    elif regresyon_mu(bas, kaynak):
        metin = regresyon_yorumu(bas, govde, kaynak, etiket)
    elif sagkalim_mu(bas):
        metin = sagkalim_yorumu(bas, govde, kaynak, etiket)
    elif roc_mu(bas):
        metin = roc_yorumu(bas, govde, kaynak)
    elif eslestirilmis_mi(bas):
        metin = eslestirilmis_yorumu(bas, govde, etiket, kaynak)
    elif bas and bas[0] == "Değişken çifti":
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

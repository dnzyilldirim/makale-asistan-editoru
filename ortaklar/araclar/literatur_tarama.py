# /// script
# requires-python = ">=3.10"
# dependencies = ["requests"]
# ///
"""Literatür genişletme: atıf zinciri (OpenAlex) + konu taraması (OpenAlex, Scopus, PubMed).

Girdi: --tohum <tohum.json> (ör. calismalar/<alan>/ortak/literatur/literatur_tohum.json)  {"cekirdek": {"K-02": "doi", ...}, "destek": {...},
                                       "mevcut": ["doi", ...], "konular": {"3.4.1": "sorgu", ...}}
Çıktı: tohum dosyasının klasörüne adaylar.json ve adaylar.md

Kullanım: uv run ortaklar/araclar/literatur_tarama.py --tohum calismalar/<alan>/ortak/literatur/literatur_tohum.json
"""
from __future__ import annotations

import json
import math
import re
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import requests

KOK = Path(__file__).resolve().parent.parent.parent
OUT = None  # tohum dosyasının klasörü
OA = "https://api.openalex.org"
S = requests.Session()
S.headers["User-Agent"] = "literatur-tarama/0.1"
for _f in (Path(__file__).resolve().parent.parent.parent / ".env", Path.home() / ".env"):  # python-dotenv gerektirmez
    if _f.exists():
        for _s in _f.read_text(encoding="utf-8", errors="ignore").splitlines():
            _m = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)", _s)
            if _m and not _s.lstrip().startswith("#"):
                os.environ.setdefault(_m.group(1), _m.group(2).strip().strip("'\""))
ELS = os.environ.get("ELSEVIER_API_KEY")
NCBI = os.environ.get("NCBI_API_KEY")
OAKEY = os.environ.get("OPENALEX_API_KEY")  # varsa daha yüksek kota; yalnız OpenAlex isteklerine gider
ALAN = ("id,doi,display_name,publication_year,cited_by_count,type,primary_location,referenced_works,authorships,"
        "abstract_inverted_index,open_access,best_oa_location")
BU_YIL = time.localtime().tm_year


def oa(path, **params):
    for i in range(4):
        r = S.get(f"{OA}/{path}", params={**params, **({"api_key": OAKEY} if OAKEY else {})}, timeout=40)
        if r.status_code == 429:
            time.sleep(2 * (i + 1)); continue
        if r.status_code == 404:
            return None
        r.raise_for_status()
        time.sleep(0.12)
        return r.json()
    return None


def norm_doi(d):
    if not d:
        return None
    d = d.lower().strip()
    for p in ("https://doi.org/", "http://doi.org/", "doi:"):
        if d.startswith(p):
            d = d[len(p):]
    return d


def ozet_coz(inv):
    if not inv:
        return ""
    return " ".join(k for _, k in sorted((p, k) for k, ps in inv.items() for p in ps))


def kisa_ozet(oz, limit=220):
    if not oz:
        return "(özet yok)"
    m = re.search(r"(?i)\b(results?|findings?|conclusions?)[:\s]+(.{40,%d}?\.)" % limit, oz)
    return (m.group(2) if m else oz[:limit].rsplit(" ", 1)[0] + "…").strip()


def tasarim(baslik, oz, tur):
    t = f"{baslik} {oz}".lower()
    for k, ad in (("systematic review", "SD/MA"), ("meta-analys", "SD/MA"), ("guideline", "Kılavuz"), ("consensus", "Kılavuz"),
                  ("randomi", "RKÇ"), ("survey", "Kesitsel/anket"), ("questionnaire", "Kesitsel/anket"),
                  ("cross-sectional", "Kesitsel/anket"), ("cohort", "Kohort"), ("registry", "Kohort/kayıt"),
                  ("case report", "Vaka"), ("case series", "Vaka serisi")):
        if k in t:
            return ad
    return "Derleme" if tur == "review" else "Makale"


def skor(a):
    bag = len(a.get("geri_tohum", [])) + len(a.get("ileri_tohum", []))
    yas = max(1, BU_YIL - (a.get("yil") or BU_YIL) + 1)
    return (6 * bag + 6 * a.get("baslik_uyum", 0) + len(a.get("bolumler", []))
            + min(4, math.log2(1 + (a.get("atif") or 0) / yas)) + (1 if (a.get("yil") or 0) >= BU_YIL - 3 else 0))


def ozet(w):
    loc = (w.get("primary_location") or {}).get("source") or {}
    au = w.get("authorships") or []
    ilk = (au[0]["author"]["display_name"].split()[-1] if au else "?")
    return {
        "openalex": w["id"].split("/")[-1], "doi": norm_doi(w.get("doi")), "baslik": w.get("display_name"),
        "yil": w.get("publication_year"), "atif": w.get("cited_by_count", 0), "tur": w.get("type"),
        "dergi": loc.get("display_name"), "ilk_yazar": ilk,
        "oz_kisa": kisa_ozet(oz := ozet_coz(w.get("abstract_inverted_index"))),
        "tasarim": tasarim(w.get("display_name") or "", oz, w.get("type")),
        "oa_pdf": (w.get("best_oa_location") or {}).get("pdf_url") or "",
        "oa": (w.get("open_access") or {}).get("is_oa", False),
    }


def toplu_getir(ids):
    """OpenAlex ID listesi için metadata (50'lik paketler)."""
    sonuc = {}
    ids = list(ids)
    for i in range(0, len(ids), 50):
        paket = "|".join(ids[i:i + 50])
        j = oa("works", filter=f"openalex:{paket}", per_page=50, select=ALAN)
        for w in (j or {}).get("results", []):
            sonuc[w["id"].split("/")[-1]] = ozet(w)
    return sonuc


def scopus(q, n=15):
    if not ELS:
        return []
    r = S.get("https://api.elsevier.com/content/search/scopus",
              headers={"X-ELS-APIKey": ELS, "Accept": "application/json"},
              params={"query": q, "count": n, "sort": "-citedby-count"}, timeout=40)
    if not r.ok:
        print(f"  scopus {r.status_code}", file=sys.stderr); return []
    out = []
    for e in r.json()["search-results"].get("entry", []):
        if "error" in e:
            continue
        out.append({"doi": norm_doi(e.get("prism:doi")), "baslik": e.get("dc:title"),
                    "yil": int((e.get("prism:coverDate") or "0")[:4] or 0), "atif": int(e.get("citedby-count") or 0),
                    "tur": e.get("subtypeDescription"), "dergi": e.get("prism:publicationName"),
                    "ilk_yazar": (e.get("dc:creator") or "?").split()[0]})
    return out


def pubmed_sayi(q):
    p = {"db": "pubmed", "term": q, "retmode": "json", "retmax": 0}
    if NCBI:
        p["api_key"] = NCBI
    r = S.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi", params=p, timeout=30)
    return int(r.json()["esearchresult"]["count"]) if r.ok else None


def main():
    import argparse
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--tohum", required=True)
    tp = Path(ap.parse_args().tohum)
    tohum = json.loads(tp.read_text())
    OUT = tp.resolve().parent
    OUT.mkdir(parents=True, exist_ok=True)
    mevcut = {norm_doi(d) for d in tohum["mevcut"] if d}

    # 1) tohumları çöz
    tohumlar = {}
    for grup in ("cekirdek", "destek"):
        for k, doi in tohum[grup].items():
            w = oa(f"works/doi:{doi}", select=ALAN)
            if not w:
                print(f"  bulunamadı: {k} {doi}", file=sys.stderr); continue
            tohumlar[k] = (grup, w)
    print(f"tohum: {len(tohumlar)}")

    # 2) geriye doğru: kaynakçalar
    geri = defaultdict(set)
    for k, (grup, w) in tohumlar.items():
        for r in w.get("referenced_works") or []:
            geri[r.split("/")[-1]].add(k)
    # 3) ileriye doğru: yalnızca çekirdek tohumlara atıf yapanlar (en çok atıflı 40)
    ileri = defaultdict(set)
    for k, (grup, w) in tohumlar.items():
        if grup != "cekirdek":
            continue
        wid = w["id"].split("/")[-1]
        j = oa("works", filter=f"cites:{wid}", sort="cited_by_count:desc", per_page=40, select="id")
        for x in (j or {}).get("results", []):
            ileri[x["id"].split("/")[-1]].add(k)
    print(f"geri: {len(geri)} ileri: {len(ileri)}")

    # en az 2 tohumun kaynakçasında geçenler + ileri atıflar
    secili = {i for i, s in geri.items() if len(s) >= 2} | set(ileri)
    meta = toplu_getir(secili)

    adaylar = {}
    for i, m in meta.items():
        if m["doi"] in mevcut:
            continue
        m["geri_tohum"] = sorted(geri.get(i, ()))
        m["ileri_tohum"] = sorted(ileri.get(i, ()))
        m["kaynak"] = "atif_zinciri"
        adaylar[m["doi"] or i] = m

    # 4) konu taramaları
    konu_sonuc = {}
    for bolum, q in tohum["konular"].items():
        q = {"openalex": q} if isinstance(q, str) else q
        oa_q = q["openalex"]
        j = oa("works", filter=f"title_and_abstract.search:{oa_q},publication_year:>2014,type:review|article",
               sort="relevance_score:desc", per_page=15, select=ALAN)
        anahtar = [w[:5] for w in re.findall(r"[a-z]{4,}", oa_q.lower())]
        bul = []
        for w in (j or {}).get("results", []):
            m = ozet(w)
            b = (m.get("baslik") or "").lower()
            m["baslik_uyum"] = sum(k in b for k in anahtar) / max(1, len(anahtar))
            bul.append(m)
        sc = scopus(q["scopus"]) if q.get("scopus") else []
        pm = pubmed_sayi(q["pubmed"]) if q.get("pubmed") else None
        konu_sonuc[bolum] = {"sorgu": q, "pubmed_kayit": pm}
        for m in bul + sc:
            d = m.get("doi") or m.get("openalex")
            if not d or d in mevcut:
                continue
            a = adaylar.setdefault(d, {**m, "geri_tohum": [], "ileri_tohum": [], "kaynak": "konu"})
            a.setdefault("bolumler", [])
            if bolum not in a["bolumler"]:
                a["bolumler"].append(bolum)
        print(f"  {bolum}: openalex {len(bul)}, scopus {len(sc)}, pubmed {pm}")

    (OUT / "adaylar.json").write_text(json.dumps({"adaylar": list(adaylar.values()), "konular": konu_sonuc},
                                                 ensure_ascii=False, indent=1))
    # Kısa liste: Claude'un okuyacağı tek dosya (JSON'u açma). Her aday 2 satır: künye + otomatik ön kart.
    sirali = sorted(adaylar.values(), key=skor, reverse=True)
    satir = ["# Literatür adayları (kısa liste, ön kartlı)", "",
             f"Toplam {len(adaylar)} aday; ilk 30 (skor: tohum bağı, konu, yıla göre atıf, güncellik). "
             "Seçim için yeterli; ayrıntı gerekirse adaylar.json'dan yalnızca ilgili DOI.", ""]
    for n, a in enumerate(sirali[:30], 1):
        bag = len(a.get("geri_tohum", [])) + len(a.get("ileri_tohum", []))
        satir.append(f"{n}. **{a.get('ilk_yazar')} {a.get('yil')}** · {a.get('tasarim', '')} · {(a.get('baslik') or '')[:110]} · "
                     f"*{(a.get('dergi') or '')[:35]}* · {a.get('atif')} atıf · bağ {bag}"
                     f"{' · OA' if a.get('oa') else ''} · {a.get('doi')}")
        satir.append(f"   ↳ {a.get('oz_kisa', '(özet yok)')}")
    (OUT / "adaylar.md").write_text("\n".join(satir) + "\n", encoding="utf-8")
    print(f"aday: {len(adaylar)} → {OUT / 'adaylar.json'} (kısa liste: adaylar.md)")


if __name__ == "__main__":
    main()

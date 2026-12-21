# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "python-dotenv"]
# ///
"""Elsevier (Scopus) CLI. Anahtar ~/.env içindeki ELSEVIER_API_KEY'den okunur; ekrana yazılmaz.

Komutlar (çıktı JSON, stdout):
  search "<Scopus sorgusu>" [--count 25] [--start 0] [--sort -citedby-count]
  abstract <DOI>            # başlık, özet, yazarlar, dergi, yıl, atıf sayısı
  refs <DOI>                # kaynakça (REF görünümü; kurum yetkisi gerekir)
  check                     # kurum yetkisi var mı (authenticate)
  pdf <DOI> <çıktı.pdf>     # ScienceDirect tam metin PDF (kurum yetkisi gerekir)

Erişim (kurum ağı dışında): Scopus Search STANDARD + Abstract Retrieval çalışır.
ScienceDirect tam metin / COMPLETE görünüm üniversite IP'si veya VPN ister (401/403).
"""
import argparse, json, os, sys
import dotenv, requests

dotenv.load_dotenv(os.path.expanduser("~/.env"))
KEY = os.environ.get("ELSEVIER_API_KEY")
if not KEY:
    sys.exit("ELSEVIER_API_KEY bulunamadı (~/.env).")
H = {"X-ELS-APIKey": KEY, "Accept": "application/json"}
if os.environ.get("ELSEVIER_INSTTOKEN"):
    H["X-ELS-Insttoken"] = os.environ["ELSEVIER_INSTTOKEN"]
B = "https://api.elsevier.com/content"


def get(url, **params):
    r = requests.get(url, headers=H, params=params, timeout=40)
    if not r.ok:
        sys.exit(f"HTTP {r.status_code}: {r.text[:300]}")
    return r.json()


def search(q, count, start, sort):
    j = get(f"{B}/search/scopus", query=q, count=count, start=start, sort=sort)["search-results"]
    out = [{
        "title": e.get("dc:title"), "first_author": e.get("dc:creator"),
        "journal": e.get("prism:publicationName"), "year": (e.get("prism:coverDate") or "")[:4],
        "doi": e.get("prism:doi"), "type": e.get("subtypeDescription"),
        "cited_by": int(e.get("citedby-count") or 0), "open_access": e.get("openaccessFlag"),
        "scopus_id": (e.get("dc:identifier") or "").replace("SCOPUS_ID:", ""),
    } for e in j.get("entry", []) if "error" not in e]
    return {"total": int(j.get("opensearch:totalResults", 0)), "start": start, "results": out}


def abstract(doi):
    r = get(f"{B}/abstract/doi/{doi}")["abstracts-retrieval-response"]
    c = r.get("coredata", {})
    auth = r.get("authors", {}) or {}
    names = [a.get("ce:indexed-name") for a in (auth.get("author") or [])]
    return {"title": c.get("dc:title"), "doi": c.get("prism:doi"), "journal": c.get("prism:publicationName"),
            "year": (c.get("prism:coverDate") or "")[:4], "cited_by": c.get("citedby-count"),
            "authors": names, "abstract": c.get("dc:description")}


def refs(doi):
    r = get(f"{B}/abstract/doi/{doi}", view="REF")["abstracts-retrieval-response"]
    items = ((r.get("references") or {}).get("reference")) or []
    return [{"title": i.get("title"), "doi": i.get("prism:doi"), "year": (i.get("prism:coverDate") or "")[:4],
             "source": i.get("sourcetitle")} for i in items]


def check():
    r = requests.get("https://api.elsevier.com/content/article/entitlement/doi/10.1016/j.jconrel.2011.10.005", headers=H, timeout=30)
    return {"tam_metin_yetkisi": r.ok, "durum": r.status_code, "insttoken": "X-ELS-Insttoken" in H,
            "not": "403 = istek bir kuruma bağlanamıyor: kurum ağı/VPN veya ELSEVIER_INSTTOKEN gerekli" if not r.ok else "tamam"}


def pdf(doi, out):
    r = requests.get(f"{B}/article/doi/{doi}", headers={**H, "Accept": "application/pdf"}, timeout=90)
    if not r.ok or "pdf" not in r.headers.get("content-type", ""):
        sys.exit(f"HTTP {r.status_code}: {r.text[:200]}")
    open(out, "wb").write(r.content)
    return {"doi": doi, "dosya": out, "bayt": len(r.content)}


ap = argparse.ArgumentParser()
sp = ap.add_subparsers(dest="cmd", required=True)
s = sp.add_parser("search"); s.add_argument("q"); s.add_argument("--count", type=int, default=25)
s.add_argument("--start", type=int, default=0); s.add_argument("--sort", default="-citedby-count")
sp.add_parser("abstract").add_argument("doi")
sp.add_parser("refs").add_argument("doi")
sp.add_parser("check")
p = sp.add_parser("pdf"); p.add_argument("doi"); p.add_argument("out")
a = ap.parse_args()
res = {"search": lambda: search(a.q, a.count, a.start, a.sort),
       "abstract": lambda: abstract(a.doi), "refs": lambda: refs(a.doi),
       "check": check, "pdf": lambda: pdf(a.doi, a.out)}[a.cmd]()
print(json.dumps(res, ensure_ascii=False, indent=1))

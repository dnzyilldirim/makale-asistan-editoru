# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "pypdf>=4.0"]
# ///
"""Fikir (seed) → ilk kaynaklar → tohum → literatür genişletme → PDF indirme.

Komutlar (hepsi --calisma KOD ya da --konu KONU ister):
  fikir baslangic "İngilizce anahtar kelimeler" [--n 8] [--yil 2015]
        Konuya giriş için derleme/kılavuz ağırlıklı başlangıç okuma listesi → literatur/baslangic.json + .md
  fikir tohum DOI [DOI ...] [--alt-konu "ad=sorgu" ...]
        Kullanıcının okuduğu kaynaklardan literatur/literatur_tohum.json (literatur_tarama.py girdisi)
  fikir indir --liste baslangic|adaylar|DOSYA.json [--sec DOI ...] [--ilk 20] [--indirilenler ~/Downloads]
        Açık erişimli PDF'leri kendisi indirir; kalanlar için indirme sayfası açar (DOI bağlantısı,
        "İndirdim" ve "Tamamla" düğmeleri). Tamamla'ya basılınca İndirilenler'e yeni inen PDF'leri
        kaynaklarla eşleştirir, kaynaklar/pdf/ altına ID'li adla taşır, yarım inmiş dosyaları ve
        kopyaları siler, kütüphaneye ekler ve kapanır. Arka planda çalıştır; bitince özet yazar.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import requests

logging.getLogger("pypdf").setLevel(logging.ERROR)
KOK = Path(__file__).resolve().parent.parent.parent
OA = "https://api.openalex.org"
UA = {"User-Agent": "makale-asistan-editoru/1.0"}


def _oakey() -> dict:
    """OPENALEX_API_KEY (ortam ya da ~/.env) varsa OpenAlex isteğine eklenecek parametre; yalnız OpenAlex'e gider."""
    k = os.environ.get("OPENALEX_API_KEY")
    f = Path.home() / ".env"
    if not k and f.exists():
        m = re.search(r"^\s*(?:export\s+)?OPENALEX_API_KEY\s*=\s*(.+)$", f.read_text(encoding="utf-8", errors="ignore"), re.M)
        k = m.group(1).strip().strip("'\"") if m else None
    return {"api_key": k} if k else {}


OAKEY = _oakey()


def klasor(a) -> Path:
    if a.alan:
        return KOK / "calismalar" / a.alan / "ortak"
    if a.calisma:
        v = json.loads((KOK / "calismalar" / "calismalar.json").read_text(encoding="utf-8"))
        for c in v["aktif"] + v["arsiv"]:
            if c["kod"] == a.calisma:
                return KOK / c["klasor"]
        sys.exit(f"Çalışma bulunamadı: {a.calisma}")
    sys.exit("--calisma KOD ya da --konu KONU ver.")


def ndoi(d: str) -> str:
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", (d or "").strip()).lower()


def eser(w: dict) -> dict:
    a = (w.get("authorships") or [{}])
    ilk = ((a[0].get("author") or {}).get("display_name") or "").split(" ")[-1] if a else ""
    loc = w.get("best_oa_location") or {}
    pdfs = [x.get("pdf_url") for x in [loc] + (w.get("locations") or []) if x and x.get("pdf_url")]
    return {"oz": ozet_coz(w.get("abstract_inverted_index")), "oa_pdfler": list(dict.fromkeys(pdfs)), "doi": ndoi(w.get("doi") or ""), "baslik": w.get("title") or w.get("display_name") or "",
            "yil": w.get("publication_year"), "atif": w.get("cited_by_count", 0), "tur": w.get("type"),
            "dergi": ((w.get("primary_location") or {}).get("source") or {}).get("display_name") or "",
            "ilk_yazar": ilk, "oa_pdf": loc.get("pdf_url") or "", "oa": (w.get("open_access") or {}).get("is_oa")}


def ozet_coz(inv) -> str:
    if not inv:
        return ""
    yer = sorted((i, k) for k, v in inv.items() for i in v)
    return " ".join(k for _, k in yer)


BOS = set("and or of the in on for with to a an by from at as is are vs versus among".split())


def kokler(q: str) -> list[str]:
    return [w[:6] for w in re.findall(r"[a-z0-9]{3,}", q.lower()) if w not in BOS]


def kapsama(e: dict, kk: list[str]) -> float:
    m = " ".join(w[:6] for w in re.findall(r"[a-z0-9]{3,}", f"{e['baslik']} {e.get('oz', '')}".lower()))
    return sum(k in m.split() for k in kk) / len(kk) if kk else 1.0


# ---------- baslangic ----------
def baslangic(a):
    """Alaka sırası: başlık+özette arama, kavram kapsaması ≥%60, sonra kılavuz > derleme > atıf/yıl bileşik puan."""
    d = klasor(a) / "literatur"
    d.mkdir(parents=True, exist_ok=True)
    kk = kokler(a.konu)
    q = re.sub(r"[,|]", " ", a.konu)
    aday, gor = [], set()
    for filtre in (f"type:review,publication_year:>{a.yil - 1}",
                   f"publication_year:>{a.yil - 1},title.search:guideline|consensus|recommendations",
                   f"publication_year:>{a.yil - 1},type:article|review"):
        try:
            r = requests.get(f"{OA}/works", headers=UA, timeout=30, params={
                "search": q, "filter": filtre, "sort": "relevance_score:desc", "per-page": 50, **OAKEY}).json()
        except Exception:
            continue
        for w in r.get("results", []):
            e = eser(w)
            if not e["doi"] or e["doi"] in gor:
                continue
            gor.add(e["doi"])
            t = (w.get("title") or "").lower()
            e["neden"] = ("kılavuz/uzlaşı" if re.search(r"guideline|consensus|recommendation|position statement", t)
                          else "derleme" if w.get("type") == "review" or re.search(r"\breview\b|clinical guide|overview|update on", t)
                          else "çok atıf alan özgün çalışma")
            e["kapsama"] = round(kapsama(e, kk), 2)
            yas = max(1, time.localtime().tm_year - (e["yil"] or 2000) + 1)
            e["puan"] = round(10 * e["kapsama"] + {"kılavuz/uzlaşı": 4, "derleme": 3}.get(e["neden"], 0)
                              + min(4, (1 + (e["atif"] or 0) / yas) ** 0.5 / 2) + (1 if yas <= 3 else 0), 2)
            aday.append(e)
    esik = 0.6 if len(kk) > 2 else 0.5
    sonuc = sorted([e for e in aday if e["kapsama"] >= esik], key=lambda e: -e["puan"])
    if len(sonuc) < a.n:  # yeterince yoksa en yakınları ekle
        sonuc += sorted([e for e in aday if e not in sonuc], key=lambda e: -e["puan"])[: a.n - len(sonuc)]
    sonuc = sonuc[: a.n]
    for e in sonuc:
        e.pop("oz", None)
    for i, e in enumerate(sonuc, 1):
        e["id"] = f"B-{i:02d}"
    (d / "baslangic.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Başlangıç okuma listesi — \"{a.konu}\"", "",
          "Önce bunları okuyun (öncelik sırasıyla). Okuduklarınızdan işe yarayanları söyleyin; literatür onlardan genişletilecek.", ""]
    for e in sonuc:
        md.append(f"- **{e['id']}** {e['ilk_yazar']} {e['yil']}. {e['baslik']}. *{e['dergi']}* — {e['neden']}, {e['atif']} atıf"
                  f"{' · açık erişim' if e['oa'] else ''} · https://doi.org/{e['doi']}")
    (d / "baslangic-okuma.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    for e in sonuc:  # Claude'a giden kısa çıktı
        print(f"{e['id']} | {e['ilk_yazar']} {e['yil']} | {e['baslik'][:85]} | {e['neden']} | {e['atif']} atıf{' | OA' if e['oa'] else ''}")
    print(f"→ {(d / 'baslangic-okuma.md').relative_to(KOK)}")


# ---------- tohum ----------
def tohum(a):
    d = klasor(a) / "literatur"
    d.mkdir(parents=True, exist_ok=True)
    f = d / "literatur_tohum.json"
    t = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"cekirdek": {}, "destek": {}, "mevcut": [], "konular": {}}
    var = {ndoi(x) for x in t["cekirdek"].values()}
    for doi in map(ndoi, a.doi):
        if doi not in var:
            t["cekirdek"][f"K-{len(t['cekirdek']) + 1:02d}"] = doi
            var.add(doi)
    for k in a.alt_konu or []:
        ad, _, q = k.partition("=")
        t["konular"][ad.strip()] = q.strip()
    t["mevcut"] = sorted(set(t["mevcut"]) | var)
    f.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Tohum: {f.relative_to(KOK)} · {len(t['cekirdek'])} çekirdek, {len(t['konular'])} konu sorgusu")
    print(f"Sonraki: uv run ortaklar/araclar/literatur_tarama.py --tohum {f.relative_to(KOK)}")


# ---------- indir ----------
def liste_oku(a, d: Path) -> list[dict]:
    yol = {"baslangic": d / "literatur" / "baslangic.json", "adaylar": d / "literatur" / "adaylar.json"}.get(a.liste, Path(a.liste))
    v = json.loads(Path(yol).read_text(encoding="utf-8"))
    v = v.get("adaylar", v) if isinstance(v, dict) else v
    sec = {ndoi(x) for x in a.sec or []}
    v = [x for x in v if x.get("doi") and (not sec or ndoi(x["doi"]) in sec)]
    return v[: a.ilk] if a.ilk else v


def oa_adaylari(e: dict) -> list[str]:
    """OpenAlex'teki tüm PDF konumları, sonra Europe PMC (PMC tam metni)."""
    u = list(dict.fromkeys([e.get("oa_pdf")] + (e.get("oa_pdfler") or [])))
    try:
        r = requests.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", timeout=20,
                         params={"query": f'DOI:"{e["doi"]}"', "format": "json", "resultType": "lite"}).json()
        pmc = next((x.get("pmcid") for x in r.get("resultList", {}).get("result", []) if x.get("pmcid")), None)
        if pmc:
            u.append(f"https://europepmc.org/articles/{pmc}?pdf=render")
    except Exception:
        pass
    return [x for x in u if x]


def oa_bilgi(e: dict) -> dict:
    if "oa_pdfler" in e:
        return e
    try:
        w = requests.get(f"{OA}/works/doi:{e['doi']}", headers=UA, params=OAKEY, timeout=20).json()
        e.update({k: v for k, v in eser(w).items() if k in ("oa_pdf", "oa", "oa_pdfler") or not e.get(k)})
    except Exception:
        e.setdefault("oa_pdf", ""); e.setdefault("oa_pdfler", [])
    return e


def inen_kayit(pdfd: Path) -> dict:
    """DOI → dosya adı (kaynaklar/pdf/.indirilenler.json) + kütüphane indeksindeki DOI'ler."""
    f = pdfd / ".indirilenler.json"
    v = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    ind = pdfd.parent / "kutuphane" / "indeks.json"
    if ind.exists():
        for m in json.loads(ind.read_text(encoding="utf-8")).values():
            if m.get("doi"):
                v.setdefault(ndoi(m["doi"]), Path(m.get("dosya", "")).name)
    return {k: n for k, n in v.items() if (pdfd / n).exists()}


def kaydet(pdfd: Path, e: dict) -> Path:
    f = pdfd / ".indirilenler.json"
    v = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    v[e["doi"]] = dosya_adi(e)
    f.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
    return pdfd / dosya_adi(e)


def dosya_adi(e: dict) -> str:
    y = re.sub(r"[^A-Za-z]", "", e.get("ilk_yazar") or "Yazar")[:20] or "Yazar"
    return f"{e['id']}_{y}_{e.get('yil') or ''}.pdf"


def pdf_metni(p: Path, sayfa=2) -> str:
    """İlk 2 sayfa + son sayfa + PDF üst verisi (başlık, konu, XMP'deki DOI) + dosya adı."""
    parca = [p.stem.replace("_", " ")]
    try:
        from pypdf import PdfReader
        r = PdfReader(str(p))
        n = len(r.pages)
        parca += [(r.pages[i].extract_text() or "") for i in sorted({*range(min(sayfa, n)), n - 1} - {-1})]
        md = r.metadata or {}
        parca += [str(md.get(k) or "") for k in ("/Title", "/Subject", "/doi", "/Keywords")]
        try:
            parca.append(r.xmp_metadata.xml.toxml()[:20000] if r.xmp_metadata else "")
        except Exception:
            pass
    except Exception:
        pass
    return " ".join(parca)


def eslesme_puani(e: dict, metin: str) -> float:
    """DOI geçiyorsa 100; değilse başlık kelime oranı ×70 + ilk yazar 15 + yıl 10. Eşik 60."""
    m = re.sub(r"\s+", " ", metin).lower()
    if e["doi"] and e["doi"] in m.replace(" ", ""):
        return 100.0
    k = re.findall(r"[a-z]{5,}", (e.get("baslik") or "").lower())
    p = 70 * sum(w in m for w in k) / len(k) if k else 0
    y = (e.get("ilk_yazar") or "").lower()
    p += 15 if len(y) > 2 and y in m else 0
    p += 10 if e.get("yil") and str(e["yil"]) in m else 0
    return p


def eslesir(e: dict, metin: str) -> bool:
    return eslesme_puani(e, metin) >= 60


def ozet_hash(f: Path) -> str:
    return hashlib.sha256(f.read_bytes()).hexdigest()


def indirilenler_klasoru(v: str) -> Path:
    """Varsayılan: macOS/Linux ~/Downloads; Windows'ta kayıt defterindeki gerçek İndirilenler klasörü."""
    if v != "~/Downloads" or os.name != "nt":
        return Path(v).expanduser()
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as k:
            return Path(winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0])
    except Exception:
        return Path.home() / "Downloads"


def indir(a):
    d = klasor(a)
    pdfd = d / "kaynaklar" / "pdf"
    pdfd.mkdir(parents=True, exist_ok=True)
    (d / "literatur").mkdir(parents=True, exist_ok=True)
    lst = liste_oku(a, d)
    no = max([int(m.group(1)) for f in pdfd.glob("L-*.pdf") if (m := re.match(r"L-(\d+)", f.name))] + [0])
    var = inen_kayit(pdfd)
    kalan, inen, onceden = [], [], 0
    for e in lst:
        e["doi"] = ndoi(e["doi"])
        if e["doi"] in var:
            onceden += 1
            continue
        e = oa_bilgi(e)
        if not e.get("id") or not str(e["id"]).startswith(("B-", "L-", "K-")):
            no += 1
            e["id"] = f"L-{no:02d}"
        ok = False
        for u in oa_adaylari(e):
            try:
                r = requests.get(u, headers={"User-Agent": "Mozilla/5.0"}, timeout=40)
                if r.content[:4] == b"%PDF":
                    kaydet(pdfd, e).write_bytes(r.content)
                    inen.append(e); ok = True
                    break
            except Exception:
                pass
        if not ok:
            kalan.append(e)
    print(f"Önceden inmiş: {onceden} · otomatik inen: {len(inen)} · elle indirilecek: {len(kalan)}")
    if not kalan:
        return tamamla_son(a, d, inen, [], [])
    sayfa_ac(a, d, kalan, inen)


SAYFA = """<!doctype html><html lang="tr"><meta charset="utf-8"><title>Kaynak indirme</title>
<style>body{font:15px system-ui;margin:2em auto;max-width:1100px;color:#222}table{border-collapse:collapse;width:100%;table-layout:fixed}
td{border-bottom:1px solid #ddd;padding:.45em .4em;white-space:nowrap;vertical-align:middle}td.n{width:2em;color:#888}
td.t{overflow:hidden;text-overflow:ellipsis;cursor:default}td.d{width:34em;text-align:right}
tr.atla td.t{color:#bbb;font-style:italic}a.b.tik{background:#e3f2fd;border-color:#90caf9}#sayac{color:#555;margin:.3em 0 1em}
a.b,button{display:inline-block;padding:.3em .7em;border:1px solid #888;border-radius:6px;background:#f6f6f6;color:#222;
text-decoration:none;cursor:pointer;font:inherit;margin:0 .1em}button.ok{background:#2e7d32;color:#fff;border-color:#2e7d32}
tr.bitti td.t{text-decoration:line-through;color:#999}#tm,#bt{font-size:17px;padding:.6em 1.6em;border-radius:6px;margin-right:.5em}#tm{background:#1565c0;color:#fff;border:1px solid #1565c0}#bt{background:#fff;color:#1565c0;border:1px solid #1565c0}#tm:disabled,#bt:disabled{opacity:.5;cursor:wait}
#sonuc{white-space:pre-wrap;margin-top:1em}</style>
<h2>Kaynakları indirin</h2>
<p>Her satırda <b>Makaleyi aç</b>'a tıklayın, açılan sayfadan PDF'i indirin (kurum girişi gerekebilir), sonra <b>İndirdim</b>'e basın.
Dosyaları yeniden adlandırmayın, taşımayın; İndirilenler klasöründe kalsın. Hepsi bitince en alttaki <b>Tamamla</b>'ya basın.
Erişemediğiniz makale için <b>Erişemedim</b>'e basın; o kaynak atlanır.
Tam başlığı görmek için imleci başlığın üstüne getirin. İzlenen klasör: <b>__KLASOR__</b></p><div id="sayac"></div>
<table>__SATIRLAR__</table><p><button id="tm" onclick="tamamla(false)">Tamamla</button>
<button id="bt" onclick="tamamla(true)" style="display:none">Bunları atla, bitir</button></p><div id="sonuc"></div>
<script>
const K='indir-__ANAHTAR__';let s=JSON.parse(localStorage.getItem(K)||'{}'),x=JSON.parse(localStorage.getItem(K+'x')||'{}');
function boya(){const bs=document.querySelectorAll('button[data-doi]');let n=0;bs.forEach(b=>{const v=s[b.dataset.doi],z=x[b.dataset.doi],tr=b.closest('tr');
 b.className=v?'ok':'';b.textContent=v?'İndirildi ✓':'İndirdim';tr.classList.toggle('bitti',!!v);tr.classList.toggle('atla',!!z);
 tr.querySelector('button.x').textContent=z?'Geri al':'Erişemedim';if(v||z)n++});
 document.getElementById('sayac').textContent=n+' / '+bs.length+' işaretlendi'}
function kaydet(){localStorage.setItem(K,JSON.stringify(s));localStorage.setItem(K+'x',JSON.stringify(x));boya()}
function isaret(b){s[b.dataset.doi]=!s[b.dataset.doi];if(s[b.dataset.doi])x[b.dataset.doi]=false;kaydet()}
function atla(b){const d=b.dataset.d;x[d]=!x[d];if(x[d])s[d]=false;kaydet()}
document.addEventListener('click',ev=>{if(ev.target.matches('a.b'))ev.target.classList.add('tik')});
async function tamamla(bitir){const o=document.getElementById('sonuc'),tm=document.getElementById('tm'),bt=document.getElementById('bt');
 tm.disabled=bt.disabled=true;o.textContent='Dosyalar yerleştiriliyor…';
 const r=await (await fetch('/tamamla',{method:'POST',body:JSON.stringify({isaretli:Object.keys(s).filter(k=>s[k]),atla:Object.keys(x).filter(k=>x[k]),bitir})})).json();
 if(!r.bitti){document.querySelectorAll('button[data-doi]').forEach(b=>{if(!r.eksik.includes(b.dataset.doi))b.closest('tr').remove();
  else{s[b.dataset.doi]=false}});localStorage.setItem(K,JSON.stringify(s));boya();
  o.textContent=r.rapor;tm.textContent='Tekrar dene';bt.style.display='inline-block';tm.disabled=bt.disabled=false;return}
 const t=r.rapor;localStorage.removeItem(K);localStorage.removeItem(K+'x');tm.style.display=bt.style.display='none';
 let n=10;const yaz=()=>o.textContent=t+'\\n\\nBu sekme '+n+' saniye içinde kapanacak; asistan devam ediyor.';yaz();
 const z=setInterval(()=>{n--;if(n>0)return yaz();clearInterval(z);window.close();
  o.textContent=t+'\\n\\nTarayıcı sekmeyi kendiliğinden kapatmaya izin vermedi; bu sekmeyi kapatabilirsiniz.'},1000)}
boya();</script></html>"""


def sayfa_ac(a, d: Path, kalan: list[dict], inen: list[dict]):
    satir = []
    for i, e in enumerate(kalan, 1):
        q = requests.utils.quote(e.get("baslik") or e["doi"])
        kunye = f"{e.get('ilk_yazar') or ''} {e.get('yil') or ''}"
        tam = f"{e.get('baslik') or ''} — {kunye} · {e.get('dergi') or ''} · doi:{e['doi']}"
        satir.append(
            f"<tr><td class=n>{i}</td><td class=t title='{html.escape(tam, quote=True)}'><b>{html.escape(kunye)}</b> · "
            f"{html.escape(e.get('baslik') or '')}</td><td class=d>"
            f"<a class=b target=_blank href='https://doi.org/{html.escape(e['doi'])}'>Makaleyi aç</a>"
            f"<a class=b target=_blank href='https://scholar.google.com/scholar?q={q}'>Scholar</a>"
            f"<a class=b target=_blank href='https://pubmed.ncbi.nlm.nih.gov/?term={requests.utils.quote(e['doi'])}'>PubMed</a>"
            f"<button data-doi='{html.escape(e['doi'])}' onclick='isaret(this)'>İndirdim</button>"
            f"<button class=x data-d='{html.escape(e['doi'])}' onclick='atla(this)'>Erişemedim</button></td></tr>")
    baslama = time.time() - 5
    sayfa = (SAYFA.replace("__SATIRLAR__", "".join(satir)).replace("__ANAHTAR__", str(int(baslama)))
             .replace("__KLASOR__", html.escape(str(indirilenler_klasoru(a.indirilenler)))))
    (d / "literatur" / "indirilecekler.html").write_text(sayfa, encoding="utf-8")
    bitti = threading.Event()
    durum = {"bekleyen": list(kalan), "yerlesen": list(inen), "silinen": 0, "toplam": len(kalan) + len(inen)}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass

        def do_GET(self):
            b = sayfa.encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

        def do_POST(self):
            g = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            durum["atla"] = set(g.get("atla", []))
            son = yerlestir(a, d, durum, set(g.get("isaretli", [])), baslama, bool(g.get("bitir")))
            b = json.dumps(son, ensure_ascii=False).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            if son["bitti"]:
                bitti.set()

    srv = HTTPServer(("127.0.0.1", 0), H)
    url = f"http://127.0.0.1:{srv.server_port}/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"İndirme sayfası açıldı: {url} (Tamamla bekleniyor; en fazla 6 saat)", flush=True)
    webbrowser.open(url)
    bitti.wait(timeout=6 * 3600)
    time.sleep(1)
    srv.shutdown()
    if not bitti.is_set():
        print("Süre doldu; Tamamla'ya basılmadı. Tekrar: aynı fikir indir komutu (inenler atlanır).")


def yerlestir(a, d: Path, durum: dict, isaretli: set, baslama: float, bitir: bool) -> dict:
    dl = indirilenler_klasoru(a.indirilenler)
    pdfd = d / "kaynaklar" / "pdf"
    yeni = sorted([f for f in dl.iterdir() if f.stat().st_mtime >= baslama], key=lambda f: f.stat().st_mtime)
    yarim = [f for f in yeni if f.suffix.lower() in (".crdownload", ".part", ".download", ".partial")]
    pdfler = [f for f in yeni if f.is_file() and f.suffix.lower() == ".pdf"]
    tasinan, kopya, bekleyen = [], [], durum["bekleyen"]
    atla = set(durum.get("atla", ()))
    for f in pdfler:
        m = pdf_metni(f)
        puan = [(eslesme_puani(e, m), i) for i, e in enumerate(bekleyen)]
        p, i = max(puan, default=(0, -1))
        if p >= 60:
            e = bekleyen[i]
            hedef = kaydet(pdfd, e)
            shutil.move(str(f), str(hedef))
            durum.setdefault("hash", {})[ozet_hash(hedef)] = e["doi"]
            tasinan.append(e); bekleyen.remove(e)
            continue
        # kopya yalnızca birebir aynı dosya (SHA-256) ya da DOI tam eşleşmesiyse silinir
        h = ozet_hash(f)
        if h in durum.get("hash", {}) or any(eslesme_puani(e, m) == 100 for e in tasinan + durum["yerlesen"]):
            kopya.append(f)
    for f in kopya:
        f.unlink(missing_ok=True)
    simdi, kalan_yarim = time.time(), []
    for f in yarim:  # yarım dosyalar yalnızca bitirirken ve 15 sn'dir değişmiyorsa silinir (Safari .download klasör olabilir)
        if bitir and simdi - f.stat().st_mtime > 15:
            shutil.rmtree(f, ignore_errors=True) if f.is_dir() else f.unlink(missing_ok=True)
            durum["silinen"] += 1
        else:
            kalan_yarim.append(f.name)
    eslesmeyen = [f.name for f in pdfler if f.exists()]
    durum["yerlesen"] += tasinan
    durum["silinen"] += len(kopya)
    atlanan = [e for e in bekleyen if e["doi"] in atla]
    bekleyen[:] = [e for e in bekleyen if e["doi"] not in atla]
    durum.setdefault("atlanan", []).extend(atlanan)
    if kalan_yarim and not bitir:
        eslesmeyen.append("(hâlâ iniyor: " + ", ".join(kalan_yarim) + ")")
    if bekleyen and not bitir:
        ara = [f"Bu turda yerleştirilen: {len(tasinan)}"] + [f"  {e['id']}: {(e.get('baslik') or '')[:80]}" for e in tasinan]
        ara.append(f"Henüz bulunamayan: {len(bekleyen)} — PDF'i tarayıcıda açıldıysa indirme simgesiyle (↓) kaydedip 'Tekrar dene'ye basın.")
        if eslesmeyen:
            ara.append("Listeyle eşleşmeyen yeni PDF'ler (dokunulmadı): " + ", ".join(eslesmeyen))
        return {"rapor": "\n".join(ara), "eksik": [e["doi"] for e in bekleyen], "bitti": False}
    rapor = tamamla_son(a, d, durum["yerlesen"], bekleyen + durum["atlanan"], eslesmeyen, isaretli, durum["silinen"],
                        toplam=durum["toplam"], atlanan={e["doi"] for e in durum["atlanan"]})
    return {"rapor": rapor, "eksik": [], "bitti": True}


def zotero_ekle(yerlesen, d: Path) -> str:
    """Ayarlarda "zotero": true ise yerleşen PDF'leri künyesiyle Zotero'ya ekler (konu adı koleksiyon olur)."""
    try:
        ay = json.loads((KOK / "ortaklar" / "ayarlar.json").read_text(encoding="utf-8"))
    except Exception:
        return ""
    if not ay.get("zotero") or not yerlesen or not shutil.which("zotero-cli"):
        return ""
    ok = 0
    for e in yerlesen:
        pdf = d / "kaynaklar" / "pdf" / dosya_adi(e)
        pdf = pdf if pdf.exists() else None
        r = subprocess.run([sys.executable, str(KOK / "ortaklar" / "araclar" / "zotero"), "ekle", e["doi"],
                            *(["--pdf", str(pdf)] if pdf else [])], capture_output=True, text=True)
        ok += r.returncode == 0 and ": hata" not in r.stdout
    return f"Zotero'ya eklendi: {ok}/{len(yerlesen)}"


def tamamla_son(a, d, yerlesen, eksik, eslesmeyen, isaretli=frozenset(), silinen=0, toplam=None, atlanan=frozenset()) -> str:
    hedef = ["--calisma", a.calisma] if a.calisma else ["--konu", a.alan]
    subprocess.run([sys.executable, str(KOK / "ortaklar" / "araclar" / "kaynak_kutuphane.py"), "tara",
                    str(d / "kaynaklar" / "pdf"), *hedef], capture_output=True, text=True)
    zot = zotero_ekle(yerlesen, d)
    toplam = toplam or len(yerlesen) + len(eksik)
    ozet = f"{toplam} makaleden {len(yerlesen)}'i kütüphanenize eklendi"
    ozet += (f"; {len(eksik)} tanesi eklenemedi." if eksik else ".")
    sat = [ozet, "", f"Yerleştirildi: {len(yerlesen)} PDF → {(d / 'kaynaklar' / 'pdf').relative_to(KOK)} (kütüphaneye eklendi)"]
    sat += [f"  {e['id']}: {(e.get('baslik') or '')[:80]}" for e in yerlesen]
    if eksik:
        sat.append(f"Bulunamadı: {len(eksik)}" + (" (İndirdim işaretli olanlar dahil)" if isaretli else ""))
        sat += [f"  {e['id']}: {(e.get('baslik') or '')[:80]} · doi:{e['doi']}"
                + (" [erişilemedi, atlandı]" if e["doi"] in atlanan
                   else " [İndirdim işaretli — dosya bulunamadı]" if e["doi"] in isaretli else "") for e in eksik]
    if eslesmeyen:
        sat.append("İndirilenler'de bırakılan, listeyle eşleşmeyen PDF'ler: " + ", ".join(eslesmeyen))
    if silinen:
        sat.append(f"Temizlenen kalıntı (yarım inmiş/kopya): {silinen}")
    if zot:
        sat.append(zot)
    rapor = "\n".join(sat)
    (d / "literatur" / "indirme-raporu.md").write_text(f"# İndirme raporu ({time.strftime('%Y-%m-%d %H:%M')})\n\n{rapor}\n", encoding="utf-8")
    h = d / "literatur" / "indirilecekler.html"
    if h.exists():
        h.unlink()
    print(rapor, flush=True)
    return rapor


def main():
    p = argparse.ArgumentParser(prog="fikir", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    o = argparse.ArgumentParser(add_help=False)
    o.add_argument("--calisma"); o.add_argument("--konu", "--alan", dest="alan")
    s = p.add_subparsers(dest="k", required=True)
    b = s.add_parser("baslangic", parents=[o]); b.add_argument("konu"); b.add_argument("--n", type=int, default=8)
    b.add_argument("--yil", type=int, default=2015)
    t = s.add_parser("tohum", parents=[o]); t.add_argument("doi", nargs="+"); t.add_argument("--alt-konu", dest="alt_konu", action="append")
    i = s.add_parser("indir", parents=[o]); i.add_argument("--liste", default="baslangic"); i.add_argument("--sec", nargs="*")
    i.add_argument("--ilk", type=int, default=0); i.add_argument("--indirilenler", default="~/Downloads")
    a = p.parse_args()
    {"baslangic": baslangic, "tohum": tohum, "indir": indir}[a.k](a)


if __name__ == "__main__":
    main()

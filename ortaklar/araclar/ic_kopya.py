"""İç kopya: belgeyi departmanların kullanacağı sabit kimlikli parçalara böler (kullanıcı görmez).

  ic-kopya olustur <belge> [--cikti KLASOR]   (PDF ise önce yanına Word kopyası; görünen belge o olur)
                                              .ic/dizin.json + .ic/parcalar/<kimlik>.md (yalnız değişenler yenilenir)
  ic-kopya durum <belge> [--cikti KLASOR]     belge son iç kopyadan beri değişti mi; değişen parçalar
  ic-kopya geri-yaz <belge> <kimlik> <yeni_metin.md> [--cikti KLASOR]
                                              görünen belgedeki o paragrafı yenisiyle değiştirir (md, txt, docx)

Kimlikler: bölüm B01, paragraf B01.P03, tablo B01.T01, kaynakça maddesi KAY.R001. Belge değişince
metni aynı kalan parça kimliğini korur; yeni parça boştaki ilk numarayı alır.
İç kopyada TC kimlik no, telefon ve e-posta yer tutucuyla değiştirilir (ad gibi diğer kişisel verileri
rapor departmanı yer tutucuya çevirir). Asıl belgeye yalnız `geri-yaz` dokunur.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

KAYNAKCA = re.compile(r"^\s*(\d+[.)]?\s*)?(kaynaklar|kaynakça|kaynakca|references|bibliography|literatür listesi)\s*$", re.I)
NUMARALI_BASLIK = re.compile(r"^\s*(\d+(\.\d+)*\.?|[IVX]+\.)\s+\S.{0,80}$")
MASKE = [
    (re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)"), "[KİŞİSEL BİLGİ: TC kimlik no — siz ekleyin]"),
    (re.compile(r"(?<!\d)(?:\+?90[\s-]?)?0?5\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)"), "[KİŞİSEL BİLGİ: telefon — siz ekleyin]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[KİŞİSEL BİLGİ: e-posta — siz ekleyin]"),
]


def iz(t: str) -> str:
    return hashlib.sha1(re.sub(r"\s+", " ", t).strip().encode("utf-8")).hexdigest()[:10]


def maskele(t: str) -> str:
    for d, y in MASKE:
        t = d.sub(y, t)
    return t


# ---------- okuma: [(tur, metin)]  tur: baslik | paragraf | tablo ----------
def oku(belge: Path) -> list[tuple[str, str]]:
    e = belge.suffix.lower()
    if e in (".md", ".txt"):
        return _oku_md(belge.read_text(encoding="utf-8", errors="ignore"))
    if e == ".docx":
        return _oku_docx(belge)
    if e == ".pdf":
        return _oku_pdf(belge)
    sys.exit(f"Desteklenmeyen biçim: {e} (md, txt, docx, pdf)")


def _oku_md(s: str) -> list[tuple[str, str]]:
    out, blok = [], []

    def bitir():
        if blok:
            t = "\n".join(blok).strip()
            if t:
                out.append(("tablo" if all(x.lstrip().startswith("|") for x in blok if x.strip()) else "paragraf", t))
            blok.clear()

    for satir in s.splitlines():
        if re.match(r"^#{1,6}\s", satir):
            bitir(); out.append(("baslik", satir.lstrip("#").strip()))
        elif not satir.strip():
            bitir()
        else:
            if blok and (satir.lstrip().startswith("|") != blok[-1].lstrip().startswith("|")):
                bitir()
            blok.append(satir)
    bitir()
    return out


def _oku_docx(belge: Path) -> list[tuple[str, str]]:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = Document(belge)
    out = []
    for el in d.element.body.iterchildren():
        tag = el.tag.split("}")[-1]
        if tag == "p":
            p = Paragraph(el, d)
            t = p.text.strip()
            if not t:
                continue
            stil = (p.style.name if p.style is not None else "").lower()
            out.append(("baslik" if ("heading" in stil or "başlık" in stil or stil == "title") else "paragraf", t))
        elif tag == "tbl":
            tb = Table(el, d)
            satirlar = ["| " + " | ".join(c.text.strip().replace("\n", " ") for c in r.cells) + " |" for r in tb.rows]
            if satirlar:
                satirlar.insert(1, "|" + "---|" * (satirlar[0].count("|") - 1))
                out.append(("tablo", "\n".join(satirlar)))
    return out


def _oku_pdf(belge: Path) -> list[tuple[str, str]]:
    import pdfplumber
    out, blok = [], []
    with pdfplumber.open(belge) as pdf:
        for sayfa in pdf.pages:
            for satir in (sayfa.extract_text() or "").splitlines():
                s = satir.strip()
                if not s:
                    continue
                if (NUMARALI_BASLIK.match(s) or KAYNAKCA.match(s)) and len(s) < 90 and not s.endswith("."):
                    if blok:
                        out.append(("paragraf", " ".join(blok))); blok = []
                    out.append(("baslik", s))
                else:
                    blok.append(s)
                    if s.endswith((".", ":", "?", "!")) and len(s) < 60:
                        out.append(("paragraf", " ".join(blok))); blok = []
    if blok:
        out.append(("paragraf", " ".join(blok)))
    return out


# ---------- parçalama ----------
def parcala(ogeler: list[tuple[str, str]], eski: dict) -> list[dict]:
    eski_bolum = {b["baslik"]: b["id"] for b in eski.get("bolumler", [])}
    eski_iz = {p["iz"]: p["id"] for p in eski.get("parcalar", [])}
    kullanilan, parcalar, bolumler = set(), [], []
    bolum_no, kay = 0, False

    def yeni_bolum(baslik):
        nonlocal bolum_no, kay
        kay = bool(KAYNAKCA.match(baslik))
        if kay:
            bid = "KAY"
        elif baslik in eski_bolum and eski_bolum[baslik] not in {b["id"] for b in bolumler}:
            bid = eski_bolum[baslik]
        else:
            mevcut = {b["id"] for b in bolumler} | set(eski_bolum.values())
            bolum_no += 1
            while f"B{bolum_no:02d}" in mevcut:
                bolum_no += 1
            bid = f"B{bolum_no:02d}"
        bolumler.append({"id": bid, "baslik": baslik, "kaynakca": kay})
        return bid

    bid = yeni_bolum("(başlıksız giriş)")
    for tur, metin in ogeler:
        if tur == "baslik":
            bid = yeni_bolum(metin)
            continue
        h = iz(metin)
        harf = "R" if bolumler[-1]["kaynakca"] else ("T" if tur == "tablo" else "P")
        pid = eski_iz.get(h)
        if not pid or pid in kullanilan or not pid.startswith(bid + "."):
            n = 1
            while f"{bid}.{harf}{n:0{3 if harf == 'R' else 2}d}" in kullanilan | set(eski_iz.values()):
                n += 1
            pid = f"{bid}.{harf}{n:0{3 if harf == 'R' else 2}d}"
        kullanilan.add(pid)
        parcalar.append({"id": pid, "bolum": bid, "tur": "kaynak" if harf == "R" else tur, "iz": h,
                         "kelime": len(metin.split()), "metin": metin})
    return bolumler, parcalar


def ic_klasor(belge: Path, cikti: str | None) -> Path:
    if cikti:
        return Path(cikti)
    for k in [belge.parent, *belge.parent.parents]:
        if (k / "CALISMAYA-OZEL-KURALLAR.md").exists():
            return k / ".ic"
    return belge.parent / ".ic"


def pdf_word(belge: Path) -> Path:
    """PDF'ten düzenlenebilir Word kopyası (asıl PDF'e dokunmaz; varsa yeniden yazmaz)."""
    hedef = belge.with_suffix(".docx")
    if hedef.exists():
        return hedef
    from docx import Document
    d = Document()
    for tur, metin in _oku_pdf(belge):
        if tur == "baslik":
            d.add_heading(metin, level=1)
        else:
            d.add_paragraph(metin)
    d.save(hedef)
    print(f"PDF Word'e çevrildi: {hedef.name} (görünen belge artık bu; tablo ve şekilleri kontrol edin)")
    return hedef


def olustur(belge: Path, ic: Path) -> int:
    if belge.suffix.lower() == ".pdf":
        belge = pdf_word(belge)
    dizin_f = ic / "dizin.json"
    eski = json.loads(dizin_f.read_text(encoding="utf-8")) if dizin_f.exists() else {}
    bolumler, parcalar = parcala(oku(belge), eski)
    pk = ic / "parcalar"
    pk.mkdir(parents=True, exist_ok=True)
    eski_iz = {p["id"]: p["iz"] for p in eski.get("parcalar", [])}
    yeni = degisen = 0
    for p in parcalar:
        f = pk / f"{p['id']}.md"
        if eski_iz.get(p["id"]) == p["iz"] and f.exists():
            continue
        f.write_text(maskele(p["metin"]) + "\n", encoding="utf-8")
        yeni += p["id"] not in eski_iz
        degisen += p["id"] in eski_iz
    gecerli = {p["id"] for p in parcalar}
    silinen = 0
    for f in pk.glob("*.md"):
        if f.stem not in gecerli:
            f.unlink(); silinen += 1
    dizin = {"belge": belge.name, "belge_iz": hashlib.sha1(belge.read_bytes()).hexdigest()[:10],
             "bolumler": bolumler,
             "parcalar": [{k: v for k, v in p.items() if k != "metin"} for p in parcalar]}
    dizin_f.write_text(json.dumps(dizin, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"İç kopya: {len(bolumler)} bölüm, {len(parcalar)} parça · yeni {yeni}, değişen {degisen}, silinen {silinen} → {ic}")
    return 0


def durum(belge: Path, ic: Path) -> int:
    dizin_f = ic / "dizin.json"
    if not dizin_f.exists():
        print("İç kopya yok; önce: ic-kopya olustur"); return 1
    eski = json.loads(dizin_f.read_text(encoding="utf-8"))
    _, parcalar = parcala(oku(belge), eski)
    eski_iz = {p["id"]: p["iz"] for p in eski["parcalar"]}
    yeni = [p["id"] for p in parcalar if p["id"] not in eski_iz]
    degisen = [p["id"] for p in parcalar if p["id"] in eski_iz and eski_iz[p["id"]] != p["iz"]]
    silinen = sorted(set(eski_iz) - {p["id"] for p in parcalar})
    if not (yeni or degisen or silinen):
        print("Değişiklik yok."); return 0
    print(f"Yeni: {', '.join(yeni) or '-'} · Değişen: {', '.join(degisen) or '-'} · Silinen: {', '.join(silinen) or '-'}")
    return 0


def geri_yaz(belge: Path, ic: Path, pid: str, yeni_f: Path) -> int:
    dizin = json.loads((ic / "dizin.json").read_text(encoding="utf-8"))
    hedef = next((p for p in dizin["parcalar"] if p["id"] == pid), None)
    if not hedef:
        sys.exit(f"{pid} dizinde yok.")
    if hedef["tur"] == "tablo":
        sys.exit("Tablolar geri yazılmaz; yazım departmanı tabloyu belgede elle düzenler.")
    yeni = yeni_f.read_text(encoding="utf-8").strip()
    if "[KİŞİSEL BİLGİ:" in yeni and belge.suffix.lower() != ".md":
        print("! Yeni metinde yer tutucu var; kullanıcı onaylamadıkça değer eklenmez (yer tutucu olarak yazılıyor).")
    e = belge.suffix.lower()
    if e in (".md", ".txt"):
        s = belge.read_text(encoding="utf-8")
        for tur, metin in _oku_md(s):
            if tur != "baslik" and iz(metin) == hedef["iz"]:
                if s.count(metin) != 1:
                    sys.exit("Paragraf belgede birden çok kez geçiyor; elle düzenleyin.")
                belge.write_text(s.replace(metin, yeni), encoding="utf-8")
                break
        else:
            sys.exit(f"{pid} belgede bulunamadı (belge iç kopyadan sonra değişmiş olabilir: ic-kopya durum).")
    elif e == ".docx":
        from docx import Document
        d = Document(belge)
        for p in d.paragraphs:
            if p.text.strip() and iz(p.text.strip()) == hedef["iz"]:
                for r in p.runs[1:]:
                    r._element.getparent().remove(r._element)
                if p.runs:
                    p.runs[0].text = yeni
                else:
                    p.add_run(yeni)
                d.save(belge)
                break
        else:
            sys.exit(f"{pid} belgede bulunamadı (ic-kopya durum).")
    else:
        sys.exit("Geri yazma yalnız md, txt ve docx için.")
    olustur(belge, ic)
    print(f"{pid} güncellendi.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("komut", choices=["olustur", "durum", "geri-yaz"])
    ap.add_argument("belge")
    ap.add_argument("kimlik", nargs="?")
    ap.add_argument("yeni", nargs="?")
    ap.add_argument("--cikti")
    a = ap.parse_args()
    belge = Path(a.belge)
    if not belge.exists():
        sys.exit(f"Belge yok: {belge}")
    ic = ic_klasor(belge.resolve(), a.cikti)
    if a.komut == "olustur":
        return olustur(belge, ic)
    if belge.suffix.lower() == ".pdf" and a.komut != "olustur":
        belge = belge.with_suffix(".docx")
        if not belge.exists():
            sys.exit("Önce: ic-kopya olustur <belge.pdf> (Word kopyası oluşturulur)")
    if a.komut == "durum":
        return durum(belge, ic)
    if not (a.kimlik and a.yeni):
        sys.exit("geri-yaz <belge> <kimlik> <yeni_metin.md>")
    return geri_yaz(belge, ic, a.kimlik, Path(a.yeni))


if __name__ == "__main__":
    sys.exit(main())

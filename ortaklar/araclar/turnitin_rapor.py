"""Turnitin rapor okuyucu: yapay zekâ ve benzerlik raporu PDF'lerinden sonuçları çıkarır.

Kullanım:
  ortaklar/araclar/turnitin RAPOR.pdf            # özet + işaretli paragraflar
  ortaklar/araclar/turnitin RAPOR.pdf --json     # makine için (kalibrasyon)
  ortaklar/araclar/turnitin RAPOR.pdf --metin    # tüm metin, işaretli sözcükler ⟦…⟧

Yapay zekâ raporu: genel yüzde (%20 altı Turnitin'de "%*"), kategori yüzdeleri, işaretli (vurgulu) paragraflar.
Benzerlik raporu: vurgulu sözcük oranı, paragraf başına vurgulu sözcük.
Kapak sayfası (ad, kurum, ödev adı, gönderi kimliği, dosya adı, tarih) hiçbir çıktıya girmez.
Türkçe ve İngilizce Turnitin arayüzü raporlarını tanır.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pdfplumber

# Sayfa altlığı: "Sayfa 3 / 15 - Yapay Zeka Yazımı Gönderi Gönderi Kimliği trn:oid:::…" / "Page 3 of 15 - AI Writing Submission …"
ALTLIK = re.compile(r"(Sayfa\s+\d+\s*/\s*\d+|Page\s+\d+\s+of\s+\d+)\s*-\s*([^\n]*?)\s*(Gönderi Kimliği|Submission ID)", re.I)
METIN_SAYFASI = ("yapay zeka yazımı gönderi", "ai writing submission", "bütünlük gönderi", "integrity submission")
AI_TUR = ("yapay zeka", "ai writing", "ai writing overview")
GENEL_AI = re.compile(r"%\s*(\d{1,3}|\*)\s*(?:yapay zeka olarak|detected as ai)|(\d{1,3}|\*)\s*%\s*detected as ai", re.I)
KATEGORI = re.compile(r"(?:^|\n)\s*\d+\s+([^\n%]{8,90}?)\s+%\s*(\d{1,3})\b")
BEYAZ = {None, (1,), (1, 1, 1), (1.0, 1.0, 1.0), (0,), (0, 0, 0)}


def _altlik(t: str) -> str:
    m = ALTLIK.search(t or "")
    return m.group(2).strip().lower() if m else ""


def _renk(r) -> tuple | None:
    c = r.get("non_stroking_color")
    if c is None:
        return None
    return tuple(round(float(x), 2) for x in (c if isinstance(c, (list, tuple)) else [c]))


def oku(yol: str | Path) -> dict:
    with pdfplumber.open(str(yol)) as pdf:
        metinler = [pg.extract_text() or "" for pg in pdf.pages]
        tum = "\n".join(metinler)
        tur = "ai" if any(k in _altlik(t) for t in metinler for k in AI_TUR) else "benzerlik"
        sonuc: dict = {"tur": tur, "sayfa": len(pdf.pages)}

        # genel bakış (kapak dışı ilk sayfalar)
        genel = "\n".join(t for t in metinler[1:3])
        if tur == "ai":
            m = GENEL_AI.search(genel)
            ham = (m.group(1) or m.group(2)) if m else None
            sonuc["genel_yuzde"] = None if ham in (None, "*") else int(ham)
            sonuc["yuzde_gizli"] = ham == "*"  # Turnitin %20 altını açıklamıyor
            sonuc["kategoriler"] = {k.strip(): int(v) for k, v in KATEGORI.findall(genel)
                                    if not k.strip().lower().startswith(("sayfa", "page"))}
        else:
            m = re.search(r"%\s*(\d{1,3})\s*(?:genel benzerlik|overall similarity)|(\d{1,3})\s*%\s*(?:genel benzerlik|overall similarity)", genel, re.I)
            sonuc["genel_yuzde"] = int(m.group(1) or m.group(2)) if m else None

        # metin sayfaları: sözcükler + vurgu kutuları → paragraflar
        paragraflar, renkler = [], {}
        for pg, t in zip(pdf.pages, metinler):
            if not any(k in _altlik(t) for k in METIN_SAYFASI):
                continue
            kutular = [r for r in pg.rects if r.get("fill") and _renk(r) not in BEYAZ and r["height"] < 25 and r["width"] > 3]
            satirlar: list[list[dict]] = []
            for w in sorted(pg.extract_words(keep_blank_chars=False), key=lambda w: (round(w["top"]), w["x0"])):
                if w["top"] < 60 or w["bottom"] > pg.height - 60 or w["x0"] < 50:  # üst/alt bilgi, kenardaki kaynak numaraları
                    continue
                cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
                k = next((r for r in kutular if r["x0"] <= cx <= r["x1"] and r["top"] <= cy <= r["bottom"]), None)
                w["vurgu"] = _renk(k) if k else None
                if satirlar and abs(satirlar[-1][-1]["top"] - w["top"]) < 3:
                    satirlar[-1].append(w)
                else:
                    satirlar.append([w])
            # paragraf sonu: önceki satır kısa kaldıysa (sağ kenara ulaşmadıysa) ya da satır arası açıksa
            sag = max((s[-1]["x1"] for s in satirlar), default=0)
            onceki = None
            for s in satirlar:
                h = s[0]["bottom"] - s[0]["top"]
                sol = min(w["x0"] for w in satirlar[0])
                kisa = onceki is not None and onceki[-1]["x1"] < sag - 0.2 * (sag - sol)
                bitti = onceki is not None and onceki[-1]["text"][-1:] in '.!?:"”)'
                yeni = onceki is None or (kisa and bitti and s[0]["text"][:1].isupper()) or (s[0]["top"] - onceki[0]["bottom"]) > 1.2 * h
                if yeni:
                    paragraflar.append([])
                paragraflar[-1].extend(s)
                onceki = s
        cikti = []
        for p in paragraflar:
            if not p:
                continue
            v = [w for w in p if w["vurgu"]]
            for w in v:
                renkler[str(w["vurgu"])] = renkler.get(str(w["vurgu"]), 0) + 1
            cikti.append({"metin": " ".join(w["text"] for w in p),
                          "isaretli": " ".join(f"⟦{w['text']}⟧" if w["vurgu"] else w["text"] for w in p),
                          "kelime": len(p), "vurgulu": len(v)})
        sonuc["paragraflar"] = cikti
        top = sum(p["kelime"] for p in cikti)
        sonuc["kelime"] = top
        sonuc["vurgulu_kelime"] = sum(p["vurgulu"] for p in cikti)
        sonuc["vurgulu_yuzde"] = round(100 * sonuc["vurgulu_kelime"] / top, 1) if top else 0.0
        sonuc["renkler"] = renkler
        return sonuc


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rapor")
    ap.add_argument("--json", action="store_true", help="JSON çıktı")
    ap.add_argument("--metin", action="store_true", help="tüm metni işaretli sözcüklerle bas")
    a = ap.parse_args()
    if not Path(a.rapor).is_file():
        sys.exit(f"Dosya yok: {a.rapor}")
    r = oku(a.rapor)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    if r["tur"] == "ai":
        g = "%* (Turnitin %20 altını göstermiyor)" if r["yuzde_gizli"] else (f"%{r['genel_yuzde']}" if r["genel_yuzde"] is not None else "okunamadı")
        print(f"Yapay zekâ raporu · genel: {g}")
        for k, v in r["kategoriler"].items():
            print(f"  {k}: %{v}")
    else:
        print(f"Benzerlik raporu · genel: %{r['genel_yuzde']}" if r["genel_yuzde"] is not None else "Benzerlik raporu")
    print(f"Metin: {r['kelime']} kelime, {len(r['paragraflar'])} paragraf · işaretli: {r['vurgulu_kelime']} kelime (%{r['vurgulu_yuzde']})")
    isaretli = [(i, p) for i, p in enumerate(r["paragraflar"], 1) if p["vurgulu"]]
    if isaretli:
        print("\nİşaretli paragraflar:")
        for i, p in isaretli:
            print(f"  [{i}] {p['vurgulu']}/{p['kelime']} kelime: {p['isaretli'][:240]}{'…' if len(p['isaretli']) > 240 else ''}")
    elif r["tur"] == "ai" and r.get("yuzde_gizli"):
        print("\nİşaretli paragraf gösterilmiyor: Turnitin %20 altında vurgulama yapmıyor.")
    if a.metin:
        print()
        for i, p in enumerate(r["paragraflar"], 1):
            print(f"[{i}] {p['isaretli']}\n")


if __name__ == "__main__":
    main()

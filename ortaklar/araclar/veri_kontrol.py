"""Ham veride (csv, xlsx, sav, txt, md, docx) kişisel bilgi taraması — değerleri ekrana yazmaz, yalnız sütun/satır ve tür bildirir.
Kullanım: veri-kontrol <dosya|klasör> [...]   (çıkış kodu 1: kişisel bilgi şüphesi)"""
from __future__ import annotations
import re, sys
from pathlib import Path

DESEN = {
    "TC kimlik no": re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)"),
    "telefon": re.compile(r"(?<!\d)(?:\+?90[\s-]?)?0?5\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)"),
    "e-posta": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "tarih (doğum tarihi olabilir)": re.compile(r"(?<!\d)(?:0?[1-9]|[12]\d|3[01])[./-](?:0?[1-9]|1[0-2])[./-](?:19|20)\d{2}(?!\d)"),
}
SUTUN = re.compile(r"(^|[\s_])(ad|adı|adi|soyad|soyadı|isim|ad ?soyad|hasta ?adı|name|surname|tc|tckn|kimlik|telefon|tel|gsm|e-?posta|email|adres|address|doğum ?tarihi|dogum|dob|protokol|dosya ?no|hasta ?no|mrn|sicil)($|[\s_])", re.I)


def _tc_gecerli(s: str) -> bool:
    d = [int(c) for c in s]
    return (sum(d[0:9:2]) * 7 - sum(d[1:8:2])) % 10 == d[9] and sum(d[:10]) % 10 == d[10]


def satirlar(f: Path):
    e = f.suffix.lower()
    if e in (".csv", ".tsv", ".txt", ".md"):
        import csv
        with f.open(encoding="utf-8", errors="ignore", newline="") as h:
            ayr = "\t" if e == ".tsv" else (";" if h.readline().count(";") > 0 else ",")
            h.seek(0)
            yield from csv.reader(h, delimiter=ayr)
    elif e in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        for ws in load_workbook(f, read_only=True, data_only=True).worksheets:
            for r in ws.iter_rows(values_only=True):
                yield ["" if v is None else str(v) for v in r]
    elif e == ".docx":
        from docx import Document
        for p in Document(f).paragraphs:
            yield [p.text]
    elif e in (".sav", ".omv"):
        yield ["(SPSS/jamovi dosyası içi taranamadı — sütun adlarını kontrol edin)"]


def tara(f: Path) -> list[str]:
    bul = []
    try:
        for i, r in enumerate(satirlar(f)):
            if i == 0:
                for j, h in enumerate(r):
                    if h and SUTUN.search(str(h).strip()):
                        bul.append(f"sütun {j + 1} başlığı kişisel bilgiye benziyor")
            for j, h in enumerate(r):
                for ad, d in DESEN.items():
                    for m in d.findall(str(h)):
                        if ad == "TC kimlik no" and not _tc_gecerli(m):
                            continue
                        bul.append(f"satır {i + 1}, sütun {j + 1}: {ad}")
            if len(bul) > 200:
                break
    except Exception as e:  # okunamayan dosya
        bul.append(f"okunamadı ({type(e).__name__})")
    return bul


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__); return 0
    dosyalar = []
    for a in sys.argv[1:]:
        p = Path(a)
        dosyalar += [x for x in p.rglob("*") if x.is_file()] if p.is_dir() else [p]
    supheli = 0
    for f in dosyalar:
        b = tara(f)
        if b:
            supheli += 1
            ozet = {}
            for x in b:
                t = x.split(": ")[-1] if ": " in x else x
                ozet[t] = ozet.get(t, 0) + 1
            print(f"! {f.name}: " + "; ".join(f"{k} ({v})" for k, v in ozet.items()))
    print(f"{len(dosyalar)} dosya tarandı; {supheli} dosyada kişisel bilgi şüphesi." + (" Analizden önce kimliksizleştirin (ad, TC, telefon, adres, dosya no sütunlarını silin ya da kodlayın)." if supheli else ""))
    return 1 if supheli else 0


if __name__ == "__main__":
    sys.exit(main())

"""Ortak metin yükleme ve bölme yardımcıları (md, txt, docx, pdf)."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

DESTEKLENEN = {".md", ".txt", ".docx", ".pdf"}


def dosya_oku(yol: Path) -> str:
    uz = yol.suffix.lower()
    if uz in {".md", ".txt"}:
        return yol.read_text(encoding="utf-8", errors="ignore")
    if uz == ".docx":
        import docx

        return "\n\n".join(p.text for p in docx.Document(str(yol)).paragraphs)
    if uz == ".pdf":
        from pypdf import PdfReader

        return "\n\n".join((s.extract_text() or "") for s in PdfReader(str(yol)).pages)
    raise ValueError(f"Desteklenmeyen dosya: {yol}")


def dosyalari_bul(girdiler: list[str]) -> list[Path]:
    """Dosya ya da klasör listesini desteklenen dosyalara açar."""
    sonuc: list[Path] = []
    for g in girdiler:
        p = Path(g)
        if p.is_dir():
            sonuc += sorted(f for f in p.rglob("*") if f.suffix.lower() in DESTEKLENEN)
        elif p.suffix.lower() in DESTEKLENEN:
            sonuc.append(p)
    return sonuc


def markdown_temizle(metin: str) -> str:
    metin = re.sub(r"^#+\s.*$", "", metin, flags=re.M)  # başlıklar
    metin = re.sub(r"!\[.*?\]\(.*?\)", "", metin)  # görseller
    metin = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", metin)  # linkler
    metin = re.sub(r"[*_`>]", "", metin)
    return metin


def paragraflar(metin: str, en_az_kelime: int = 15) -> list[str]:
    parcalar = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", metin)]
    return [p for p in parcalar if len(p.split()) >= en_az_kelime]


_CUMLE = re.compile(r"(?<=[.!?…])\s+(?=[A-ZÇĞİÖŞÜ0-9\"“(])")


def cumleler(metin: str) -> list[str]:
    duz = re.sub(r"\s+", " ", metin).strip()
    return [c.strip() for c in _CUMLE.split(duz) if c.strip()]


def normalize(metin: str) -> list[str]:
    """Karşılaştırma için kelime listesi: küçük harf, aksan/noktalama yok."""
    metin = metin.replace("İ", "i").replace("I", "ı").lower()
    metin = unicodedata.normalize("NFKD", metin)
    metin = "".join(c for c in metin if not unicodedata.combining(c))
    metin = metin.replace("ı", "i")
    return re.findall(r"\w+", metin)

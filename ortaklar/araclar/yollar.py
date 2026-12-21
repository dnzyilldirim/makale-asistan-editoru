"""Ortak yol yardımcıları: proje kökü, çalışma klasörü, rapor ve kaynak klasörleri.

Bir dosyanın ait olduğu çalışma, yukarı doğru çıkarken içinde
CALISMAYA-OZEL-KURALLAR.md (ya da KURALLAR.md) bulunan ilk klasördür.
Raporlar o çalışmanın raporlar/ klasörüne; çalışma bulunamazsa ortaklar/raporlar/'a yazılır.
"""
from __future__ import annotations

import os
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent.parent
ISARET = ("CALISMAYA-OZEL-KURALLAR.md", "KURALLAR.md")


def calisma_klasoru(yol: str | os.PathLike | None) -> Path | None:
    if not yol:
        return None
    p = (KOK / yol).resolve() if not Path(yol).is_absolute() else Path(yol).resolve()
    if p.is_file():
        p = p.parent
    while KOK in p.parents or p == KOK:
        if p == KOK:
            return None
        if any((p / i).exists() for i in ISARET) or (p.name == "ortak" and p.parent.parent.name == "calismalar"):
            return p
        p = p.parent
    return None


def rapor_dizini(girdiler=()) -> Path:
    env = os.environ.get("RAPOR_DIZINI")
    if env:
        d = Path(env)
    else:
        c = next((calisma_klasoru(g) for g in girdiler if calisma_klasoru(g)), None)
        d = (c / "raporlar") if c else (KOK / "ortaklar" / "raporlar")
    d.mkdir(parents=True, exist_ok=True)
    return d


def kaynak_dizinleri(girdiler=()) -> list[Path]:
    """Çalışmanın kendi kaynaklar/ klasörü + bağlı olduğu alanın ortak/kaynaklar/ klasörü."""
    out = []
    for g in girdiler:
        c = calisma_klasoru(g)
        if not c:
            continue
        for d in (c / "kaynaklar", c.parent / "ortak" / "kaynaklar"):
            if d.is_dir() and d not in out:
                out.append(d)
    return out

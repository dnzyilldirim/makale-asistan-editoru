"""Departman dersleri: bir çalışmada öğrenilen genel kuralı sonraki çalışmalara taşır.

  ders ekle --tur TÜR --departman DEP "tek satır ders"
  ders ara  [--tur TÜR] [--departman DEP] [sorgu]   (en fazla 8 ders)

Dersler her zaman yerelde (`ortaklar/dersler.jsonl`, pakete ve depoya girmez) tutulur; Ruflo kuruluysa
(`ayarlar.json` → ruflo: true) ayrıca Ruflo hafızasına yazılır ve arama önce oradan (anlamsal) yapılır.
Ders genel olmalı: çalışmanın içeriği, kişi/kurum adı, sayı ya da kişisel veri yazılmaz — şüpheli ders kaydedilmez.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
DOSYA = KOK / "ortaklar" / "dersler.jsonl"
RUFLO = "ruflo@3.88.1"
NS = "dersler"
SUPHELI = [
    re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)"),                       # TC
    re.compile(r"(?<!\d)0?5\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}"),  # telefon
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),                          # e-posta
    re.compile(r"\[KİŞİSEL BİLGİ"),
]


def _ayar() -> dict:
    f = KOK / "ortaklar" / "ayarlar.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def _ruflo(args: list[str]) -> str | None:
    if not _ayar().get("ruflo"):
        return None
    npx = shutil.which("npx")
    if not npx:
        return None
    cwd = KOK / "ortaklar" / ".ruflo" if (KOK / "ortaklar" / ".ruflo").exists() else KOK
    try:
        r = subprocess.run([npx, "-y", RUFLO, "memory", *args], cwd=cwd, capture_output=True, text=True, timeout=90)
        return r.stdout if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def ekle(tur: str, dep: str, metin: str) -> int:
    metin = " ".join(metin.split())
    if any(d.search(metin) for d in SUPHELI) or len(metin) > 300:
        print("Ders kaydedilmedi: kişisel veri şüphesi ya da çok uzun (tek satır, genel kural yazın).")
        return 1
    kayit = {"tarih": f"{datetime.date.today():%Y-%m-%d}", "alan": _ayar().get("calisma_alani", ""),
             "tur": tur, "departman": dep, "ders": metin}
    eski = [json.loads(x) for x in DOSYA.read_text(encoding="utf-8").splitlines() if x.strip()] if DOSYA.exists() else []
    if any(e["ders"].lower() == metin.lower() and e["departman"] == dep for e in eski):
        print("Bu ders zaten kayıtlı.")
        return 0
    with DOSYA.open("a", encoding="utf-8") as h:
        h.write(json.dumps(kayit, ensure_ascii=False) + "\n")
    anahtar = f"{kayit['alan'] or 'genel'}/{tur}/{dep}/{len(eski) + 1}"
    r = _ruflo(["store", "--namespace", NS, "--key", anahtar, "--value", f"[{tur} · {dep}] {metin}"])
    print("Ders kaydedildi" + (" (Ruflo hafızasına da)." if r is not None else "."))
    return 0


def ara(tur: str | None, dep: str | None, sorgu: str) -> int:
    q = " ".join(x for x in (tur, dep, sorgu) if x)
    r = _ruflo(["search", "--namespace", NS, "--query", q or "ders", "--limit", "8"]) if q else None
    if r and r.strip():
        print(r.strip())
        return 0
    if not DOSYA.exists():
        print("Kayıtlı ders yok.")
        return 0
    fak = _ayar().get("calisma_alani", "")
    kel = [k.lower() for k in sorgu.split()]
    sonuc = []
    for x in DOSYA.read_text(encoding="utf-8").splitlines():
        if not x.strip():
            continue
        e = json.loads(x)
        if (tur and e["tur"] != tur) or (dep and e["departman"] != dep) or (fak and e.get("alan", e.get("fakulte", "")) not in ("", fak)):
            continue
        puan = sum(k in e["ders"].lower() for k in kel)
        if kel and not puan:
            continue
        sonuc.append((puan, e["tarih"], e))
    for _, _, e in sorted(sonuc, key=lambda t: (t[0], t[1]), reverse=True)[:8]:
        print(f"- [{e['tur']} · {e['departman']}] {e['ders']}")
    if not sonuc:
        print("Eşleşen ders yok.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("komut", choices=["ekle", "ara"])
    ap.add_argument("--tur", default=None)
    ap.add_argument("--departman", default=None)
    ap.add_argument("metin", nargs="*")
    a = ap.parse_args()
    if a.komut == "ekle":
        if not (a.tur and a.departman and a.metin):
            sys.exit('ders ekle --tur TÜR --departman DEP "ders"')
        return ekle(a.tur, a.departman, " ".join(a.metin))
    return ara(a.tur, a.departman, " ".join(a.metin))


if __name__ == "__main__":
    sys.exit(main())

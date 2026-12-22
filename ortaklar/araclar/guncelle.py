"""Asistanı GitHub'daki son sürüme günceller — yalnız eksik ve değişen dosyaları indirir.

  guncelle --kontrol     yeni sürüm ya da eksik dosya var mı (yalnız bakar)
  guncelle               eksik/değişen dosyaları indirir; yeni özellikleri ve kütüphane değişikliğini bildirir

Nasıl çalışır:
  * Her sürümün dosya parmak izleri (sha256) dosyalar.json'da. Yerel dosyalar bununla hızlıca taranır;
    yalnız eksik ya da yeni sürümde değişmiş dosyalar GitHub'dan tek tek indirilir (zip yalnız gerekirse).
  * Yeni sürüm yoksa da eksik dosyalar onarılır.
  * calismalar/, ortaklar/ayarlar.json, .claude/settings.json, ~/.env, .venv ve kütüphaneler hiç değişmez.
  * Kullanıcının (ya da asistanın kural/skill iyileştirmesi için) değiştirdiği dosya ezilmez: yeni sürüm yanına
    <dosya>.yeni olarak konur. Değişen/silinen her dosyanın eski hâli ortaklar/.yedek/<tarih>/ altına kopyalanır.
  * Yeni özellikler (ozellikler.json) ve kütüphane değişikliği yalnız bildirilir; kurulum kullanıcıya sorulur.
Geliştirici kopyasında (.git klasörü varsa) dosya yazmaz.
"""
from __future__ import annotations

import hashlib
import io
import json
import shutil
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent.parent
DEPO = "dnzyilldirim/makale-asistan-editoru"
SURUM_DOSYA = KOK / "ortaklar" / "araclar" / "SURUM"
LISTE_REL = "ortaklar/araclar/dosyalar.json"
OZELLIK_REL = "ortaklar/araclar/ozellikler.json"
DOKUNMA = ("calismalar/", "ortaklar/ayarlar.json", ".claude/settings.json", "ortaklar/.yedek/", "ortaklar/.onbellek/", LISTE_REL)
UA = {"User-Agent": "makale-asistan-editoru-guncelle"}


def yerel_surum() -> str:
    return SURUM_DOSYA.read_text(encoding="utf-8").strip() if SURUM_DOSYA.exists() else "0"


def _sayi(s: str) -> tuple:
    return tuple(int(x) if x.isdigit() else 0 for x in str(s).lstrip("v").split("."))


def _al(url: str, zaman: float = 30) -> bytes:
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=zaman).read()


def son_surum(zaman: float = 15) -> tuple[str, str] | None:
    """(sürüm, zip adresi) ya da None. Sürüm bilgisi oturum başında da (2 sn sınırla) kullanılır."""
    s = son_bilgi(zaman)
    return (s["surum"], s["zip"]) if s else None


def son_bilgi(zaman: float = 15) -> dict | None:
    try:
        j = json.loads(_al(f"https://api.github.com/repos/{DEPO}/releases/latest", zaman))
    except Exception:
        return None
    a = {x["name"]: x["browser_download_url"] for x in j.get("assets", [])}
    z = next((u for n, u in a.items() if n.endswith(".zip")), None)
    return {"surum": j.get("tag_name", "").lstrip("v"), "etiket": j.get("tag_name", ""), "zip": z,
            "liste": a.get("dosyalar.json")} if z else None


def iz(b: bytes) -> str:
    return hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()


def _oku_json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def plan(eski: dict, yeni: dict) -> dict:
    """Yerel dosyaları tarar: hangi dosya indirilecek, hangisi .yeni olacak, hangisi silinecek."""
    p = {"eksik": [], "yenile": [], "yeni_yaninda": [], "sil": []}
    for rel, h in yeni.items():
        if rel.startswith(DOKUNMA):
            continue
        f = KOK / rel
        if not f.exists():
            p["eksik"].append(rel)
            continue
        yerel = iz(f.read_bytes())
        if yerel == h:
            continue
        if rel not in eski or yerel == eski[rel]:
            p["yenile"].append(rel)          # kullanıcı dokunmamış
        elif h != eski.get(rel):
            p["yeni_yaninda"].append(rel)    # kullanıcı değiştirmiş, yeni sürüm de değişmiş → .yeni
    for rel, h in eski.items():              # yeni sürümde kaldırılmış, kullanıcı dokunmamış
        f = KOK / rel
        if rel not in yeni and not rel.startswith(DOKUNMA) and f.exists() and iz(f.read_bytes()) == h:
            p["sil"].append(rel)
    return p


def indir(etiket: str, zip_url: str, rels: list[str], beklenen: dict) -> dict[str, bytes]:
    """Dosyaları GitHub'dan tek tek indirir (paralel); bulunamayan ya da tutmayan olursa zip'ten tamamlar."""
    def tek(rel):
        try:
            b = _al(f"https://raw.githubusercontent.com/{DEPO}/{etiket}/{rel}")
            return rel, b if iz(b) == beklenen[rel] else None
        except Exception:
            return rel, None
    with ThreadPoolExecutor(6) as h:
        sonuc = dict(h.map(tek, rels))
    kalan = [r for r, b in sonuc.items() if b is None]
    if kalan:
        z = zipfile.ZipFile(io.BytesIO(_al(zip_url, 120)))
        ad = z.namelist()[0].split("/")[0]
        for r in kalan:
            try:
                sonuc[r] = z.read(f"{ad}/{r}")
            except KeyError:
                pass
    return {r: b for r, b in sonuc.items() if b is not None}


def _yaz(rel: str, veri: bytes, hedef: Path | None = None) -> None:
    f = hedef or KOK / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    if rel.endswith(".cmd"):
        veri = veri.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    f.write_bytes(veri)
    if rel.startswith("ortaklar/araclar/") and "." not in Path(rel).name:
        try:
            f.chmod(0o755)
        except OSError:
            pass


def yeni_ozellikler(eski: dict, yeni: dict) -> list[dict]:
    gor = {o["ad"] for o in eski.get("ozellikler", [])}
    return [o for o in yeni.get("ozellikler", []) if o["ad"] not in gor]


def main(args: list[str]) -> int:
    yer = yerel_surum()
    eski = _oku_json(KOK / LISTE_REL)
    bilgi = son_bilgi()
    if not bilgi:
        print("GitHub'a ulaşılamadı; internet bağlantısını kontrol edip tekrar deneyin.")
        return 1
    yeni_var = _sayi(bilgi["surum"]) > _sayi(yer)
    if yeni_var:
        try:
            yeni = json.loads(_al(bilgi["liste"])) if bilgi.get("liste") else None
        except Exception:
            yeni = None
        if yeni is None:  # eski sürümler: liste ayrı yüklenmemişse zip'ten
            z = zipfile.ZipFile(io.BytesIO(_al(bilgi["zip"], 120)))
            yeni = json.loads(z.read(z.namelist()[0].split("/")[0] + "/" + LISTE_REL))
        etiket = bilgi["etiket"]
    else:
        if not eski:
            print(f"Asistan güncel (sürüm {yer}).")
            return 0
        yeni, etiket = eski, "v" + yer       # aynı sürüm: yalnız eksikleri onar
    p = plan(eski, yeni)
    is_sayisi = len(p["eksik"]) + len(p["yenile"]) + len(p["yeni_yaninda"])
    if "--kontrol" in args:
        if yeni_var:
            print(f"Yeni sürüm var: {yer} → {bilgi['surum']} ({is_sayisi} dosya indirilecek). Güncellemek için: guncelle")
        elif p["eksik"]:
            print(f"Asistan güncel (sürüm {yer}) ama {len(p['eksik'])} dosya eksik; onarmak için: guncelle")
        else:
            print(f"Asistan güncel (sürüm {yer}).")
        return 0
    if not yeni_var and not p["eksik"]:
        print(f"Asistan güncel (sürüm {yer}); eksik dosya yok.")
        return 0
    if (KOK / ".git").exists():
        print("Bu bir geliştirici kopyası (.git var); güncelleme git ile yapılır.")
        return 1
    gerek = p["eksik"] + p["yenile"] + p["yeni_yaninda"]
    print((f"Sürüm {yer} → {bilgi['surum']}: " if yeni_var else "Onarım: ") + f"{len(gerek)} dosya indiriliyor…")
    veri = indir(etiket, bilgi["zip"], gerek, yeni)
    eksik_kalan = [r for r in gerek if r not in veri]
    if eksik_kalan:
        print(f"{len(eksik_kalan)} dosya indirilemedi; hiçbir şey değiştirilmedi. Sonra tekrar deneyin.")
        return 1
    eski_oz = _oku_json(KOK / OZELLIK_REL)
    yedek = KOK / "ortaklar" / ".yedek" / datetime.now().strftime("%Y%m%d-%H%M%S")
    for rel in p["yenile"] + p["yeni_yaninda"] + p["sil"]:
        (yedek / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(KOK / rel, yedek / rel)
    for rel in p["eksik"] + p["yenile"]:
        _yaz(rel, veri[rel])
    for rel in p["yeni_yaninda"]:
        _yaz(rel, veri[rel], Path(str(KOK / rel) + ".yeni"))
    for rel in p["sil"]:
        (KOK / rel).unlink()
    if yeni_var:
        (KOK / LISTE_REL).write_text(json.dumps(yeni, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    print(("Güncellendi: sürüm " + bilgi["surum"] if yeni_var else "Onarıldı")
          + f" · {len(p['yenile'])} dosya yenilendi, {len(p['eksik'])} eksik dosya eklendi"
          + (f", {len(p['sil'])} eski dosya kaldırıldı" if p["sil"] else "") + ".")
    if p["yeni_yaninda"]:
        print(f"Yerelde değiştirilmiş {len(p['yeni_yaninda'])} dosya korundu; yeni sürümleri yanlarında '.yeni' olarak duruyor:")
        print("\n".join("  " + r for r in p["yeni_yaninda"]))
        print("ASİSTAN: yerel eklemeleri koruyup yeni sürümdeki değişiklikleri işle, sonra .yeni dosyasını sil.")
    if p["yenile"] or p["yeni_yaninda"] or p["sil"]:
        print(f"Eski hâller yedeklendi: {yedek.relative_to(KOK)}")
    if any(r in ("pyproject.toml", "uv.lock") for r in p["yenile"] + p["eksik"]):
        print("KÜTÜPHANE DEĞİŞTİ: kullanıcıya sor, onaylarsa `doktor --kur` çalıştır (yalnız fark kurulur, her şey baştan inmez).")
    oz = yeni_ozellikler(eski_oz, _oku_json(KOK / OZELLIK_REL)) if yeni_var else []
    if oz:
        print("YENİ ÖZELLİKLER (kullanıcıya tek tek sor; kurulum gerektirenleri yalnız onaylarsa kur):")
        for o in oz:
            print(f"  • {o['ad']}: {o['aciklama']}" + (f" — kurulum: {o['kurulum']}" if o.get("kurulum") else " — kurulum gerekmez"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

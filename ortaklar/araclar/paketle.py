"""Paketleme: genel iş akışını zip'ler; kişisel veriyi dışarıda bırakır, ayarları varsayılana çeker."""
import datetime, json, os, re, sys, zipfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent.parent
AD = "makale-asistan-editoru"
import argparse
_ap = argparse.ArgumentParser(description="Asistanı paketler. --calisma ile seçilen çalışmalar da (kendi bilgisayarına taşımak için) eklenir.")
_ap.add_argument("hedef", nargs="?")
_ap.add_argument("--calisma", nargs="+", default=[], metavar="KOD", help="pakete eklenecek çalışma kod(lar)ı (kişisel veri: yalnız kendi bilgisayarına)")
_arg = _ap.parse_args()
hedef = Path(_arg.hedef) if _arg.hedef else Path.home() / "Desktop" / f"{AD}-{datetime.date.today():%Y%m%d}.zip"
_kp = KOK / "calismalar/calismalar.json"
_kayit = json.loads(_kp.read_text(encoding="utf-8")) if _kp.exists() else {"aktif": [], "arsiv": []}
SECILEN = [c for c in _kayit["aktif"] + _kayit["arsiv"] if c["kod"] in _arg.calisma]
if len(SECILEN) != len(_arg.calisma):
    sys.exit(f"Bilinmeyen çalışma: {sorted(set(_arg.calisma) - {c['kod'] for c in SECILEN})}")

def calisma_dosyalari():
    """Seçilen çalışmaların klasörü (+ alandaysa alanın ortak/ klasörü)."""
    klasorler = set()
    for c in SECILEN:
        k = KOK / c["klasor"]
        klasorler.add(k)
        if len(k.relative_to(KOK / "calismalar").parts) == 2:
            klasorler.add(k.parent / "ortak")
    for k in sorted(klasorler):
        for f in sorted(k.rglob("*")):
            if f.is_file() and not (set(f.relative_to(KOK).parts) & HARIC_KLASOR) and not HARIC_DOSYA.search(f.name):
                yield f

DAHIL = ["AGENTS.md", "pyproject.toml", "uv.lock", ".claude/agents", ".claude/skills", ".agents",
         "ortaklar/araclar", "ortaklar/rehber", "ortaklar/ide-araclari", "ortaklar/handoff/README.md"]
HARIC_KLASOR = {"gelistirici", "__pycache__", ".venv", "kdt-apy", "anydoc", "pdf-inspector", ".git", "node_modules"}
HARIC_DOSYA = re.compile(r"(^\.env|\.pyc$|\.DS_Store$|settings\.local\.json$|token|secret|credential.*\.json$)", re.I)
_ek = KOK / "gelistirici" / "uyari.txt"  # kişisel uyarı kalıpları yalnız geliştiricide (pakete/depoya girmez)
_kaliplar = [r"/Users/[^/\s]+", r"C:\\Users\\[^\\\s]+"] + ([l.strip() for l in _ek.read_text().splitlines() if l.strip()] if _ek.exists() else [])
UYARI = re.compile("|".join(_kaliplar), re.I)

def dosyalar():
    for d in DAHIL:
        p = KOK / d
        if p.is_file():
            yield p
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and not (set(f.relative_to(KOK).parts) & HARIC_KLASOR) and not HARIC_DOSYA.search(f.name):
                    yield f

ayar = {"ilk_kurulum_tamam": False, "gemini_birlikte_calisma": False, "notebooklm": False,
        "kullanici_adi": "", "rehber_adim": 1}
KANCA = {"SessionStart": [{"matcher": "startup|clear", "hooks": [{"type": "command", "timeout": 10,
          "command": 'cd "$CLAUDE_PROJECT_DIR" && "$(command -v python3 || command -v python)" ortaklar/araclar/arac.py calisma baslat 2>/dev/null || true'}]}]}
sp = KOK / ".claude/settings.json"
s = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
ayarlar_claude = {"hooks": s.get("hooks") or KANCA}  # MCP/NotebookLM izinleri kişisel; pakete girmez
kurulum = """# Kurulum (5 dakika)

Asistan iki programdan biriyle (ya da ikisiyle birlikte) çalışır; hangisini kullanıyorsanız onu kurun.

**A) Claude Code ile**
1. Claude Code'u kurun: https://claude.com/claude-code (masaüstü uygulaması ya da VS Code eklentisi).
2. Bu zip'i açın; çıkan `makale-asistan-editoru` klasörünü Belgeler'e taşıyın.
3. Claude Code'da bu klasörü açın ve yalnızca "merhaba" yazın.

**B) Antigravity (Gemini) ile**
1. Antigravity'yi kurun: https://antigravity.google
2. Bu zip'i açın; çıkan `makale-asistan-editoru` klasörünü Belgeler'e taşıyın.
3. Antigravity'de "Open Folder" ile bu klasörü açın, ajan paneline yalnızca "merhaba" yazın.
   (Kuralları `AGENTS.md`'den, becerileri ve oturum başı yönergesini `.agents/` klasöründen kendisi okur.)

Windows'ta ayrıca: Python (python.org, "Add to PATH" işaretli) ve Git for Windows (git-scm.com).

Gerisini asistan sohbet ederek anlatır; bu dosyayı bir daha açmanız gerekmez.
"""

hedef.parent.mkdir(parents=True, exist_ok=True)
uyarilar, n = [], 0
with zipfile.ZipFile(hedef, "w", zipfile.ZIP_DEFLATED) as z:
    for f in dosyalar():
        rel = f.relative_to(KOK).as_posix()
        z.write(f, f"{AD}/{rel}"); n += 1
        if f.suffix in (".md", ".py", ".json", "") and f.stat().st_size < 2_000_000:
            try:
                for i, sat in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                    if UYARI.search(sat) and not rel.endswith("paketle.py"):
                        uyarilar.append(f"{rel}:{i}: {sat.strip()[:90]}")
            except UnicodeDecodeError:
                pass
    z.writestr(f"{AD}/ortaklar/ayarlar.json", json.dumps(ayar, ensure_ascii=False, indent=2) + "\n")
    z.writestr(f"{AD}/.claude/settings.json", json.dumps(ayarlar_claude, ensure_ascii=False, indent=2) + "\n")
    import hashlib  # güncelleme aracı için parmak izleri (yerelde değiştirilen dosya ezilmesin)
    _iz = {}
    for _ic in z.namelist():
        _rel = _ic[len(AD) + 1:]
        if _rel and not _ic.endswith("/"):
            _iz[_rel] = hashlib.sha256(z.read(_ic).replace(b"\r\n", b"\n")).hexdigest()
    for _rel, _veri in ((("KURULUM.md"), kurulum.encode("utf-8")),):
        _iz[_rel] = hashlib.sha256(_veri).hexdigest()
    z.writestr(f"{AD}/ortaklar/araclar/dosyalar.json", json.dumps(_iz, ensure_ascii=False, indent=0, sort_keys=True) + "\n")
    if not SECILEN:  # sürüm yayımlarken zip ile birlikte yüklenir (güncelleme yalnız bunu okur)
        hedef.with_name("dosyalar.json").write_text(json.dumps(_iz, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    for f in calisma_dosyalari():
        z.write(f, f"{AD}/{f.relative_to(KOK).as_posix()}"); n += 1
    z.writestr(f"{AD}/calismalar/calismalar.json", json.dumps(
        {"aktif": [c for c in SECILEN if c in _kayit["aktif"]], "arsiv": [c for c in SECILEN if c in _kayit["arsiv"]]},
        ensure_ascii=False, indent=2) + "\n")
    z.writestr(f"{AD}/KURULUM.md", kurulum)
    for d in ("ortaklar/raporlar/", "ortaklar/handoff/"):
        z.writestr(f"{AD}/{d}.gitkeep", "")
print(f"Paket: {hedef} · {n + 5} dosya · {hedef.stat().st_size / 1e6:.1f} MB")
if SECILEN:
    print("Eklenen çalışmalar: " + ", ".join(c["kod"] for c in SECILEN) + " (kişisel veri — yalnız kendi bilgisayarına taşı, paylaşma)")
print("Dahil edilmedi: " + ("diğer çalışmalar, " if SECILEN else "çalışmalar, kaynak PDF'leri, ") + ".env/anahtarlar, .venv, NotebookLM/Canva bağlantıları, KDT skill'i, geliştirici modu.")
if uyarilar:
    print(f"\nKişisel/projeye özgü olabilecek {len(uyarilar)} satır (gözden geçir):")
    print("\n".join(uyarilar[:25]))

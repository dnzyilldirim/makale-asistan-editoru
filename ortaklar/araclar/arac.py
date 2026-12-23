#!/usr/bin/env python3
"""Araçların tek giriş noktası — macOS, Linux ve Windows'ta aynı komutlar.

Kabuk dosyaları (ortaklar/araclar/<komut> ve Windows'ta <komut>.cmd) yalnızca bunu çağırır:
  python ortaklar/araclar/arac.py doktor [--kur]     kurulum kontrolü; --kur: eksikleri bu işletim sistemine göre kurar
  python ortaklar/araclar/arac.py doktor --jamovi    jamovi'yi onay beklemeden kurar (olmazsa indirme sayfasını açar)
  python ortaklar/araclar/arac.py kaynak ...          yerel kaynak kütüphanesi
  python ortaklar/araclar/arac.py fikir ...           fikir → literatür → PDF
  python ortaklar/araclar/arac.py kaynakca-kontrol DOSYA
  python ortaklar/araclar/arac.py kontrol DOSYA|KLASÖR [--hizli] [--web]
  python ortaklar/araclar/arac.py jamovi BETIK.R
python ortaklar/araclar/arac.py turnitin RAPOR.pdf  Turnitin yapay zekâ/benzerlik raporunu okur (işaretli paragraflar)
python ortaklar/araclar/arac.py ai-tarama DOSYA --oner | --mod hibrit|hafif|detay|onerilen   yapay zekâ dili taraması
  python ortaklar/araclar/arac.py paketle [hedef.zip]
  python ortaklar/araclar/arac.py calisma ... | zotero ... | google durum|kur|kaldir
  python ortaklar/araclar/arac.py guncelle [--kontrol]      GitHub'daki son sürüme günceller (çalışmalara dokunmaz)
Yalnız standart kütüphane kullanır; bağımlılık isteyen araçlar uv ile çalıştırılır.
"""
from __future__ import annotations

import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import urllib.request
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent.parent
A = KOK / "ortaklar" / "araclar"
WIN = os.name == "nt"
MAC = sys.platform == "darwin"

os.environ.setdefault("PYTHONUTF8", "1")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
for _a in (sys.stdout, sys.stderr):
    try:
        _a.reconfigure(encoding="utf-8")
    except Exception:
        pass


def uv_yolu() -> str | None:
    ad = "uv.exe" if WIN else "uv"
    yerler = [shutil.which("uv"), Path.home() / ".local" / "bin" / ad, Path.home() / ".cargo" / "bin" / ad]
    for sema in (None, f"{os.name}_user"):  # pip ile kurulduysa
        try:
            yerler.append(Path(sysconfig.get_path("scripts", sema) if sema else sysconfig.get_path("scripts")) / ad)
        except KeyError:
            pass
    if WIN:  # pip ile başka bir Python sürümüne kurulmuş olabilir
        yerler += glob.glob(os.path.join(os.environ.get("APPDATA", ""), "Python", "Python3*", "Scripts", ad))
    for c in yerler:
        if c and Path(c).exists():
            return str(c)
    return None


def uv_calistir(betik: str, args: list[str]) -> int:
    u = uv_yolu()
    if not u:
        sys.exit("✗ uv kurulu değil. Asistana 'kurulumu tamamla' deyin (doktor --kur).")
    return subprocess.call([u, "run", "-q", "--project", str(KOK), "python", str(A / betik), *args])


def py(betik: str, args: list[str], *ek: str) -> int:
    return subprocess.call([sys.executable, *ek, str(A / betik), *args])


# ---------- jamovi / R ----------
def _surum(p: str):
    return [int(x) for x in re.findall(r"\d+", p)]


def r_bul() -> tuple[list[str] | None, str]:
    """(R komutu, R_LIBS) — jamovi'nin gömülü R'ı; yoksa sistem Rscript."""
    if MAC:
        adaylar = [p for p in glob.glob("/Applications/jamovi*.app/Contents/Frameworks/R.framework/Versions/*/Resources/bin/R")
                   if "/Current/" not in p]
        mod = "/Applications/jamovi.app/Contents/Resources/modules"
    elif WIN:
        adaylar = glob.glob(r"C:\Program Files\jamovi*\Frameworks\R\bin\x64\R.exe") or \
                  glob.glob(r"C:\Program Files\jamovi*\Frameworks\R\bin\R.exe")
        mod = None
    else:
        adaylar, mod = [], None
    if adaylar:
        r = max(adaylar, key=_surum)
        if WIN:
            mod = str(Path(r).parents[4 if r.endswith(r"x64\R.exe") else 3] / "Resources" / "modules")
        libs = os.pathsep.join(str(Path(mod) / m / "R") for m in ("jmv", "base"))
        return [r, "--vanilla", "--no-echo", "-f"], libs
    rs = shutil.which("Rscript")
    return ([rs, "--vanilla"], "") if rs else (None, "")


def jamovi(args: list[str]) -> int:
    if not args:
        sys.exit("Kullanım: ortaklar/araclar/jamovi <betik.R>")
    komut, libs = r_bul()
    if not komut:
        sys.exit("✗ jamovi (ya da R) bulunamadı. Kurmak için: ortaklar/araclar/doktor --jamovi")
    env = dict(os.environ)
    if libs:
        env["R_LIBS"] = libs
    return subprocess.call([*komut, *args], env=env)


# ---------- kontrol hattı ----------
def kontrol(args: list[str]) -> int:
    hizli, web = "--hizli" in args, "--web" in args
    try:
        mod = json.loads((KOK / "ortaklar" / "ayarlar.json").read_text(encoding="utf-8")).get("ai_mod", "sor")
    except Exception:
        mod = "sor"
    mod = "hibrit" if mod == "sor" else mod
    for i, a in enumerate(args):
        if a.startswith("--ai-mod"):
            mod = a.split("=", 1)[1] if "=" in a else (args[i + 1] if i + 1 < len(args) else mod)
    if mod not in ("hibrit", "hafif", "detay", "onerilen"):
        sys.exit("--ai-mod: hibrit | hafif | detay | onerilen")
    girdi = [a for i, a in enumerate(args) if a not in ("--hizli", "--web", mod) and not a.startswith("--ai-mod")]
    if not girdi:
        sys.exit("Kullanım: ortaklar/araclar/kontrol <dosya veya klasör> [--hizli] [--web] [--ai-mod hibrit|hafif|detay|onerilen]")
    sys.path.insert(0, str(A))
    from yollar import rapor_dizini
    rd = rapor_dizini(girdi)
    os.environ["RAPOR_DIZINI"] = str(rd)
    ozet = rd / "kontrol-ozet.md"
    dosyalar = []
    for g in girdi:
        p = Path(g)
        if p.is_dir():
            dosyalar += [f for f in p.rglob("*") if f.suffix in (".md", ".txt")]
        elif p.suffix in (".md", ".txt"):
            dosyalar.append(p)
    satir = [f"# Kontrol Özeti — {datetime.now():%Y-%m-%d %H:%M}", "",
             "## 1. Türkçe kalıp denetimi (detect_tr_ai.py, akademik register)", "", "```"]
    for f in sorted(dosyalar):
        r = subprocess.run([sys.executable, str(A / "detect_tr_ai.py"), str(f), "--register", "akademik-resmi"],
                           capture_output=True, text=True, encoding="utf-8")
        satir += [r.stdout.rstrip(), ""]
    satir.append("```")
    ozet.write_text("\n".join(satir) + "\n", encoding="utf-8")
    print("✓ Kalıp denetimi")
    if not hizli:
        print(f"… Yapay zekâ dili taraması ({mod}; ilk çalıştırmada model iner)")
        ai_ok = uv_calistir("ai_tarama.py", [*girdi, "--mod", mod]) == 0
        print("… İntihal kontrolü")
        uv_calistir("intihal.py", [*girdi, "--anlamsal", *(["--web"] if web else [])])
        ek = ["", f"## 2. Yapay zekâ dili taraması ({mod})", ""]
        rapor = rd / "ai-tarama.md"
        if ai_ok and rapor.exists():
            ek += rapor.read_text(encoding="utf-8").splitlines()[2:]
        else:
            ek.append("AI dedektörü çalışmadı (model inmedi ya da internet yok); `--hizli` ile yalnız kalıp denetimi yapılabilir.")
        ek += ["", "## 3. İntihal", "", f"Ayrıntılı renkli rapor: {rd / 'intihal.html'}"]
        with ozet.open("a", encoding="utf-8") as o:
            o.write("\n".join(ek) + "\n")
    print(f"\nÖzet: {ozet}")
    return 0


# ---------- doktor ----------
def _ok(m):
    print(f"✓ {m}")


def _eksik(m, cozum):
    print(f"✗ {m}\n  → {cozum}")


def _uv_kur() -> bool:
    """Yalnızca bu işletim sisteminin uv yükleyicisini çalıştırır."""
    print(f"… uv kuruluyor ({'Windows' if WIN else 'macOS' if MAC else 'Linux'} sürümü)")
    if WIN:  # PowerShell yükleyicisi bazı makinelerde modül hatası veriyor: resmi zip'i doğrudan indir
        import io, zipfile
        mimari = "aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "x86_64"
        url = f"https://github.com/astral-sh/uv/releases/latest/download/uv-{mimari}-pc-windows-msvc.zip"
        try:
            hedef = Path.home() / ".local" / "bin"
            hedef.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(url, timeout=120) as r:
                zipfile.ZipFile(io.BytesIO(r.read())).extractall(hedef)
        except Exception as h:
            print(f"  (indirme olmadı: {type(h).__name__})")
    else:
        subprocess.call(["sh", "-c", "curl -LsSf https://astral.sh/uv/install.sh | sh"])
    if uv_yolu():
        return True
    print("… yükleyici olmadı; pip ile deneniyor")
    subprocess.call([sys.executable, "-m", "pip", "install", "-q", "--user", "uv"])
    return uv_yolu() is not None


def jamovi_kur() -> int:
    """jamovi'yi bu işletim sistemine göre, klavyeden onay beklemeden kurar; olmazsa indirme sayfasını açar."""
    if r_bul()[1]:
        _ok("jamovi zaten kurulu")
        return 0
    sayfa = "https://www.jamovi.org/download.html"
    try:
        if WIN and shutil.which("winget"):
            print("… jamovi kuruluyor (≈300 MB, birkaç dakika). Windows yönetici izni sorarsa 'Evet' deyin.")
            subprocess.run(["winget", "install", "--id", "Jamovi.Desktop.Solid", "-e", "--scope", "machine", "--silent",
                            "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"],
                           stdin=subprocess.DEVNULL, timeout=1200)
        elif MAC and shutil.which("brew"):
            print("… jamovi kuruluyor (≈300 MB, birkaç dakika).")
            subprocess.run(["brew", "install", "--cask", "jamovi"], stdin=subprocess.DEVNULL, timeout=1200,
                           env={**os.environ, "HOMEBREW_NO_AUTO_UPDATE": "1", "NONINTERACTIVE": "1"})
    except (subprocess.TimeoutExpired, OSError):
        pass
    if r_bul()[0]:
        _ok("jamovi kuruldu")
        return 0
    print(f"• jamovi otomatik kurulamadı. İndirme sayfası açılıyor: {sayfa} — 'Desktop' sürümünü indirip kurun, sonra asistana 'jamovi kuruldu' deyin.")
    try:
        if WIN:
            os.startfile(sayfa)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["open" if MAC else "xdg-open", sayfa], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass
    return 1


RUFLO = "ruflo@3.88.1"  # sabit sürüm (güncellemede yükseltilir)
RUFLO_DIZIN = KOK / "ortaklar" / ".ruflo"  # Claude Code için Ruflo burada kurulur; paket dosyalarına dokunulmaz


def npx_yolu() -> str | None:
    n = shutil.which("npx")
    if not n and WIN:
        for d in (r"C:\Program Files\nodejs", str(Path.home() / r"AppData\Roaming\nvm\current")):
            if Path(d, "npx.cmd").exists():
                n = str(Path(d, "npx.cmd"))
    return n


def node_kur() -> str | None:
    """Node.js (Ruflo için) — bu işletim sistemine göre, onay beklemeden; olmazsa indirme sayfası."""
    if npx_yolu():
        return npx_yolu()
    print("… Node.js kuruluyor (Ruflo için; bir kerelik)")
    try:
        if WIN and shutil.which("winget"):
            subprocess.call(["winget", "install", "--id", "OpenJS.NodeJS.LTS", "-e", "--silent",
                             "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"], timeout=1200)
        elif platform.system() == "Darwin" and shutil.which("brew"):
            subprocess.call(["brew", "install", "node"], timeout=1200)
        elif shutil.which("apt-get"):
            subprocess.call(["sudo", "-n", "apt-get", "install", "-y", "nodejs", "npm"], timeout=1200)
    except (OSError, subprocess.TimeoutExpired):
        pass
    if not npx_yolu():
        _eksik("Node.js kurulamadı", "nodejs.org adresinden LTS sürümünü kurup asistana 'Ruflo'yu kur' deyin.")
        webbrowser.open("https://nodejs.org/")
    return npx_yolu()


def _bagla(yol: Path, hedef: Path) -> None:
    """Sembolik bağlantı; Windows'ta izin yoksa kopya."""
    if yol.is_symlink() or yol.is_file():
        yol.unlink()
    elif yol.is_dir():
        shutil.rmtree(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    try:
        yol.symlink_to(os.path.relpath(hedef, yol.parent), target_is_directory=hedef.is_dir())
    except OSError:
        shutil.copytree(hedef, yol) if hedef.is_dir() else shutil.copy2(hedef, yol)


def ruflo_kur(args: list[str]) -> int:
    """Detaylı kurulum: Ruflo (çok ajanlı çalışma, ortak hafıza). Asistana göre yalnız gerekeni kurar."""
    asistan = "antigravity" if "--antigravity" in args else ("claude" if "--claude" in args else
              ("antigravity" if not shutil.which("claude") and not (Path.home() / ".local/bin/claude").exists() else "claude"))
    npx = node_kur()
    if not npx:
        return 1
    bayrak = ["--no-global", "--no-signup", "--no-telemetry-prompt", "--no-skills-sh", "--no-codex-detect", "--no-plugin-install", "--channel", "pinned"]
    if asistan == "antigravity":
        print("… Ruflo Antigravity için kuruluyor (birkaç dakika)")
        r = subprocess.call([npx, "-y", RUFLO, "init", "--antigravity", "--antigravity-mcp", *bayrak], cwd=KOK)
    else:
        print("… Ruflo Claude Code için kuruluyor (birkaç dakika)")
        RUFLO_DIZIN.mkdir(parents=True, exist_ok=True)
        r = subprocess.call([npx, "-y", RUFLO, "init", "--full", "--force", *bayrak], cwd=RUFLO_DIZIN)
        if r == 0:
            c, rc = KOK / ".claude", RUFLO_DIZIN / ".claude"
            _bagla(c / "agents" / "ruflo", rc / "agents")
            if (rc / "commands").exists():
                _bagla(c / "commands" / "ruflo", rc / "commands")
            for b in sorted((rc / "skills").iterdir()) if (rc / "skills").exists() else []:
                if b.is_dir():
                    _bagla(c / "skills" / f"ruflo-{b.name}", b)
            claude = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
            subprocess.call([claude, "mcp", "add", "claude-flow", "--scope", "local", "--", "npx", "-y", RUFLO, "mcp", "start"],
                            cwd=KOK, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if r != 0:
        _eksik("Ruflo kurulamadı", "İnternet bağlantısını kontrol edip asistana 'Ruflo'yu kur' deyin; asistan Ruflo'suz da çalışır.")
        return 1
    ay = KOK / "ortaklar" / "ayarlar.json"
    if ay.exists():
        d = json.loads(ay.read_text(encoding="utf-8")); d["ruflo"] = True
        ay.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _ok(f"Ruflo kuruldu ({asistan}); yeni sohbette etkin")
    return 0


def doktor(args: list[str]) -> int:
    if "--jamovi" in args:
        return jamovi_kur()
    if "--ruflo" in args:
        return ruflo_kur(args)
    kur = "--kur" in args
    sistem = {"Darwin": "macOS", "Windows": "Windows"}.get(platform.system(), platform.system())
    print(f"Sistem: {sistem} {platform.machine()} · Python {platform.python_version()}")
    if WIN:
        git = shutil.which("git") or Path(r"C:\Program Files\Git\bin\bash.exe").exists()
        _ok("Git for Windows var") if git else _eksik("Git for Windows yok (Claude Code Windows'ta buna ihtiyaç duyar)",
                                                     "git-scm.com/download/win adresinden kurun.")
    u = uv_yolu()
    if not u and kur:
        u = uv_yolu() if _uv_kur() else None
    _ok("uv var") if u else _eksik("uv yok (araçları çalıştıran yardımcı)", "Asistana 'kurulumu tamamla' deyin.")
    cj = KOK / "calismalar" / "calismalar.json"
    if cj.exists():
        _ok("Çalışma kaydı var")
    else:
        cj.parent.mkdir(parents=True, exist_ok=True)
        cj.write_text('{\n  "aktif": [],\n  "arsiv": []\n}\n', encoding="utf-8")
        _ok("Çalışma kaydı oluşturuldu")
    _ok("Ayarlar var") if (KOK / "ortaklar" / "ayarlar.json").exists() else _eksik("Ayarlar yok", "Asistana 'ilk kurulumu yap' deyin.")
    if u:
        if kur:
            print("… Python paketleri kuruluyor (yalnız bu sisteme uygun sürümler; ilk seferde birkaç dakika)")
            subprocess.call([u, "sync", "-q", "--project", str(KOK)])
        dene = lambda mod: subprocess.call([u, "run", "-q", "--project", str(KOK), "--no-sync", "python", "-c", f"import {mod}"],
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
        if (KOK / ".venv").exists() and dene("pypdf, requests"):
            _ok("Araçlar hazır (PDF okuma, CrossRef)")
            _ok("Yapay zekâ dili kontrolü hazır") if dene("torch, transformers") else \
                _eksik("Yapay zekâ dili kontrolü kurulu değil", "Asistana 'kurulumu tamamla' deyin.")
        else:
            _eksik("Python paketleri kurulu değil", "Asistana 'kurulumu tamamla' deyin (doktor --kur).")
    try:
        urllib.request.urlopen("https://api.crossref.org/works?rows=0", timeout=8)
        _ok("İnternet/CrossRef erişimi var")
    except Exception:
        _eksik("CrossRef'e ulaşılamıyor", "Kaynakça kontrolü için internet gerekir.")
    _r, _jmv = r_bul()
    _ok("jamovi kurulu (istatistik)") if _jmv else print(
        ("• Sistem R'ı var ama jamovi yok (jmv analizleri için gerekir). " if _r else "• jamovi kurulu değil (yalnız istatistik için). ")
        + "ASİSTAN: kullanıcıya istatistik yapıp yapmayacağını sor; "
        "isterse `doktor --jamovi` çalıştır (kendi kendine kurar; Windows'ta yönetici izni penceresine 'Evet' denmeli). "
        "winget/brew'i elle çağırma — onay beklerken takılır.")
    _ok("Zotero bağlantısı kurulu") if shutil.which("zotero-cli") else print("• Zotero bağlantısı yok (isteğe bağlı)")
    _g = Path.home() / ".env"
    _ok("Google Docs bağlantısı anahtarları var (ayrıntı: google durum)") if _g.exists() and "GOOGLE_OAUTH_CLIENT_ID=" in _g.read_text(encoding="utf-8", errors="ignore") \
        else print("• Google Docs bağlantısı yok (isteğe bağlı ek özellik; biraz teknik bilgi ister — asistana 'Google'ı bağla' deyin)")
    _k = A / "kalibrasyon" / "coklu.json"
    if _k.exists():
        _kd = json.loads(_k.read_text(encoding="utf-8"))
        _ok(f"Yapay zekâ taraması kalibre edildi ({_kd.get('tarih', '?')}; diller: {', '.join(_kd.get('donusum', {})) or '-'})")
    else:
        print("• Yapay zekâ taraması henüz kalibre edilmedi (ilk taramada bu bilgisayara göre kendiliğinden yapılır)")
    _ok("Ruflo kurulu (çok ajanlı çalışma)") if (RUFLO_DIZIN / ".claude").exists() or (KOK / ".agents" / "ruflo").exists() \
        else print("• Ruflo yok (isteğe bağlı; detaylı kurulumda gelir — asistana 'Ruflo'yu kur' deyin)")
    return 0


KOMUT = {
    "doktor": doktor,
    "kontrol": kontrol,
    "jamovi": jamovi,
    "kaynak": lambda a: uv_calistir("kaynak_kutuphane.py", a),
    "fikir": lambda a: uv_calistir("fikir.py", a),
    "kaynakca-kontrol": lambda a: uv_calistir("kaynak_kontrol.py", a),
    "turnitin": lambda a: uv_calistir("turnitin_rapor.py", a),
    "veri-kontrol": lambda a: uv_calistir("veri_kontrol.py", a),
    "ic-kopya": lambda a: uv_calistir("ic_kopya.py", a),
    "ders": lambda a: uv_calistir("ders.py", a),
    "ai-tarama": lambda a: uv_calistir("ai_tarama.py", a),
    "paketle": lambda a: py("paketle.py", a, "-I"),
    "calisma": lambda a: py("calisma", a),
    "zotero": lambda a: py("zotero", a),
    "google": lambda a: py("google", a),
    "guncelle": lambda a: py("guncelle.py", a),
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in KOMUT:
        sys.exit(__doc__)
    os.chdir(KOK)
    sys.exit(KOMUT[sys.argv[1]](sys.argv[2:]) or 0)

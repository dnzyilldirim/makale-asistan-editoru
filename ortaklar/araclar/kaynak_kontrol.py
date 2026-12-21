# /// script
# requires-python = ">=3.10"
# dependencies = ["requests"]
# ///
"""Kaynakça kontrolü: her künyeyi CrossRef kaydıyla karşılaştırır.

Kontrol edilenler: DOI gerçekten var mı ve doğru makaleye mi gidiyor; yazar soyadları
(kayıtta olmayan yazar = olası uydurma); başlık; yıl, cilt(sayı), ilk sayfa.
DOI'siz künyelerde CrossRef'te arama yapıp en yakın kaydı ve DOI önerisini verir.

Girdi: künyeleri "[1] ...", "\\[1\\] ..." veya "1. ..." biçiminde içeren .md/.txt dosyası
(Google Docs dışa aktarımında tek satıra yapışmış künyeler de ayrılır).

Kullanım:
  ortaklar/araclar/kaynakca-kontrol calismalar/<alan>/ortak/kaynaklar/kaynakca.md
  ortaklar/araclar/kaynakca-kontrol metin.md --cikti calismalar/<alan>/<KOD>/raporlar/kaynak-kontrol.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
import re
import sys
import time
import unicodedata
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent))
from yollar import KOK, rapor_dizini
S = requests.Session()
S.headers["User-Agent"] = "kaynakca-kontrol/0.1"
CR = "https://api.crossref.org/works"
ONB = KOK / "ortaklar" / ".onbellek" / "crossref"  # 30 gün; tekrar kontrol anında biter
try:  # CrossRef "nazik havuz": yalnızca kullanıcı ayarlara e-posta girdiyse
    _ep = json.loads((KOK / "ortaklar" / "ayarlar.json").read_text(encoding="utf-8")).get("eposta")
    if _ep:
        S.params = {"mailto": _ep}
except Exception:
    pass


def onb_oku(anahtar: str):
    f = ONB / (hashlib.sha1(anahtar.encode()).hexdigest() + ".json")
    if f.exists() and time.time() - f.stat().st_mtime < 30 * 86400:
        return True, json.loads(f.read_text(encoding="utf-8"))
    return False, None


def onb_yaz(anahtar: str, v) -> None:
    ONB.mkdir(parents=True, exist_ok=True)
    (ONB / (hashlib.sha1(anahtar.encode()).hexdigest() + ".json")).write_text(json.dumps(v), encoding="utf-8")


def sade(t: str) -> str:
    t = re.sub(r"['\u2018\u2019\u02bc`]", "", t or "")
    t = re.sub(r"[\u2010-\u2015-]", " ", t)
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]+", " ", t.lower()).strip()


def kunyeleri_ayir(metin: str) -> list[tuple[str, str]]:
    metin = metin.replace("\\[", "[").replace("\\]", "]").replace("\\*", "*")
    bas = list(re.finditer(r"(?im)^#*\s*\**\s*(kaynaklar|kaynakça|references)\b", metin))
    if bas:
        metin = metin[bas[-1].end():]
    parca = re.split(r"(?:(?<=\s)|^|(?<=\)))\[(\d{1,3})\]\s*", metin)
    kosede = [(parca[i], parca[i + 1]) for i in range(1, len(parca) - 1, 2)]
    numarali = re.findall(r"(?m)^(\d{1,3})\.\s+(.+)$", metin)
    out = numarali if len(numarali) >= len(kosede) else kosede
    if not out:  # numarasız (APA) kaynakça: her paragraf/satır bir künye
        satirlar = [x.strip(" -*\t") for x in re.split(r"\n\s*\n|\n(?=[A-ZÇĞİÖŞÜ][^\n]{0,80}\((?:19|20)\d\d)", metin)]
        out = [(str(i), x.replace("\n", " ")) for i, x in enumerate((x for x in satirlar if APA_YIL.search(x)), 1)]
    temiz = []
    for no, k in out:
        k = re.sub(r"\[(https?://[^\]]+)\]\([^)]+\)", r"\1", k)
        k = k.split("\n\n")[0].strip()
        if len(k) > 40 and re.search(r"(19|20)\d\d", k):
            temiz.append((no, k))
    return temiz


def doi_bul(k: str) -> str | None:
    m = re.search(r"(10\.\d{4,9}/[^\s\]>,;]+)", k)
    if not m:
        return None
    d = m.group(1).rstrip(".")
    while d.endswith(")") and d.count(")") > d.count("("):
        d = d[:-1]
    return d.rstrip(".")


APA_YIL = re.compile(r"\((?:19|20)\d\d[a-z]?(?:,[^)]*)?\)")


def yazarlar(k: str) -> list[str]:
    ay = APA_YIL.search(k)
    if ay and ay.start() < 400:  # APA: "Long, L., & Montouris, G. (2005)."
        blok = k[:ay.start()]
        blok = re.sub(r",\s*(?:[A-ZÇĞİÖŞÜ]\.\s*[-–]?\s*)+", "|", blok)
        blok = re.sub(r"\s*(?:&|\band\b|\bve\b)\s*", "|", blok)
        blok = re.sub(r"\.\.\.|et al\.?|ve ark\.?", "", blok, flags=re.I)
        return [x for x in (sade(p) for p in blok.split("|")) if len(x) > 1]
    m = re.match(r"^(.*?(?:\b[A-ZÇĞİÖŞÜ]{1,4}|et al))\.\s", k)
    if not m:
        return []
    soy = []
    for a in m.group(1).split(","):
        a = a.strip()
        if not a or a.startswith("et al"):
            continue
        a = re.sub(r"\s+[A-ZÇĞİÖŞÜ]{1,4}$", "", a)
        soy.append(sade(a))
    return [s for s in soy if len(s) > 1]


def cr_get(doi: str) -> dict | None:
    var, v = onb_oku("doi:" + doi.lower())
    if var:
        return v
    for _ in range(3):
        try:
            r = S.get(f"{CR}/{doi}", timeout=30)
            if r.status_code == 404:
                onb_yaz("doi:" + doi.lower(), None)
                return None
            if r.ok:
                onb_yaz("doi:" + doi.lower(), r.json()["message"])
                return r.json()["message"]
        except requests.RequestException:
            pass
        time.sleep(2)
    return None


def cr_ara(k: str) -> dict | None:
    var, v = onb_oku("ara:" + k[:300])
    if var:
        return v
    try:
        r = S.get(CR, params={"query.bibliographic": k[:300], "rows": 1}, timeout=30)
        it = r.json()["message"]["items"]
        onb_yaz("ara:" + k[:300], it[0] if it else None)
        return it[0] if it else None
    except Exception:
        return None


def baslik_orani(baslik: str, k: str) -> float:
    kel = [w for w in sade(baslik).split() if len(w) > 3]
    if not kel:
        return 1.0
    ks = sade(k)
    return sum(w in ks for w in kel) / len(kel)


def karsilastir(k: str, m: dict) -> tuple[list[str], list[str]]:
    sorun, bilgi = [], []
    baslik = (m.get("title") or [""])[0]
    oran = baslik_orani(baslik, k)
    if oran < 1.0:
        sorun.append(f"Başlık uyuşmuyor (%{oran*100:.0f}). Kayıttaki: “{baslik}”")
    kayit_soy = {sade(a.get("family", "")) for a in m.get("author", [])}
    kayit_soy |= {w for s in kayit_soy for w in s.split()}
    fazla = [s for s in yazarlar(k) if s not in kayit_soy and not any(s in x or x in s for x in kayit_soy if x)]
    if fazla:
        sorun.append("Kayıtta olmayan yazar(lar): " + ", ".join(fazla))
    yillar = {}
    for alan in ("published-print", "published-online", "issued"):
        dp = ((m.get(alan) or {}).get("date-parts") or [[None]])[0]
        if dp and dp[0]:
            yillar[alan] = int(dp[0])
    if yillar:
        if not any(str(y) in k for y in yillar.values()):
            sorun.append(f"Yıl farklı (kayıt: {'/'.join(map(str, sorted(set(yillar.values()))))})")
        elif len(set(yillar.values())) > 1:
            bilgi.append(f"Çevrimiçi {yillar.get('published-online', '?')} / basılı {yillar.get('published-print', '?')} — ikisi de geçerli")
    cilt, sayi, sayfa = m.get("volume"), m.get("issue"), m.get("page") or m.get("article-number")
    ks = k.replace(" ", "").replace("–", "-")
    if cilt and not re.search(rf"[;:\s]{re.escape(cilt)}[(:]", " " + k.replace(" (", "(")):
        sorun.append(f"Cilt farklı (kayıt: {cilt})")
    if sayi and f"({sayi})" not in ks:
        sorun.append(f"Sayı farklı (kayıt: {sayi})")
    if sayfa:
        ilk = re.split(r"[^0-9A-Za-z]", sayfa)[0]
        if ilk and ilk not in k:
            sorun.append(f"Sayfa farklı (kayıt: {sayfa})")
    return sorun, bilgi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dosya")
    ap.add_argument("--cikti", default=None, help="varsayılan: çalışmanın raporlar/kaynak-kontrol.md")
    a = ap.parse_args()
    a.cikti = a.cikti or str(rapor_dizini([a.dosya]) / "kaynak-kontrol.md")
    kunyeler = kunyeleri_ayir(Path(a.dosya).read_text(encoding="utf-8"))
    if not kunyeler:
        sys.exit("Kaynakçada künye bulunamadı. Numaralı ([1] ya da 1.) ya da yazar–yıl (APA) biçiminde bir kaynakça bekleniyor.")
    satir, sayac = [], {"tamam": 0, "uyari": 0, "ciddi": 0, "doisiz": 0}
    def degerlendir(nk):
        no, k = nk
        doi = doi_bul(k)
        kisa = k[:90] + ("…" if len(k) > 90 else "")
        if doi:
            m = cr_get(doi)
            if m is None:
                durum, notlar = "❌ CİDDİ", ["DOI CrossRef'te kayıtlı değil (geçersiz/uydurma DOI)"]
                oneri = cr_ara(re.sub(r"https?://\S+|doi:\S+", "", k))
                if oneri and baslik_orani(oneri["title"][0], k) >= 0.8:
                    notlar.append(f"Doğru DOI olası: {oneri['DOI']}")
            else:
                notlar, bilgi = karsilastir(k, m)
                ky = yazarlar(k)
                yazar_uyum = bool(ky) and not any(n.startswith("Kayıtta olmayan") for n in notlar)
                if baslik_orani(m["title"][0], k) < 0.4 and not yazar_uyum:
                    durum = "❌ CİDDİ"
                    notlar.insert(0, "DOI başka bir makaleye gidiyor")
                    oneri = cr_ara(re.sub(r"https?://\S+|doi:\S+", "", k))
                    if oneri and baslik_orani(oneri["title"][0], k) >= 0.8:
                        notlar.append(f"Doğru DOI olası: {oneri['DOI']}")
                elif any(n.startswith(("Kayıtta olmayan", "Başlık uyuşmuyor (%0", "Başlık uyuşmuyor (%1", "Başlık uyuşmuyor (%2", "Başlık uyuşmuyor (%3")) for n in notlar):
                    durum = "❌ CİDDİ"
                elif [n for n in notlar if not n.startswith("ℹ")]:
                    durum = "⚠ UYARI"
                else:
                    durum = "✅"
                notlar += [f"ℹ {b}" for b in bilgi]
        else:
            m = cr_ara(k)
            if m and baslik_orani(m["title"][0], k) >= 0.8:
                sr, bl = karsilastir(k, m)
                notlar = ["DOI yok; CrossRef eşleşmesi: " + m["DOI"]] + sr + [f"ℹ {b}" for b in bl]
                durum = "⚠ UYARI" if sr else "ℹ DOI yok"
            else:
                durum, notlar = "? DOĞRULANAMADI", ["DOI yok ve CrossRef'te eşleşme bulunamadı (kitap/rapor/kılavuz olabilir; elle kontrol et)"]
        return no, kisa, durum, notlar

    with ThreadPoolExecutor(4) as ex:  # 4 paralel istek
        sonuclar = list(ex.map(degerlendir, kunyeler))
    for no, kisa, durum, notlar in sonuclar:
        key = {"✅": "tamam", "⚠ UYARI": "uyari", "❌ CİDDİ": "ciddi"}.get(durum, "doisiz")
        sayac[key] += 1
        satir.append(f"| {no} | {durum} | {kisa.replace('|', '/')} | {'<br>'.join(n.replace('|', '/') for n in notlar) or '—'} |")
        print(f"[{no}] {durum}" + (f" — {notlar[0]}" if notlar else ""))
    rapor = [f"# Kaynakça kontrolü — {Path(a.dosya).name}", "",
             f"Kaynak: CrossRef · {len(kunyeler)} künye · ✅ {sayac['tamam']} · ⚠ {sayac['uyari']} · ❌ {sayac['ciddi']} · DOI'siz/doğrulanamayan {sayac['doisiz']}", "",
             "❌ = DOI geçersiz, başka makaleye gidiyor ya da kayıtta olmayan yazar var (olası uydurma künye).", "",
             "| No | Durum | Künye | Bulgu |", "|---|---|---|---|", *satir, ""]
    Path(a.cikti).parent.mkdir(parents=True, exist_ok=True)
    Path(a.cikti).write_text("\n".join(rapor), encoding="utf-8")
    print(f"\nRapor: {a.cikti}")


if __name__ == "__main__":
    main()

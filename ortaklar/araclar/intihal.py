"""Ücretsiz intihal kontrolü (Turnitin benzeri benzerlik raporu).

Varsayılanlar Turnitin benzerlik raporuna göre kalibre edildi (kalibrasyon/turnitin/, 21.12.2026):
- Eşleşme metnin tamamında aranır (cümle sınırı yok). En az 5 kelimelik ortak parçalar, aynı kaynağa ait
  ve aralarında ≤6 kelime varsa tek küme sayılır; küme ≥8 kelimeyse (--min-kelime) endekse girer.
  Tek başına 6 kelime sayılmaz; araya atıf girse de iki yan ayrı ayrı sayılır.
- Alıntılar hariç: çift tırnak ("…", “…”, «…») içi taranmaz (tek tırnak taranır). Dahil: --alinti-dahil.
- Kaynakça endekse dahil (Turnitin ödevinde "kaynakçayı hariç tut" kapalıyken olduğu gibi); raporda iki değer
  de yazar. Hariç: --kaynakca-haric ("Kaynaklar/References…" başlığından sonrası, bir "Ek" başlığına kadar).
- Endeks = eşleşen kelime / belgedeki tüm kelimeler. Harf büyüklüğü, noktalama ve Türkçe karakter farkı önemsiz.

1. Birebir eşleşme: en az --min-kelime kelimelik n-gram örtüşmesi (endekse girer).
2. Anlamsal eşleşme (--anlamsal): çok dilli embedding ile parafraz şüphesi. Turnitin parafrazı
   saymadığı için endekse girmez; raporda ayrı listelenir.
3. Web taraması (--web): ayırt edici cümleler DuckDuckGo'da aranır, çıkan
   sayfalar indirilip karşılaştırılır. DİKKAT: seçilen cümleler arama motoruna gider.

Kaynak havuzu: calismalar/<alan>/ortak/kaynaklar/ klasörü (pdf, docx; oradaki md/txt notlar alınmaz) + --kaynak ile ekler.

Kullanım:
  uv run ortaklar/araclar/intihal.py calismalar/<alan>/ortak/bolumler/
  uv run ortaklar/araclar/intihal.py makale.docx --anlamsal --web
"""
from __future__ import annotations

import argparse
import json
import html
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metin import cumleler, dosya_oku, dosyalari_bul, normalize  # noqa: E402

from yollar import KOK, rapor_dizini, kaynak_dizinleri
RENKLER = ["#ff9a9a", "#9ad0ff", "#a8e6a1", "#ffd27f", "#d9a8ff", "#7fe0d9", "#ffb3e0", "#c9c98a"]


S = 5  # en kısa parça: kümede sayılabilecek en kısa ortak dizi (Turnitin kalibrasyonu, 2C/2G)
BOSLUK = 6  # aynı kaynağa ait parçalar arasında en çok bu kadar kelime varsa tek küme sayılır


def kelime_norm(w: str) -> str:
    w = w.replace("İ", "i").replace("I", "ı").lower()
    w = "".join(c for c in unicodedata.normalize("NFKD", w) if not unicodedata.combining(c))
    return w.replace("ı", "i")


_KAYNAKCA = re.compile(r"^\s*#*\s*(?:\d+(?:\.\d+)*[.)]?\s*)?(?:kaynaklar|kaynakça|kaynakca|references|"
                       r"bibliography|reference list|works cited|literature cited)\s*:?\s*$", re.I)
_EK = re.compile(r"^\s*#*\s*(?:ek|ekler|appendix|appendices|supplementary)\b", re.I)
_ALINTI = re.compile(r'"[^"\n]*"|“[^”\n]*”|«[^»\n]*»')


class Belge:
    """Metnin tamamı kelime kelime: (satır, başlangıç, bitiş, normal biçim, kaynakça mı, alıntı mı)."""

    def __init__(self, metinler: list[str]):
        self.satirlar, self.k = [], []
        for metin in metinler:
            icinde = False
            for satir in metin.splitlines():
                if _KAYNAKCA.match(satir):
                    icinde = True
                elif icinde and _EK.match(satir):
                    icinde = False
                satir = re.sub(r"^\s*#+\s*", "", satir)
                satir = re.sub(r"[*_`]", "", re.sub(r"\[(.*?)\]\(.*?\)", r"\1", satir))
                alinti = [m.span() for m in _ALINTI.finditer(satir)]
                si = len(self.satirlar)
                self.satirlar.append(satir)
                for m in re.finditer(r"\w+", satir):
                    a = any(x <= m.start() < y for x, y in alinti)
                    self.k.append((si, m.start(), m.end(), kelime_norm(m.group()), icinde, a))
            self.satirlar.append("")

    def norm(self, alinti_dahil: bool) -> list[str | None]:
        # hariç tutulan alıntı kelimeleri None: hiçbir diziyle eşleşmez, eşleşmeyi böler
        return [t[3] if (alinti_dahil or not t[5]) else None for t in self.k]


class Havuz:
    def __init__(self):
        self.kaynaklar: dict[str, list[str]] = {}  # ad -> cümleler (anlamsal karşılaştırma için)
        self.indeks: dict[tuple, set[str]] = defaultdict(set)

    def ekle(self, ad: str, metin: str):
        if ad in self.kaynaklar or len(metin.split()) < 30:
            return
        # PDF satır sonu hecelemesi: "neurol-\nogists", "ke- silmesi" → tek kelime (Turnitin de birleşik görür)
        metin = re.sub(r"(\w)[-\u00ad]\s+([a-zçğıöşü])", r"\1\2", metin)
        # PDF'te kelimeye yapışmış ticari marka üst simgesi: "QualtricsTM" → "Qualtrics" (Gemini A-01)
        metin = re.sub(r"([a-z])(?:TM|SM|®|™)(?=\W|$)", r"\1", metin)
        self.kaynaklar[ad] = cumleler(metin)
        k = normalize(metin)
        for i in range(len(k) - S + 1):
            self.indeks[tuple(k[i:i + S])].add(ad)


def esles(norm: list, havuz: Havuz, en_az: int) -> list[str | None]:
    """Her kelimeye eşleştiği kaynak (ya da None).

    1) En az S kelimelik ortak diziler kaynak başına kesintisiz parçalara (koşu) birleşir.
    2) Aynı kaynağın aralarında ≤BOSLUK kelime olan koşuları bir kümedir; küme toplamı ≥en_az ise sayılır
       (tek başına 6 kelime sayılmaz; 6+7+6 kelimelik yakın parçalar sayılır — Turnitin davranışı).
    3) Bir kelime birden çok kaynakla eşleşirse en çok kelimesi eşleşen kaynağa yazılır (çakışan kaynak gösterilmez).
    """
    kapsam: dict[str, set[int]] = defaultdict(set)
    for i in range(len(norm) - S + 1):
        w = norm[i:i + S]
        if None in w:
            continue
        for ad in havuz.indeks.get(tuple(w), ()):
            kapsam[ad].update(range(i, i + S))
    gecerli: dict[str, set[int]] = {}
    for ad, ks in kapsam.items():
        konum = sorted(ks)
        kosular, bas = [], konum[0]
        for x, y in zip(konum, konum[1:] + [None]):
            if y != x + 1:
                kosular.append((bas, x))
                bas = y
        tut, kume = set(), [kosular[0]]
        for k in kosular[1:] + [None]:
            if k and k[0] - kume[-1][1] - 1 <= BOSLUK:
                kume.append(k)
                continue
            if sum(b - a + 1 for a, b in kume) >= en_az:
                for a, b in kume:
                    tut.update(range(a, b + 1))
            kume = [k] if k else []
        if tut:
            gecerli[ad] = tut
    atama: list[str | None] = [None] * len(norm)
    for ad, ks in sorted(gecerli.items(), key=lambda x: -len(x[1])):
        for i in ks:
            if atama[i] is None:
                atama[i] = ad
    return atama


def web_tara(cumle_listesi: list[str], havuz: Havuz, en_fazla: int):
    import requests
    import trafilatura
    from ddgs import DDGS

    adaylar = sorted((c for c in cumle_listesi if len(c.split()) >= 12), key=lambda c: -len(set(normalize(c))))
    goruldu = set()
    with DDGS() as d:
        for c in adaylar[:en_fazla]:
            sorgu = " ".join(c.split()[:25])
            sonuclar = None
            for q in (f'"{sorgu}"', sorgu):  # önce birebir, sonuç yoksa tırnaksız
                try:
                    sonuclar = d.text(q, max_results=3)
                except Exception as e:  # ddgs boş sonuçta da hata fırlatır
                    if "No results" not in str(e):
                        print(f"  arama hatası: {e}")
                if sonuclar:
                    break
            for s in sonuclar or []:
                url = s.get("href")
                if not url or url in goruldu or "/aclick?" in url:  # reklam bağlantıları
                    continue
                goruldu.add(url)
                try:
                    r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
                    metin = trafilatura.extract(r.text) if "html" in r.headers.get("content-type", "") else None
                except Exception:
                    metin = None
                if metin:
                    havuz.ekle(url, metin)
                    print(f"  + {url}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Ücretsiz intihal / benzerlik kontrolü")
    ap.add_argument("girdi", nargs="+")
    ap.add_argument("--kaynak", nargs="*", default=[], help="ek kaynak dosya/klasörleri")
    ap.add_argument("--anlamsal", action="store_true", help="parafraz tespiti (embedding)")
    ap.add_argument("--anlamsal-esik", type=float, default=0.85)
    ap.add_argument("--web", action="store_true", help="DuckDuckGo ile web taraması")
    ap.add_argument("--web-sorgu", type=int, default=15, help="web'de aranacak cümle sayısı")
    ap.add_argument("--min-kelime", type=int, default=8, help="sayılacak en kısa eşleşme kümesi (Turnitin: 8)")
    ap.add_argument("--kaynakca-haric", action="store_true", help="kaynakçayı endekse katma (Turnitin filtresi)")
    ap.add_argument("--kaynakca-dahil", action="store_true", help=argparse.SUPPRESS)  # eski ad; artık varsayılan
    ap.add_argument("--alinti-dahil", action="store_true", help="tırnak içi alıntıları da tara")
    a = ap.parse_args()

    girdi_dosyalar = dosyalari_bul(a.girdi)
    belge = Belge([dosya_oku(f) for f in girdi_dosyalar])
    if not belge.k:
        sys.exit("Kontrol edilecek metin bulunamadı.")
    toplam = len(belge.k)
    n_kaynakca = sum(1 for t in belge.k if t[4])
    n_alinti = sum(1 for t in belge.k if t[5])
    duz = "\n".join(belge.satirlar)
    cl = cumleler(duz)
    print(f"{len(girdi_dosyalar)} dosya, {toplam} kelime. Kaynakça {n_kaynakca} kelime, "
          f"tırnak içi alıntı {n_alinti} kelime{'' if a.alinti_dahil else ' (hariç)'}.")

    havuz = Havuz()
    girdi_set = {f.resolve() for f in girdi_dosyalar}
    onbellek = {}  # kaynak kütüphanesinde zaten metne çevrilmiş PDF'ler yeniden okunmaz
    for d in kaynak_dizinleri(a.girdi):
        ind = d / "kutuphane" / "indeks.json"
        if ind.exists():
            for kid, m in json.loads(ind.read_text(encoding="utf-8")).items():
                mt = d / "kutuphane" / "metin" / f"{kid}.json"
                if mt.exists():
                    onbellek[Path(m.get("dosya", "")).name] = mt
    ek_set = {f.resolve() for f in dosyalari_bul(a.kaynak)} if a.kaynak else set()
    for f in dosyalari_bul([*(str(d) for d in kaynak_dizinleri(a.girdi)), *a.kaynak]):
        # kütüphanenin kendi dosyaları (kart, indeks) ve kaynakça/indeks notları kaynak değildir
        if f.resolve() in girdi_set or "kutuphane" in f.parts or f.name in ("kaynakca.md", "indeks.md"):
            continue
        # kaynak klasöründeki md/txt bizim notlarımızdır (yayımlanmış kaynak değil); yalnız --kaynak ile açıkça verilirse girer
        if f.suffix.lower() in (".md", ".txt") and f.resolve() not in ek_set:
            continue
        if f.name in onbellek:
            havuz.ekle(f.name, "\n\n".join(json.loads(onbellek[f.name].read_text(encoding="utf-8"))))
        else:
            havuz.ekle(f.name, dosya_oku(f))
    print(f"Yerel kaynak: {len(havuz.kaynaklar)}")
    if a.web:
        print("Web taraması…")
        web_tara(cl, havuz, a.web_sorgu)
    if not havuz.kaynaklar:
        print("⚠ Karşılaştırılacak kaynak yok: calismalar/<alan>/ortak/kaynaklar/ klasörüne PDF ekleyin veya --web kullanın.")

    # 1) birebir: belge düzeyinde, kümeli (bkz. esles)
    atama = esles(belge.norm(a.alinti_dahil), havuz, max(S, a.min_kelime))
    kaynak_kelime, kaynak_haric = defaultdict(int), defaultdict(int)
    for t, ad in zip(belge.k, atama):
        if ad:
            kaynak_kelime[ad] += 1
            if not t[4]:
                kaynak_haric[ad] += 1
    dahil = sum(kaynak_kelime.values()) / toplam
    haric = sum(kaynak_haric.values()) / toplam
    benzerlik, sayac = (haric, kaynak_haric) if a.kaynakca_haric else (dahil, kaynak_kelime)

    # 2) anlamsal (parafraz şüphesi; endekse girmez): birebir eşleşmesi az olan cümleler
    parafraz, parafraz_cumle = defaultdict(int), {}
    if a.anlamsal and havuz.kaynaklar:
        from sentence_transformers import SentenceTransformer, util

        eslesen_kelime = Counter(belge.k[i][3] for i, ad in enumerate(atama) if ad)
        adaylar = [c for c in cl if len(c.split()) >= 6
                   and sum(eslesen_kelime[kelime_norm(w)] > 0 for w in re.findall(r"\w+", c)) < 0.3 * len(c.split())]
        m = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
        k_cumle, k_ad = [], []
        for ad, cs in havuz.kaynaklar.items():
            for c in cs:
                if len(c.split()) >= 6:
                    k_cumle.append(c)
                    k_ad.append(ad)
        if k_cumle and adaylar:
            ke = m.encode(k_cumle, convert_to_tensor=True, batch_size=64, show_progress_bar=False)
            ge = m.encode(adaylar, convert_to_tensor=True, batch_size=64)
            benz = util.cos_sim(ge, ke)
            for i, c in enumerate(adaylar):
                d, j = benz[i].max(0)
                if d.item() >= a.anlamsal_esik:
                    parafraz_cumle[c] = (k_ad[j.item()], d.item())
                    parafraz[k_ad[j.item()]] += len(c.split())

    # rapor
    sirali = sorted(sayac.items(), key=lambda x: -x[1])
    p_sirali = sorted(parafraz.items(), key=lambda x: -x[1])
    adlar = [ad for ad, _ in sorted(kaynak_kelime.items(), key=lambda x: -x[1])] + [ad for ad, _ in p_sirali if ad not in kaynak_kelime]
    renk = {ad: RENKLER[i % len(RENKLER)] for i, ad in enumerate(adlar)}

    print(f"\nBenzerlik endeksi: %{100 * benzerlik:.0f}  (küme ≥{max(S, a.min_kelime)} kelime; "
          f"kaynakça {'hariç' if a.kaynakca_haric else 'dahil'}, alıntı {'dahil' if a.alinti_dahil else 'hariç'})")
    print(f"  kaynakça dahil %{100 * dahil:.0f} · kaynakça hariç %{100 * haric:.0f}")
    for i, (ad, n) in enumerate(sirali, 1):
        print(f"  {i}. %{100 * n / toplam:.1f}  {ad}")
    if p_sirali:
        print(f"Parafraz şüphesi (endekse dahil değil): %{100 * sum(parafraz.values()) / toplam:.1f}")
        for ad, n in p_sirali:
            print(f"  - %{100 * n / toplam:.1f}  {ad}")

    # metin: kelime düzeyinde renkli
    satir_html = []
    sira = 0
    for si, satir in enumerate(belge.satirlar):
        parca, konum = [], 0
        while sira < len(belge.k) and belge.k[sira][0] == si:
            _, x, y, _, kay, alt = belge.k[sira]
            parca.append(html.escape(satir[konum:x]))
            ad = atama[sira]
            stil = f"background:{renk[ad]}" if ad else ("color:#999" if (alt and not a.alinti_dahil) else "")
            baslik = html.escape(ad) if ad else ("alıntı (hariç)" if alt and not a.alinti_dahil else "")
            parca.append(f'<span style="{stil}" title="{baslik}">{html.escape(satir[x:y])}</span>' if stil else html.escape(satir[x:y]))
            konum = y
            sira += 1
        parca.append(html.escape(satir[konum:]))
        satir_html.append("".join(parca))
    govde = "<br>".join(satir_html)
    liste = "".join(
        f'<li><span style="background:{renk[ad]};padding:0 6px">%{100 * n / toplam:.1f}</span> '
        + (f'<a href="{html.escape(ad)}">{html.escape(ad)}</a>' if ad.startswith("http") else html.escape(ad))
        + "</li>"
        for ad, n in sirali
    )
    p_liste = "".join(f"<li>%{100 * n / toplam:.1f} {html.escape(ad)}</li>" for ad, n in p_sirali)
    p_cumle = "".join(f"<li>{html.escape(c)} <i>— {html.escape(ad)} (%{100 * d:.0f})</i></li>" for c, (ad, d) in parafraz_cumle.items())
    sayfa = f"""<!DOCTYPE html><html lang="tr"><meta charset="utf-8"><title>Benzerlik Raporu</title>
<body style="font-family:Georgia,serif;max-width:900px;margin:40px auto;line-height:1.7;color:#222">
<h1>Benzerlik Raporu</h1>
<p style="font-size:1.6em"><b>Benzerlik endeksi: %{100 * benzerlik:.0f}</b></p>
<p>Kaynakça dahil %{100 * dahil:.0f} · kaynakça hariç %{100 * haric:.0f}<br>
Dosyalar: {html.escape(", ".join(str(f) for f in girdi_dosyalar))}<br>
Kaynak sayısı: {len(havuz.kaynaklar)} | Yöntem: birebir, en az {S} kelimelik parçalar, küme ≥{max(S, a.min_kelime)} kelime{" + anlamsal" if a.anlamsal else ""}{" + web" if a.web else ""}<br>
Toplam {toplam} kelime; tırnak içi alıntı {n_alinti} kelime {"(dahil)" if a.alinti_dahil else "(hariç, gri)"}; kaynakça {n_kaynakca} kelime</p>
<h2>Eşleşen kaynaklar</h2><ol>{liste or "<li>Eşleşme yok</li>"}</ol>
{f"<h3>Parafraz şüphesi (endekse dahil değil)</h3><ul>{p_liste}</ul><ol>{p_cumle}</ol>" if p_liste else ""}
<h2>Metin</h2><p>{govde}</p></body></html>"""
    rapor = rapor_dizini(a.girdi) / "intihal.html"
    rapor.write_text(sayfa, encoding="utf-8")
    print(f"Rapor: {rapor}")


if __name__ == "__main__":
    main()

# /// script
# requires-python = ">=3.10"
# dependencies = ["pypdf>=4.0", "requests", "snowballstemmer", "pdfplumber"]
# ///
"""Yerel kaynak kütüphanesi — NotebookLM/Gemini kullanmayanlar için az token harcayan kaynak sorgusu.

PDF'ler bir kez metne çevrilir (sayfa sayfa) ve indekslenir; sonra yalnızca ilgili
paragraflar sayfa numarasıyla döner. Claude tam PDF okumaz.

Kütüphane yeri: <kaynaklar klasörü>/kutuphane/  (indeks.json, indeks.md, metin/, kartlar/)
Kaynaklar klasörü: --calisma KOD ise o çalışmanın kaynaklar/ klasörü; --konu KONU ise
calismalar/ALAN/ortak/kaynaklar/; --klasor ile doğrudan verilebilir.

Komutlar:
  kaynak ekle DOSYA.pdf [--doi DOI] [--id K-01]   PDF'i kütüphaneye ekle (DOI'yi PDF'ten bulmaya çalışır)
  kaynak tara KLASOR                               klasördeki tüm PDF'leri ekle (eklenenleri atlar)
  kaynak liste                                     kütüphanedeki kaynaklar (tek satır)
  kaynak ara "sorgu" [--n 6] [--id K-01]           en ilgili parçalar (~180 sözcük), sayfa ve bölümle
  kaynak kanit "iddia" [--n 5] [--id K-01]         iddiayı destekleyen birkaç cümle, [ID s.SAYFA · Bölüm] ile
  kaynak sayi "terim" [--id K-01]                  terimin geçtiği ve sayı/istatistik içeren cümleler
  kaynak sayfa ID SAYFA [--bul "ifade"]            tek sayfa (ya da sayfadaki ifadenin çevresi)
  kaynak kart ID                                   taslak kaynak kartı (künye, özet, yöntem, bulgular, sonuç)
  kaynak yenile                                    PDF metinlerini yeniden çıkar (tablolar dahil); künyeler korunur
Arama: Türkçe/İngilizce kök bulma (epilepsili ≈ epilepsy) + eşanlam sözlüğü (es_anlam.json; kütüphaneye
özgü ekler <kutuphane>/es_anlam.json) + BM25 sıralama. Kaynakça bölümü aramaya girmez.
Arama kapsamı belirtilmezse --calisma/--konu/--klasor'un hepsi taranır (calismalar/ altındaki tüm kütüphaneler).
"""
from __future__ import annotations

import argparse
import html
import json
import logging
import math
import re
import sys
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

logging.getLogger("pypdf").setLevel(logging.ERROR)
KOK = Path(__file__).resolve().parent.parent.parent
KAYIT = KOK / "calismalar" / "calismalar.json"
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+)", re.I)
SAYI_RE = re.compile(r"(\d+[.,]?\d*\s?%|%\s?\d+[.,]?\d*|\bn\s?=\s?\d+|\bp\s?[<=>]\s?0?[.,]\d+|\b(OR|RR|HR|CI|AOR)\b|\d+[.,]\d+)")
DUR = set("""the a an and or of in on for to with by from as at is are was were be been this that these those it its
we our their which who whom than then not no into over under between among also may can could should would
ve ile bir bu şu o da de ki için gibi olan olarak daha en çok ya veya ise her ne mi mı""".split())


# ---------- yardımcılar ----------
def kucuk(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


try:
    import snowballstemmer
    _KOK = (snowballstemmer.stemmer("english"), snowballstemmer.stemmer("turkish"))
except ImportError:  # kütüphane yoksa kaba kök: ilk 6 harf
    _KOK = None


@lru_cache(maxsize=200_000)
def kokler(w: str) -> tuple[str, ...]:
    """Bir sözcüğün İngilizce ve Türkçe kökleri (epilepsili, epilepsiye, epilepsy → epilepsi)."""
    if _KOK is None:
        return (w[:6],)
    en = _KOK[0].stemWord(w)
    tr = _KOK[1].stemWord(w)
    return tuple({en, tr, en[:7]})


def sozcukler(s: str) -> list[str]:
    s = unicodedata.normalize("NFC", kucuk(s))
    return [w for w in re.findall(r"[a-zçğıöşü0-9]+", s) if len(w) > 1 and w not in DUR]


def kelimeler(s: str) -> list[str]:
    """Metnin dizin terimleri (her sözcüğün kökleri)."""
    return [k for w in sozcukler(s) for k in kokler(w)]


def es_anlam_sozlugu(kutler: list[Path]) -> list[list[str]]:
    gruplar = []
    for f in [Path(__file__).parent / "es_anlam.json", *(k / "es_anlam.json" for k in kutler)]:
        if f.exists():
            gruplar += [[kucuk(x) for x in g] for g in json.loads(f.read_text(encoding="utf-8")) if isinstance(g, list)]
    return gruplar


def sorgu_gruplari(sorgu: str, kutler: list[Path]) -> list[dict[str, float]]:
    """Sorgunun her sözcüğü/ifadesi için {kök: ağırlık}; eşanlamlar 0.7 ağırlıkla eklenir."""
    sk = kucuk(sorgu)
    sozler = sozcukler(sorgu)
    gruplar = [{k: 1.0 for k in kokler(w)} for w in sozler]
    kaynak = {id(g): [w] for g, w in zip(gruplar, sozler)}  # grubun sorgudaki sözcük(ler)i
    for g in sorted(es_anlam_sozlugu(kutler), key=lambda g: -max(len(x) for x in g)):  # uzun ifade önce
        eslesen = [x for x in g if re.search(rf"\b{re.escape(x)}", sk)]
        if not eslesen:
            continue
        # çok sözcüklü ifade ("doğum kontrolü") tek kavram: sözcüklerinin grupları birleşir
        ifade = sozcukler(max(eslesen, key=len))
        uyan = [gr for gr in gruplar if any(sw.startswith(w) for sw in kaynak.get(id(gr), []) for w in ifade)]
        hedef, sw = {}, []
        for gr in uyan:
            hedef.update(gr)
            sw += kaynak.pop(id(gr), [])
            gruplar.remove(gr)
        gruplar.append(hedef)
        kaynak[id(hedef)] = sw
        for x in eslesen:
            for w in sozcukler(x):
                for k in kokler(w):
                    hedef[k] = 1.0
        for x in g:
            if x not in eslesen:
                for w in sozcukler(x):
                    for k in kokler(w):
                        hedef.setdefault(k, 0.9)
    return [g for g in gruplar if g]


def kayit_klasoru(kod: str) -> Path:
    v = json.loads(KAYIT.read_text(encoding="utf-8"))
    for c in v["aktif"] + v["arsiv"]:
        if c["kod"] == kod:
            return KOK / c["klasor"] / "kaynaklar"
    sys.exit(f"Çalışma bulunamadı: {kod}")


def hedef_klasor(a) -> Path:
    if a.klasor:
        return Path(a.klasor).resolve()
    if a.calisma:
        return kayit_klasoru(a.calisma)
    if a.alan:
        return KOK / "calismalar" / a.alan / "ortak" / "kaynaklar"
    sys.exit("Kaynak nereye eklensin? --calisma KOD, --konu KONU ya da --klasor DIZIN ver.")


def kutuphaneler(a) -> list[Path]:
    if a.klasor or a.calisma or a.alan:
        k = hedef_klasor(a) / "kutuphane"
        ek = []
        if a.calisma:  # çalışmanın konusundaki ortak kütüphane de aranır
            al = hedef_klasor(a).parent.parent / "ortak" / "kaynaklar" / "kutuphane"
            if al.exists():
                ek.append(al)
        return [x for x in [k, *ek] if (x / "indeks.json").exists()]
    return sorted(p.parent for p in (KOK / "calismalar").rglob("kutuphane/indeks.json"))


def indeks_oku(kut: Path) -> dict:
    f = kut / "indeks.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def indeks_yaz(kut: Path, ind: dict) -> None:
    kut.mkdir(parents=True, exist_ok=True)
    (kut / "indeks.json").write_text(json.dumps(ind, ensure_ascii=False, indent=1), encoding="utf-8")
    sat = ["# Kaynak kütüphanesi", "", "| ID | Künye | DOI | Sayfa | Dosya |", "|---|---|---|---|---|"]
    for k, m in sorted(ind.items()):
        sat.append(f"| {k} | {m.get('kunye', '')} | {m.get('doi', '')} | {m.get('sayfa', '')} | {m.get('dosya', '')} |")
    (kut / "indeks.md").write_text("\n".join(sat) + "\n", encoding="utf-8")


def metin(kut: Path, kid: str) -> list[str]:
    f = kut / "metin" / f"{kid}.json"
    if not f.exists():
        sys.exit(f"Metin yok: {kid}")
    return json.loads(f.read_text(encoding="utf-8"))


def bul_kaynak(a, kid: str) -> Path:
    for kut in kutuphaneler(a):
        if kid in indeks_oku(kut):
            return kut
    sys.exit(f"Kaynak bulunamadı: {kid} (kaynak liste ile bak)")


def crossref(doi: str) -> dict:
    try:
        import requests
        r = requests.get(f"https://api.crossref.org/works/{doi}", timeout=20,
                         headers={"User-Agent": "kaynak-kutuphane/1.0"})
        m = r.json()["message"]
        yazar = m.get("author", [])
        ad = (yazar[0].get("family", "") + (" ve ark." if len(yazar) > 2 else
              (" ve " + yazar[1].get("family", "") if len(yazar) == 2 else ""))) if yazar else ""
        yil = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
        return {"kunye": re.sub(r"<[^>]+>", "", html.unescape(f"{ad} {yil}. {(m.get('title') or [''])[0]}. {(m.get('container-title') or [''])[0]}"
                         f" {m.get('volume', '')}{'(' + m['issue'] + ')' if m.get('issue') else ''}:{m.get('page', '')}")),
                "yil": yil, "doi": m.get("DOI", doi)}
    except Exception:
        return {"doi": doi}


BOLUM = [("Özet", r"abstract|summary|özet|öz"), ("Giriş", r"introduction|background|giriş"),
         ("Yöntem", r"(?:materials?|patients?|subjects?)\s+and\s+methods?|methods?|methodology|study design|"
                    r"gereç\s+ve\s+yöntem(?:ler)?|yöntem(?:ler)?|materyal\s+ve\s+metod"),
         ("Bulgular", r"results?|findings|bulgular"), ("Tartışma", r"discussion|tartışma"),
         ("Sonuç", r"conclusions?|sonuç(?:lar)?|sonuç\s+ve\s+öneriler"),
         ("Kaynakça", r"references|bibliography|literature cited|kaynaklar|kaynakça")]
BOLUM_RE = re.compile(r"^\s*(?:\d+(?:\.\d+)*\.?\s*)?(" + "|".join(f"(?P<b{i}>{r})" for i, (_, r) in enumerate(BOLUM))
                      + r")\s*(?::|$)", re.I)
CUMLE_RE = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÇĞİÖŞÜ0-9\[(])")


def cumleler(sayfalar: list[str]):
    """(sayfa_no, bölüm, cümle) — başlık satırlarından bölüm izlenir (sayfalar arası sürer)."""
    bolum = "Giriş"
    for i, s in enumerate(sayfalar, 1):
        tampon = []
        def bosalt():
            metin_ = re.sub(r"\s+", " ", " ".join(tampon)).strip()
            tampon.clear()
            return [c.strip() for c in CUMLE_RE.split(metin_) if len(c.strip()) > 2]
        for satir in s.splitlines():
            m = BOLUM_RE.match(satir) if len(satir) < 60 or ":" in satir[:40] else None
            if m:
                for c in bosalt():
                    yield i, bolum, c
                bolum = next(BOLUM[j][0] for j in range(len(BOLUM)) if m.group(f"b{j}"))
                satir = satir[m.end():]
            tampon.append(satir)
        for c in bosalt():
            yield i, bolum, c


def paragraflar(sayfalar: list[str], hedef: int = 180):
    """(sayfa_no, bölüm, parça) — ~180 sözcüklük, cümle bölmeyen, bir cümle örtüşmeli parçalar."""
    parca, say, anahtar = [], 0, None
    for i, b, c in cumleler(sayfalar):
        if anahtar and (i, b) != anahtar:
            if parca:
                yield (*anahtar, " ".join(parca))
            parca, say = [], 0
        anahtar = (i, b)
        parca.append(c)
        say += len(c.split())
        if say >= hedef:
            yield (i, b, " ".join(parca))
            parca, say = [parca[-1]], len(parca[-1].split())
    if parca and anahtar and (say > 25 or len(parca) > 1):
        yield (*anahtar, " ".join(parca))


ARAMA_SURUM = 2


def dizin(kut: Path) -> dict:
    """Kütüphanenin arama dizini (kutuphane/arama.json); metin değişince yalnız o kaynak yeniden işlenir."""
    f = kut / "arama.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    except ValueError:
        d = {}
    if d.get("surum") != ARAMA_SURUM:
        d = {"surum": ARAMA_SURUM, "kaynak": {}}
    ind, degisti = indeks_oku(kut), False
    for kid in list(d["kaynak"]):
        if kid not in ind:
            del d["kaynak"][kid]; degisti = True
    for kid in ind:
        mf = kut / "metin" / f"{kid}.json"
        if not mf.exists():
            continue
        mt = mf.stat().st_mtime
        if d["kaynak"].get(kid, {}).get("mt") != mt:
            d["kaynak"][kid] = {"mt": mt, "p": [[s, b, p, Counter(kelimeler(p))]
                                                for s, b, p in paragraflar(metin(kut, kid)) if b != "Kaynakça"]}
            degisti = True
    if degisti:
        f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return d["kaynak"]


def bm25(a, sorgu: str) -> tuple[list, list]:
    """[(puan, kid, sayfa, bölüm, parça)] azalan sırada + sorgu grupları."""
    kutler = kutuphaneler(a)
    gruplar = sorgu_gruplari(sorgu, kutler)
    if not gruplar:
        sys.exit("Sorgu boş.")
    docs = [(kid, s, b, p, Counter(tf)) for kut in kutler for kid, v in dizin(kut).items()
            if not (a.id and kid != a.id) for s, b, p, tf in v["p"]]
    if not docs:
        sys.exit("Kütüphanede kaynak yok. Önce: kaynak tara <pdf klasörü> --konu/--calisma ...")
    N = len(docs)
    avg = sum(sum(d[4].values()) for d in docs) / N
    # nadirlik kavram düzeyinde: "gebelik" ve "pregnancy" aynı kavram → dil fark etmeksizin aynı idf
    dfg = [sum(1 for d in docs if any(t in d[4] for t in g)) for g in gruplar]
    idf = [math.log(1 + (N - x + .5) / (x + .5)) for x in dfg]
    puan = []
    for kid, s, b, p, tf in docs:
        L = sum(tf.values())
        sc = 0.0
        for g, gi in zip(gruplar, idf):  # her sorgu kavramı bir kez sayılır (en iyi kökü/eşanlamı)
            f = max((w * tf[t] for t, w in g.items() if t in tf), default=0.0)
            sc += gi * f * 2.2 / (f + 1.2 * (.25 + .75 * L / avg)) if f else 0.0
        if sc > 0:
            puan.append((sc, kid, s, b, p))
    puan.sort(key=lambda x: -x[0])
    return puan, gruplar


# ---------- komutlar ----------
def ekle(a, dosya: Path, kut: Path, ind: dict, kid: str | None = None, doi: str | None = None) -> str | None:
    try:
        sayfalar = sayfalari_cikar(dosya)
    except Exception as e:
        print(f"  ! okunamadı: {dosya.name} ({e})")
        return None
    if not kid:
        m = re.match(r"([A-Za-z]+-\d+)", dosya.stem)
        kid = m.group(1) if m else dosya.stem[:40]
    if not doi:
        m = DOI_RE.search(" ".join(sayfalar[:2]))
        doi = m.group(1).rstrip(".,;)") if m else ""
    meta = crossref(doi) if doi else {}
    toplam = sum(len(s.split()) for s in sayfalar)
    meta.update(dosya=str(dosya.relative_to(KOK)) if KOK in dosya.resolve().parents else str(dosya),
                sayfa=len(sayfalar), kelime=toplam)
    if not meta.get("kunye"):
        meta["kunye"] = dosya.stem.replace("_", " ")
    if toplam < 50 * max(1, len(sayfalar)) // 2:
        meta["uyari"] = "metin az — taranmış PDF olabilir (OCR gerekir)"
    (kut / "metin").mkdir(parents=True, exist_ok=True)
    (kut / "metin" / f"{kid}.json").write_text(json.dumps(sayfalar, ensure_ascii=False), encoding="utf-8")
    ind[kid] = meta
    print(f"  + {kid}: {meta['kunye'][:90]}" + (f"  [{meta['uyari']}]" if meta.get("uyari") else ""))
    return kid


def ara(a):
    puan, _ = bm25(a, a.sorgu)
    goruldu, n = Counter(), 0
    for sc, kid, s, b, p in puan:
        if goruldu[kid] >= 2 and not a.id:  # tek kaynak listeyi doldurmasın
            continue
        goruldu[kid] += 1
        print(f"[{kid} s.{s} · {b}] {p[:a.uzunluk]}{'…' if len(p) > a.uzunluk else ''}\n")
        n += 1
        if n >= a.n:
            break
    if not n:
        print("Eşleşme yok. Farklı terim dene (eşanlam eklemek için: ortaklar/araclar/es_anlam.json).")


def kanit(a):
    """İddiayı en iyi karşılayan cümleler: önce BM25 ile parçalar, sonra parçalardaki cümleler kapsamaya göre."""
    puan, gruplar = bm25(a, a.iddia)
    adaylar, goruldu = [], set()
    for sira, (sc, kid, s, b, p) in enumerate(puan[:25]):
        for c in CUMLE_RE.split(p):
            if len(c) < 40 or len(c) > 600 or (kid, c) in goruldu or re.match(r"(?i)\s*(key\s?words|anahtar (kelime|sözcük))", c):
                continue
            goruldu.add((kid, c))
            ck = set(kelimeler(c))
            kapsam = sum(max((w for t, w in g.items() if t in ck), default=0) for g in gruplar) / len(gruplar)
            if kapsam < 0.5:
                continue
            adaylar.append((kapsam + (0.15 if SAYI_RE.search(c) else 0) + (0.1 if b in ("Bulgular", "Özet", "Sonuç") else 0)
                            - sira * 0.01, kid, s, b, c))
    adaylar.sort(key=lambda x: -x[0])
    sayac, n = Counter(), 0
    for _, kid, s, b, c in adaylar:
        if sayac[kid] >= 2 and not a.id:
            continue
        sayac[kid] += 1
        print(f"[{kid} s.{s} · {b}] {c}")
        n += 1
        if n >= a.n:
            break
    if not n:
        print("Kaynaklarda bu iddiayı karşılayan cümle bulunamadı (kaynakta yok olabilir; `kaynak ara` ile geniş bak).")


def sayi(a):
    kutler = kutuphaneler(a)
    gruplar = sorgu_gruplari(a.terim, kutler)
    for kut in kutler:
        for kid in indeks_oku(kut):
            if a.id and kid != a.id:
                continue
            for i, b, c in cumleler(metin(kut, kid)):
                if b == "Kaynakça" or len(c) >= 450 or not SAYI_RE.search(c):
                    continue
                ck = set(kelimeler(c))
                if all(any(t in ck for t in g) for g in gruplar):
                    print(f"[{kid} s.{i} · {b}] {c}")


def sayfa(a):
    kut = bul_kaynak(a, a.id)
    ss = metin(kut, a.id)
    if not 1 <= a.no <= len(ss):
        sys.exit(f"Sayfa aralığı 1–{len(ss)}")
    s = re.sub(r"\s+", " ", ss[a.no - 1])
    if a.bul:
        i = kucuk(s).find(kucuk(a.bul))
        if i < 0:
            sys.exit("İfade bu sayfada yok.")
        s = s[max(0, i - 500): i + 700]
    print(f"[{a.id} s.{a.no}] {s}")


def kart(a):
    kut = bul_kaynak(a, a.id)
    m = indeks_oku(kut)[a.id]
    ss = metin(kut, a.id)
    cs = [(i, b, c) for i, b, c in cumleler(ss) if b != "Kaynakça"]
    bol = lambda ad, n: [f"- s.{i}: {c}" for i, b, c in cs if b == ad and len(c) > 40][:n]
    ilk = re.sub(r"\s+", " ", " ".join(ss[:2]))
    oz = re.search(r"(?i)(abstract|özet|background|objective|purpose|amaç)[:\s](.{200,1800}?)(?=\b(introduction|giriş|keywords|anahtar kelimeler)\b)", ilk)
    ozet = oz.group(2).strip() if oz else "\n".join(bol("Özet", 6)) or f"(bulunamadı — kaynak sayfa {a.id} 1 ile bak)"
    sayisal = lambda c: SAYI_RE.search(c) and 60 < len(c) < 350 and re.search(r"(?i)(%|n\s?=|p\s?[<=]|OR|CI)", c)
    bulgular = [f"- s.{i}: {c}" for i, b, c in cs if b == "Bulgular" and sayisal(c)]
    if len(bulgular) < 5:  # bölüm başlığı tanınmadıysa tüm metin
        bulgular += [f"- s.{i} ({b}): {c}" for i, b, c in cs if b != "Bulgular" and sayisal(c)]
    tablolar = sum(s.count("[TABLO") for s in ss)
    yol = kut / "kartlar" / f"{a.id}.md"
    yol.parent.mkdir(exist_ok=True)
    yol.write_text(
        f"# {a.id} — taslak kart (otomatik; doğrulanmadan kullanma)\n\n"
        f"- Künye: {m.get('kunye', '')}\n- DOI: {m.get('doi', '—')}\n- Dosya: {m.get('dosya', '')} ({m.get('sayfa')} s.)"
        f"{f' · {tablolar} tablo' if tablolar else ''}\n\n"
        f"## Özet (PDF'ten)\n{ozet}\n\n"
        f"## Yöntem (ilk cümleler)\n" + ("\n".join(bol("Yöntem", 4)) or "(bölüm tanınmadı)") + "\n\n"
        f"## Sayısal bulgular (ilk 15)\n" + "\n".join(bulgular[:15]) + "\n\n"
        f"## Sonuç (yazarların)\n" + ("\n".join(bol("Sonuç", 3)) or "(bölüm tanınmadı)") + "\n\n"
        "## Çalışmada kullanım yeri\n- \n", encoding="utf-8")
    print(f"Kart: {yol.relative_to(KOK)} · {len(bulgular)} sayısal cümle (ilk 15 yazıldı)")


def sayfalari_cikar(dosya: Path) -> list[str]:
    """Sayfa metinleri (pypdf) + varsa tablolar satır satır (pdfplumber): '[TABLO] hücre | hücre'."""
    from pypdf import PdfReader
    sayfalar = [(p.extract_text() or "") for p in PdfReader(str(dosya)).pages]
    try:
        import pdfplumber
        with pdfplumber.open(str(dosya)) as pdf:
            for i, pg in enumerate(pdf.pages[:len(sayfalar)]):
                for t in pg.extract_tables() or []:
                    satirlar = [" | ".join(re.sub(r"\s+", " ", h or "").strip() for h in r) for r in t if any(r)]
                    hucre = [h for r in t for h in r if h]
                    sutun = max((sum(1 for h in r if h) for r in t), default=0)
                    if len(satirlar) > 1 and sutun >= 2 and sum(len(h) for h in hucre) / max(1, len(hucre)) < 45:
                        sayfalar[i] += "\n\n[TABLO]\n" + "\n".join(f"[TABLO] {r}" for r in satirlar) + "\n"
    except Exception:
        pass  # tablo okunamazsa düz metinle devam
    return sayfalar


def yenile(a):
    n = 0
    for kut in kutuphaneler(a):
        ind = indeks_oku(kut)
        for kid, m in ind.items():
            f = Path(m.get("dosya", ""))
            f = f if f.is_absolute() else KOK / f
            if not f.exists():
                print(f"  ! PDF yok: {kid} ({m.get('dosya')})")
                continue
            try:
                (kut / "metin" / f"{kid}.json").write_text(json.dumps(sayfalari_cikar(f), ensure_ascii=False), encoding="utf-8")
                n += 1
            except Exception as h:
                print(f"  ! okunamadı: {kid} ({type(h).__name__})")
        dizin(kut)
    print(f"Yenilendi: {n} kaynak (tablolar dahil); arama dizini güncellendi.")


def main():
    p = argparse.ArgumentParser(prog="kaynak", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ortak = argparse.ArgumentParser(add_help=False)
    ortak.add_argument("--calisma"); ortak.add_argument("--konu", "--alan", dest="alan"); ortak.add_argument("--klasor")
    s = p.add_subparsers(dest="k", required=True)
    e = s.add_parser("ekle", parents=[ortak]); e.add_argument("dosya"); e.add_argument("--doi"); e.add_argument("--id")
    t = s.add_parser("tara", parents=[ortak]); t.add_argument("pdf_klasoru")
    s.add_parser("liste", parents=[ortak])
    r = s.add_parser("ara", parents=[ortak]); r.add_argument("sorgu"); r.add_argument("--n", type=int, default=6)
    r.add_argument("--id"); r.add_argument("--uzunluk", type=int, default=600)
    kn = s.add_parser("kanit", parents=[ortak]); kn.add_argument("iddia"); kn.add_argument("--n", type=int, default=5)
    kn.add_argument("--id")
    s.add_parser("yenile", parents=[ortak])
    n = s.add_parser("sayi", parents=[ortak]); n.add_argument("terim"); n.add_argument("--id")
    g = s.add_parser("sayfa", parents=[ortak]); g.add_argument("id"); g.add_argument("no", type=int); g.add_argument("--bul")
    k = s.add_parser("kart", parents=[ortak]); k.add_argument("id")
    a = p.parse_args()

    if a.k in ("ekle", "tara"):
        kut = hedef_klasor(a) / "kutuphane"
        ind = indeks_oku(kut)
        if a.k == "ekle":
            ekle(a, Path(a.dosya).resolve(), kut, ind, a.id, a.doi)
        else:
            var = {Path(m.get("dosya", "")).name for m in ind.values()}
            for f in sorted(Path(a.pdf_klasoru).resolve().rglob("*.pdf")):
                if f.name not in var:
                    ekle(a, f, kut, ind)
        indeks_yaz(kut, ind)
        dizin(kut)
        print(f"Kütüphane: {kut.relative_to(KOK)} · {len(ind)} kaynak")
    elif a.k == "liste":
        for kut in kutuphaneler(a):
            print(f"## {kut.relative_to(KOK)}")
            for kid, m in sorted(indeks_oku(kut).items()):
                print(f"{kid}: {m.get('kunye', '')[:100]}" + (" ⚠" if m.get("uyari") else ""))
    else:
        {"ara": ara, "kanit": kanit, "sayi": sayi, "sayfa": sayfa, "kart": kart, "yenile": yenile}[a.k](a)


if __name__ == "__main__":
    main()

"""Yapay zekâ dili taraması — 3 mod + uyarlanabilir (önerilen) ayar.

Modlar:
  hibrit  (varsayılan) orta ağırlık: Binoculars + Fast-DetectGPT (aynı Qwen 1.5B çifti) + Türkçede kalıp denetimi ve fakespot, İngilizce metinde
          + desklib. Tek birleşik rapor.
  hafif   ağır model yok: Binoculars küçük çift (Qwen 0.5B); yalnız çok yüksek çıkan paragrafları raporlar.
  detay   5 yöntemin hepsi (binoculars, fastdetect, desklib, fakespot, chatgptrob); her yöntemin raporu ayrı
          + birleşik sonuç + bu bilgisayara göre öneri.
  onerilen  belgenin diline, uzunluğuna ve bilgisayarın donanımına göre kurallarla kurulan ayar
          (3 moda bağlı değil). --oner ile model yüklemeden yalnız öneriyi yazar.

Kullanım:
  ortaklar/araclar/ai-tarama DOSYA... --oner            # öneri (hızlı, model yüklemez)
  ortaklar/araclar/ai-tarama DOSYA... --mod hibrit|hafif|detay|onerilen
Rapor: <çalışma>/raporlar/ai-tarama.md (+ .json). Metin bilgisayardan çıkmaz.
Kalibrasyon (kalibrasyon/coklu.json) varsa eşik ve ağırlıklar oradan gelir.
"""
from __future__ import annotations

import argparse
import gc
import json
import math
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metin import dosya_oku, dosyalari_bul, markdown_temizle, paragraflar  # noqa: E402
from yollar import rapor_dizini  # noqa: E402

A = Path(__file__).resolve().parent
KALIB = A / "kalibrasyon" / "coklu.json"          # bu bilgisayara özel (isteğe bağlı, pakete girmez)
KALIB_HAZIR = A / "kalibrasyon" / "hazir.json"    # pakette gelen hazır kalibrasyon (varsayılan)
OZEL_KALIB_UYARI = ("Bu bilgisayara özel kalibrasyon ÇOK uzun sürer: güçlü bilgisayarda saatler, sıradan "
                    "dizüstünde bir günü bulabilir; bilgisayar o sürede yavaşlar. Hazır kalibrasyon çoğu kullanıcı için yeterlidir.")


def ozel_kalib_gecerli() -> bool:
    """Bu bilgisayarda yapılmış ve seti güncel özel kalibrasyon var mı."""
    if not KALIB.exists():
        return False
    k = json.loads(KALIB.read_text())
    return k.get("makine") == makine_izi() and k.get("set_izi") == set_izi()


def kalib_oku() -> dict:
    """Kalibrasyon: geçerli özel kalibrasyon varsa o, yoksa paketteki hazır kalibrasyon."""
    if ozel_kalib_gecerli() or (KALIB.exists() and not KALIB_HAZIR.exists()):
        return json.loads(KALIB.read_text())
    return json.loads(KALIB_HAZIR.read_text()) if KALIB_HAZIR.exists() else {}
MIN_KELIME = 40
BUYUK, KUCUK = "Qwen/Qwen2.5-1.5B", "Qwen/Qwen2.5-0.5B"
HF = {"desklib": "desklib/ai-text-detector-v1.01",
      "fakespot": "fakespot-ai/roberta-base-ai-text-detection-v1",
      "chatgptrob": "Hello-SimpleAI/chatgpt-detector-roberta"}
BOYUT_GB = {BUYUK: 6.2, KUCUK: 2.0, HF["desklib"]: 1.7, HF["fakespot"]: 0.5, HF["chatgptrob"]: 0.5}  # indirme (çift için toplam)
# Yöntem güvenleri (kalibrasyon yokken). Sınıflandırıcıların üçü İngilizce eğitimli → Türkçede düşük.
AGIRLIK = {"tr": {"kalip": 0.5, "binoculars": 1.0, "fastdetect": 1.0, "desklib": 0.4, "fakespot": 0.3, "chatgptrob": 0.2},
           "en": {"kalip": 0.0, "binoculars": 1.0, "fastdetect": 0.8, "desklib": 1.0, "fakespot": 0.7, "chatgptrob": 0.4}}
TUM = ["binoculars", "fastdetect", "desklib", "fakespot", "chatgptrob", "kalip"]
MODLAR = {
    "hibrit": {"bino": BUYUK, "yontem": ["binoculars", "fastdetect", "kalip"], "en_ek": ["desklib", "fakespot"], "tr_ek": ["fakespot", "desklib"], "rapor": "tek", "yalniz_yuksek": False},
    "hafif": {"bino": KUCUK, "yontem": ["binoculars", "kalip"], "en_ek": [], "rapor": "tek", "yalniz_yuksek": True},
    "detay": {"bino": BUYUK, "yontem": TUM, "en_ek": [], "rapor": "ayri", "yalniz_yuksek": False},
}
YUKSEK = 0.85  # hafif mod: yalnız bu birleşik olasılığın üstü raporlanır

# Kurulum profilleri (bilgisayarın belleğine göre; yalnız profildeki modeller indirilir ve kullanılır).
# Başarı: belge düzeyi ölçüm seti, cümle düzeyi yakalama / insana yanlış alarm (geliştirici ölçümü 23.12).
PROFIL = {
    "tam":   {"bino": BUYUK, "yontem": ["binoculars", "fastdetect", "kalip", "desklib", "fakespot"], "ram_gb": 16,
              "indirme_gb": 8.4, "basari": {"tr": "%64 / %0", "en": "%85 / %0"}},
    "orta":  {"bino": KUCUK, "yontem": ["binoculars", "fastdetect", "kalip", "desklib", "fakespot"], "ram_gb": 8,
              "indirme_gb": 4.2, "basari": {"tr": "%58 / %0", "en": "%88 / %0"}},
    "hafif": {"bino": None, "yontem": ["kalip", "desklib", "fakespot"], "ram_gb": 0,
              "indirme_gb": 2.2, "basari": {"tr": "%33 / %0", "en": "%82 / %0"}},
}


def kurulum_onerisi(hw: dict | None = None) -> dict:
    """Kurulumdan önce: bu bilgisayarın belleğine (ve ekran kartına) göre profil önerisi."""
    hw = hw or donanim()
    ram = hw["ram_gb"] or 8
    bellek = max(ram, hw["vram_gb"] or 0) if hw["cihaz"] == "cuda" else ram
    disk = hw.get("disk_bos_gb") or 999
    ad = "tam" if bellek >= 16 else ("orta" if bellek >= 8 else "hafif")
    while PROFIL[ad]["indirme_gb"] + 2 > disk and ad != "hafif":
        ad = "orta" if ad == "tam" else "hafif"
    pr = PROFIL[ad]
    neden = f"{bellek:.0f} GB bellek" + (" + ekran kartı" if hw["cihaz"] in ("mps", "cuda") else "") + f", {disk:.0f} GB boş disk"
    return {"profil": ad, "neden": neden, "indirme_gb": pr["indirme_gb"], "basari": pr["basari"], "donanim": hw}


def profil_modelleri(ad: str) -> list[str]:
    pr = PROFIL[ad]
    m = [pr["bino"], pr["bino"] + "-Instruct"] if pr["bino"] else []
    return m + [HF[y] for y in pr["yontem"] if y in HF]


def profil_indir(ad: str) -> None:
    """Profilin modellerini önceden indirir (ilk taramada beklememek için); inmiş olanı atlar."""
    from huggingface_hub import snapshot_download
    for m in profil_modelleri(ad):
        if indirildi(m):
            print(f"✓ {m} zaten var")
            continue
        print(f"… {m} indiriliyor")
        snapshot_download(m)
        print(f"✓ {m}")
    print(f"Profil '{ad}' hazır.")


def profil_oku() -> str:
    try:
        return json.loads((A.parent / "ayarlar.json").read_text(encoding="utf-8")).get("ai_profil") or ""
    except Exception:
        return ""


# ---------- donanım ve dil ----------
def donanim() -> dict:
    d = {"cihaz": "cpu", "ram_gb": None, "vram_gb": None, "cekirdek": os.cpu_count() or 1,
         "disk_bos_gb": round(shutil.disk_usage(Path.home()).free / 1e9, 1)}
    try:
        import psutil
        d["ram_gb"] = round(psutil.virtual_memory().total / 1e9, 1)
    except Exception:
        pass
    try:
        import torch
        if torch.backends.mps.is_available():
            d["cihaz"] = "mps"  # Apple: birleşik bellek → ram_gb geçerli
        elif torch.cuda.is_available():
            d["cihaz"] = "cuda"
            d["vram_gb"] = round(torch.cuda.get_device_properties(0).total_memory / 1e9, 1)
    except Exception:
        pass
    return d


def indirildi(model: str) -> bool:
    kok = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
    return (kok / ("models--" + model.replace("/", "--"))).is_dir()


TR_KELIME = set("ve bir bu da de ile için olarak olan daha çok gibi ancak ise kadar sonra göre veya ayrıca".split())
EN_KELIME = set("the of and to in is that for with as are was by on this be from which were".split())


def dil_bul(metin: str) -> str:
    k = re.findall(r"[a-zçğıöşü]+", metin.lower())
    if not k:
        return "tr"
    tr = sum(w in TR_KELIME for w in k) + len(re.findall(r"[çğışöü]", metin.lower())) / 5
    en = sum(w in EN_KELIME for w in k)
    return "en" if en > 1.3 * tr else "tr"


# ---------- öneri (uyarlanabilir) ----------
def oner(metinler: dict[str, list[str]], hw: dict | None = None) -> dict:
    """Belgenin dili/uzunluğu ve donanıma göre ayar; 3 moda bağlı değildir."""
    hw = hw or donanim()
    tum = " ".join(p for ps in metinler.values() for p in ps)
    dil, kelime = dil_bul(tum), len(tum.split())
    npar = max(1, round(kelime / 150))  # pencere sayısı (yarı örtüşen ~300 kelime)
    ram = hw["ram_gb"] or 8
    gpu = hw["cihaz"] in ("mps", "cuda")
    bellek = (hw["vram_gb"] or ram) if hw["cihaz"] == "cuda" else ram
    neden, yontem = [], []

    if bellek >= 10 or (gpu and bellek >= 8):
        bino = BUYUK
        neden.append(f"{bellek:.0f} GB bellek{' + ekran kartı' if gpu else ''}: büyük Binoculars çifti (Qwen 1.5B)")
    else:
        bino = KUCUK
        neden.append(f"{bellek:.0f} GB bellek: küçük Binoculars çifti (Qwen 0.5B)")
    yontem.append("binoculars")
    if bino == BUYUK or gpu:
        yontem.append("fastdetect")
        neden.append("Fast-DetectGPT aynı modelleri kullanıyor, ek bellek gerekmez")

    kalib = kalib_oku()
    auc = kalib_dil(dil).get("auc") or (kalib.get("auc") or {}).get(dil, {})
    for y in ("desklib", "fakespot", "chatgptrob"):
        if dil == "tr" and max((v for k, v in auc.items() if k.split("@")[0] == y), default=0) < 0.7:
            continue
        gerek = {"desklib": 4, "fakespot": 2, "chatgptrob": 2}[y]
        if y == "chatgptrob" and dil == "en" and "fakespot" in yontem:
            continue  # ikisi aynı mimari; biri yeter
        if bellek - (6 if bino == BUYUK else 2) >= gerek:
            yontem.append(y)
    if dil == "tr":
        neden.append("Türkçe metin: İngilizce eğitimli sınıflandırıcılar (desklib, fakespot, chatgptrob) "
                     + ("kalibrasyonda yeterli çıkanlar dışında " if auc else "") + "devre dışı")
    else:
        neden.append("İngilizce metin: sınıflandırıcılar belleğin yettiği ölçüde eklendi")

    # süre tahmini (pencere başına saniye, kaba; pencere ~2 paragraf uzunluğunda)
    hiz = {("mps", BUYUK): 0.5, ("cuda", BUYUK): 0.3, ("cpu", BUYUK): 2.5,
           ("mps", KUCUK): 0.2, ("cuda", KUCUK): 0.15, ("cpu", KUCUK): 0.9}[(hw["cihaz"], bino)]
    sure = npar * (2 * hiz * (1.6 if "fastdetect" in yontem else 1) + 0.3 * sum(y in HF for y in yontem))
    if sure > 900 and bino == BUYUK and not gpu:
        bino, sure = KUCUK, sure / 2.8
        neden.append(f"uzun belge (~{npar} pencere) ve ekran kartı yok: süreyi kısaltmak için küçük çifte geçildi")
    yalniz_yuksek = bellek < 6
    pr = PROFIL.get(profil_oku())
    if pr:  # kurulum profili: yalnız kurulu modeller
        yontem = [y for y in yontem if y in pr["yontem"]] + [y for y in pr["yontem"] if y not in yontem and y in HF]
        if pr["bino"]:
            bino = pr["bino"]
        else:
            yontem = [y for y in yontem if y not in ("binoculars", "fastdetect")]
        if dil == "tr" and "kalip" in pr["yontem"] and "kalip" not in yontem:
            yontem.append("kalip")
        neden.append(f"kurulum profili: {profil_oku()}")
    if yalniz_yuksek:
        neden.append("bellek çok düşük: yanlış alarmı azaltmak için yalnız çok yüksek olasılıklar raporlanır")
    if kelime < 300:
        neden.append(f"belge kısa ({kelime} kelime): sonuç güvenilir değil (Turnitin de 300 kelime altını değerlendirmez)")
    eksik = [m for m in [bino, bino + "-Instruct"] + [HF[y] for y in yontem if y in HF] if not indirildi(m)]
    if eksik:
        gb = (BOYUT_GB[bino] if bino in eksik or bino + "-Instruct" in eksik else 0) + sum(BOYUT_GB.get(m, 0) for m in eksik if m in HF.values())
        neden.append(f"ilk çalıştırmada model inecek (~{gb:.1f} GB)")
        if hw["disk_bos_gb"] < 10:
            neden.append(f"diskte {hw['disk_bos_gb']} GB boş yer var; yer açılması gerekebilir")
    return {"ad": "onerilen", "dil": dil, "kelime": kelime, "paragraf": npar, "bino": bino, "yontem": yontem,
            "rapor": "tek", "yalniz_yuksek": yalniz_yuksek, "sure_dk": round(sure / 60, 1), "neden": neden, "donanim": hw}


def mod_plani(mod: str, metinler: dict[str, list[str]]) -> dict:
    if mod == "onerilen":
        return oner(metinler)
    m = MODLAR[mod]
    dil = dil_bul(" ".join(p for ps in metinler.values() for p in ps))
    yontem = list(dict.fromkeys(m["yontem"] + m.get(f"{dil}_ek", [])))
    neden = []
    agr = kalib_dil(dil)["agirlik"]
    if agr and mod != "detay":  # kalibrasyonda bu dilde işe yaramayan (ağırlık 0) yöntem çıkar
        plan0 = {"bino": m["bino"]}
        sifir = [y for y in yontem if y != "binoculars" and agr.get(anahtar(y, plan0), 1) == 0]
        yontem = [y for y in yontem if y not in sifir]
        if sifir:
            neden.append(f"kalibrasyonda {dil} metinde işe yaramayan yöntem çıkarıldı: {', '.join(sifir)}")
    bino = m["bino"]
    pr = PROFIL.get(profil_oku())
    if pr:  # kurulumda seçilen profil: yalnız onun modelleri
        disari = [y for y in yontem if y not in pr["yontem"]]
        yontem = [y for y in yontem if y in pr["yontem"]] or list(pr["yontem"])
        bino = pr["bino"] or bino
        if disari:
            neden.append(f"kurulum profili '{profil_oku()}': {', '.join(disari)} kurulu değil")
    return {"ad": mod, "dil": dil, "bino": bino, "yontem": yontem,
            "rapor": m["rapor"], "yalniz_yuksek": m["yalniz_yuksek"], "neden": neden, "donanim": donanim()}


# ---------- puanlama ----------
def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-max(-30, min(30, x))))


def _bosalt():
    gc.collect()
    try:
        import torch
        if torch.backends.mps.is_available():
            torch.mps.empty_cache()
        elif torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


VARS_DONUSUM = {"kalip": (1, 1.0), "binoculars": (-1, 0.03), "fastdetect": (1, 0.5), "desklib": (1, 0.1), "fakespot": (1, 0.1), "chatgptrob": (1, 0.1)}


def anahtar(y: str, plan: dict) -> str:
    """Kalibrasyon anahtarı: Binoculars/Fast-DetectGPT eşiği model boyuna bağlıdır."""
    return f"{y}@{plan['bino'].split('/')[-1]}" if y in ("binoculars", "fastdetect") else y


ONBELLEK = A.parent / ".onbellek" / "ai_skor.json"  # makineye özgü; pakete ve depoya girmez


def _onbellek_oku() -> dict:
    try:
        return json.loads(ONBELLEK.read_text())
    except Exception:
        return {}


def _onbellek_yaz(d: dict) -> None:
    ONBELLEK.parent.mkdir(parents=True, exist_ok=True)
    if len(d) > 200_000:  # sınırsız büyümesin: en eski yarıyı at
        d = dict(list(d.items())[len(d) // 2:])
    ONBELLEK.write_text(json.dumps(d, separators=(",", ":")))


def _skorla(ob: dict, ad: str, metinler: dict[str, list[str]], yukle) -> dict[str, list[float]]:
    """Önbellekli puanlama: aynı yöntem+model+metin bir kez puanlanır; model yalnız eksik metin varsa yüklenir."""
    import hashlib
    h = lambda p: f"{ad}|{hashlib.sha1(p.encode()).hexdigest()[:16]}"
    eksik = list(dict.fromkeys(p for ps in metinler.values() for p in ps if h(p) not in ob))
    if eksik:
        fn, bosalt = yukle()
        for p in eksik:
            ob[h(p)] = fn(p)
        bosalt()
    return {k: [ob[h(p)] for p in ps] for k, ps in metinler.items()}


def ham_puanla(plan: dict, metinler: dict[str, list[str]]) -> dict[str, dict[str, list[float]]]:
    """{yöntem: {dosya: [ham skor, ...]}} — yöntemler sırayla yüklenip bırakılır (tepe bellek tek yöntem kadar);
    skorlar önbellekte (değişmeyen metin yeniden puanlanmaz)."""
    out: dict = {}
    ob = _onbellek_oku()
    if "kalip" in plan["yontem"] and plan.get("dil", "tr") == "tr":
        out["kalip"] = {k: [kalip_skoru(p) for p in ps] for k, ps in metinler.items()}
    if {"binoculars", "fastdetect"} & set(plan["yontem"]):
        tut: dict = {}

        def bino_yukle():
            if "b" not in tut:
                from ai_dedektor import Binoculars
                print(f"… Binoculars ({plan['bino'].split('/')[-1]}) yükleniyor")
                tut["b"] = Binoculars(plan["bino"], plan["bino"] + "-Instruct")
            return tut["b"]

        mdl = plan["bino"].split("/")[-1]
        if "binoculars" in plan["yontem"]:
            out["binoculars"] = _skorla(ob, f"binoculars@{mdl}", metinler, lambda: (bino_yukle().skor, lambda: None))
        if "fastdetect" in plan["yontem"]:
            def fd_yukle():
                from ai_coklu import FastDetect
                return FastDetect(bino_yukle()).skor, lambda: None
            out["fastdetect"] = _skorla(ob, f"fastdetect@{mdl}", metinler, fd_yukle)
        tut.clear()
        _bosalt()
    for y in [y for y in plan["yontem"] if y in HF]:
        def hf_yukle(y=y):
            from ai_coklu import Siniflandirici
            print(f"… {y} yükleniyor")
            s_ = Siniflandirici(HF[y])
            return s_.skor, _bosalt
        try:
            out[y] = _skorla(ob, y, metinler, hf_yukle)
        except Exception as e:
            print(f"[{y}] atlandı: {type(e).__name__}")
    _onbellek_yaz(ob)
    return out


def kalip_skoru(metin: str) -> float:
    """Türkçe kalıp denetimi (detect_tr_ai, model yok): kalıp yoğunluğu + -mektedir yoğunluğu + tekdüze cümle ritmi."""
    from detect_tr_ai import analyze_text
    r = analyze_text(metin, register="akademik-resmi", markdown=False)
    w = max(1, r.get("word_count") or len(metin.split()))
    cov = r.get("sentence_length_cov")
    return (100 * (r.get("total_flags") or 0) / w + (r.get("mektedir_per_100_words") or 0) / 5
            + (r.get("repeated_ending_max_run") or 0) / 3 + (max(0.0, (r.get("cov_target") or 0.5) - cov) * 5 if cov is not None else 0))


def kalib_dil(dil: str) -> dict:
    """Bu dilin çalışma anı parametreleri: belge düzeyi kalibrasyon varsa o (pencere/cümle düzeyinde öğrenilmiş), yoksa paragraf düzeyi."""
    k = kalib_oku()
    b = (k.get("belge") or {}).get(dil)
    if b:
        return b
    return {"donusum": (k.get("donusum") or {}).get(dil, {}), "agirlik": (k.get("agirlik") or {}).get(dil, {}),
            "insan_skor": (k.get("insan_skor") or {}).get(dil, {})}


def donustur(plan: dict, ham: dict) -> dict:
    """Ham skor → AI olasılığı. Kalibrasyon (dil başına eşik/ölçek/yön) varsa o, yoksa yaklaşık değerler."""
    from ai_dedektor import esik_oku
    kal = kalib_dil(plan["dil"])["donusum"]
    vars_esik = {"binoculars": esik_oku()[0], "fastdetect": 2.0, "kalip": 3.0}
    out = {}
    for y, d in ham.items():
        k = kal.get(anahtar(y, plan))
        yon, olcek = VARS_DONUSUM[y]
        esik = vars_esik.get(y, 0.5)
        if k:
            yon, olcek, esik = k["yon"], k["olcek"], k["esik"]
        out[y] = {f: [_sigmoid(yon * (v - esik) / olcek) for v in vs] for f, vs in d.items()}
    return out


def puanla(plan: dict, metinler: dict[str, list[str]]) -> dict[str, dict[str, list[float]]]:
    return donustur(plan, ham_puanla(plan, metinler))


def birlestir(plan: dict, skor: dict) -> dict[str, list[float]]:
    kw = kalib_dil(plan["dil"])["agirlik"]
    w = {y: kw.get(anahtar(y, plan), AGIRLIK[plan["dil"]].get(y, 0.5)) for y in skor}
    dosyalar = next(iter(skor.values()), {})
    sonuc = {}
    for k, ps in dosyalar.items():
        sonuc[k] = []
        for i in range(len(ps)):
            pay = sum(w.get(y, 0.5) * skor[y][k][i] for y in skor)
            payda = sum(w.get(y, 0.5) for y in skor) or 1
            sonuc[k].append(pay / payda)
    return sonuc


def etiket(p: float, esik: float = 0.5) -> str:
    return ("yüksek olasılık AI" if p >= max(YUKSEK, esik) else ("muhtemelen AI" if p >= esik
            else ("belirsiz" if p >= 0.6 * esik else "insan")))


BIRLESIK_FPR = 0.05  # birleşik skor eşiği: insan setinde en fazla bu oranda yanlış alarm


def _yuzdelik_esik(neg: list[float], hedef: float) -> float:
    s = sorted(neg, reverse=True)
    return s[min(len(s) - 1, int(hedef * len(s)))] + 1e-6


def birlesik_esik(plan: dict) -> float | None:
    """Kalibrasyonda saklanan insan skorlarından, bu plandaki yöntem ve ağırlıklarla birleşik eşik."""
    kalib = kalib_oku()
    kd = kalib_dil(plan["dil"])
    hs, kw = kd["insan_skor"], kd["agirlik"]
    ks = {y: anahtar(y, plan) for y in plan["yontem"] if anahtar(y, plan) in hs}
    if not ks:
        return None
    w = {y: kw.get(k, AGIRLIK[plan["dil"]].get(y, 0.5)) for y, k in ks.items()}
    if sum(w.values()) <= 0:
        return None
    n = min(len(hs[k]) for k in ks.values())
    neg = [sum(w[y] * hs[k][i] for y, k in ks.items()) / sum(w.values()) for i in range(n)]
    return round(_yuzdelik_esik(neg, kalib.get("birlesik_fpr", BIRLESIK_FPR)), 4)


def turnitin_gosterim(yuzde: float) -> str:
    return "%0" if yuzde < 1 else ("%* (%20 altı; Turnitin sayı göstermez)" if yuzde < 20 else f"%{yuzde:.0f}")


# ---------- rapor ----------
KISALTMA = re.compile(r"(?:\b(?:ark|vb|vs|örn|bkz|Dr|Prof|Doç|Uzm|s|ss|No|Fig|Şek|Tab|et al|e\.g|i\.e|vol|pp|ed|Inc|St)|\b[A-ZÇĞİÖŞÜ])\.$")
PENCERE = {"hafif": 200, "varsayilan": 300}  # kelime; adım = yarım pencere
MIN_ISARET_KELIME = 40  # tek başına sıçrayan kısa bölüm işaretlenmez (kalibrasyon kural.min_kelime ile değişir)
# Dil başına pencere kuralı (gelistirici kısa parça deneyi, 23.12): İngilizcede cümle merkezli ~60 kelimelik "ince"
# pencere kısa AI parçalarını belirgin biçimde daha iyi yakalıyor; Türkçede kazanç yok → kaba (~300 kelime).
# 23.12 belge düzeyi kalibrasyonla yeniden ölçüldü: her iki dilde kaba (~300 kelime) pencere daha iyi
# (en: ince %72 → kaba %85 yakalama, yanlış alarm %0; tr: kaba %64 / %0). İnce pencere kuralı kaldırıldı.
OLCEK: dict[str, dict] = {}
INCE_KELIME = 60


def olcek_kurali(plan: dict) -> dict:
    kalib = kalib_oku()
    k = {"pencere": "kaba", "esik": 0.5, "min_kelime": (kalib.get("kural") or {}).get("min_kelime", MIN_ISARET_KELIME)}
    k.update(OLCEK.get(plan["dil"], {}))
    be = birlesik_esik(plan)
    if be is not None:
        k["esik"] = be
    k.update(((kalib.get("kural") or {}).get("olcek") or {}).get(plan["dil"], {}))
    if plan["yalniz_yuksek"]:  # hafif: hızlı kaba pencere, yalnız çok yüksekler
        k.update({"pencere": "kaba", "esik": YUKSEK})
    return k


def cumleler(par: str) -> list[str]:
    parca = re.split(r"(?<=[.!?…])\s+(?=[\"“(«]?[A-ZÇĞİÖŞÜ0-9])", par.strip())
    out: list[str] = []
    for c in parca:
        if out and KISALTMA.search(out[-1]):
            out[-1] += " " + c
        else:
            out.append(c)
    return [c for c in out if len(c.split()) >= 3]


def parcala(metinler: dict[str, list[str]], pencere: int) -> dict[str, dict]:
    """Paragraf sınırını kaldırır: cümleler → yarı yarıya örtüşen ~pencere kelimelik pencereler."""
    out = {}
    for k, ps in metinler.items():
        cl = [(pi, c) for pi, p in enumerate(ps) for c in cumleler(p)]
        uz = [len(c.split()) for _, c in cl]
        pencere_k = max(80, min(pencere, sum(uz) // 3))  # kısa belgede çözünürlük için küçük pencere
        bas, pen, kap = 0, [], []
        while bas < len(cl):
            son, top = bas, 0
            while son < len(cl) and (top < pencere_k or son == bas):
                top += uz[son]; son += 1
            pen.append(" ".join(c for _, c in cl[bas:son])); kap.append(list(range(bas, son)))
            if son >= len(cl):
                break
            yarim, t, ileri = top / 2, 0, bas
            while ileri < son - 1 and t < yarim:
                t += uz[ileri]; ileri += 1
            bas = max(ileri, bas + 1)
        out[k] = {"cumle": cl, "pencere": pen, "kapsam": kap}
    return out


def parcala_ince(metinler: dict[str, list[str]], wf: int = INCE_KELIME) -> dict[str, dict]:
    """Her cümle için kendisini merkeze alan ~wf kelimelik pencere (komşular dönüşümlü eklenir); puan yalnız merkeze yazılır."""
    out = {}
    for k, ps in metinler.items():
        cl = [(pi, c) for pi, p in enumerate(ps) for c in cumleler(p)]
        uz = [len(c.split()) for _, c in cl]
        pen = []
        for i in range(len(cl)):
            a = b = i
            top = uz[i]
            while top < wf and (a > 0 or b < len(cl) - 1):
                if b < len(cl) - 1:
                    b += 1; top += uz[b]
                if top < wf and a > 0:
                    a -= 1; top += uz[a]
            pen.append(" ".join(c for _, c in cl[a:b + 1]))
        out[k] = {"cumle": cl, "pencere": pen, "kapsam": [[i] for i in range(len(cl))]}
    return out


def parcala_kurala_gore(metinler: dict[str, list[str]], plan: dict) -> dict[str, dict]:
    if olcek_kurali(plan)["pencere"] == "ince":
        return parcala_ince(metinler)
    return parcala(metinler, PENCERE["hafif" if plan["yalniz_yuksek"] else "varsayilan"])


def cumle_skoru(P: dict, skor_p: dict) -> dict:
    """Pencere olasılıkları → cümle olasılığı (cümleyi içeren pencerelerin ortalaması)."""
    out = {}
    for y, d in skor_p.items():
        out[y] = {}
        for k, ps in d.items():
            top, say = [0.0] * len(P[k]["cumle"]), [0] * len(P[k]["cumle"])
            for v, kap in zip(ps, P[k]["kapsam"]):
                for ci in kap:
                    top[ci] += v; say[ci] += 1
            out[y][k] = [t / max(1, n) for t, n in zip(top, say)]
    return out


def isaretle(P: dict, bir: dict, esik: float, min_k: int | None = None) -> dict[str, list[bool]]:
    """Ardışık yüksek cümleler bölüm olur; min_k kelimenin altındaki tek başına bölümler işaretlenmez."""
    if min_k is None:
        kalib = kalib_oku()
        min_k = (kalib.get("kural") or {}).get("min_kelime", MIN_ISARET_KELIME)
    out = {}
    for k, ps in bir.items():
        isr = [v >= esik for v in ps]
        i = 0
        while i < len(isr):
            if isr[i]:
                j = i
                while j < len(isr) and isr[j]:
                    j += 1
                if sum(len(P[k]["cumle"][x][1].split()) for x in range(i, j)) < min_k:
                    for x in range(i, j):
                        isr[x] = False
                i = j
            else:
                i += 1
        out[k] = isr
    return out


def rapor(plan: dict, P: dict, skor: dict, bir: dict, girdi: list[str]) -> Path:
    kural = olcek_kurali(plan)
    esik = kural["esik"]
    isr = isaretle(P, bir, esik, kural["min_kelime"])
    W = sum(len(c.split()) for k in P for _, c in P[k]["cumle"]) or 1
    ai_k = sum(len(c.split()) for k in P for (_, c), x in zip(P[k]["cumle"], isr[k]) if x)
    yuzde = 100 * ai_k / W
    hw = plan["donanim"]
    npen = sum(len(P[k]["pencere"]) for k in P)
    s = ["# Yapay zekâ dili taraması", "",
         f"**Mod:** {plan['ad']} · **Dil:** {plan['dil']} · **Yöntemler:** {', '.join(skor)} · "
         f"**Binoculars:** {plan['bino'].split('/')[-1]} · {npen} pencere",
         f"**AI işaretli metin:** %{yuzde:.0f} ({ai_k}/{W} kelime) · **Turnitin gösterimiyle:** {turnitin_gosterim(yuzde)}", "",
         "> Puan cümle düzeyindedir: metin yarı yarıya örtüşen pencerelerle ölçülür; cümle puanı onu içeren pencerelerin ortalamasıdır."
         + (" Hafif mod: yalnız çok yüksek olasılıklar." if plan["yalniz_yuksek"] else ""),
         "> Yapay zekâ dedektörleri kesin değildir; tek başına kanıt değildir."
         + ("" if ozel_kalib_gecerli() else " Hazır kalibrasyon kullanıldı."), ""]
    if W < 300:
        s.append(f"> ⚠ Metin kısa ({W} kelime); sonuç güvenilir değil.\n")
    for k in P:
        cl = P[k]["cumle"]
        s += [f"## {k}", ""]
        if not any(isr[k]):
            s += ["İşaretli bölüm yok.", ""]
        for pi in sorted({pi for (pi, _), x in zip(cl, isr[k]) if x}):
            idx = [i for i, (q, _) in enumerate(cl) if q == pi]
            metin = " ".join((f"⟦{cl[i][1]}⟧" if isr[k][i] else cl[i][1]) for i in idx)
            ort = max(bir[k][i] for i in idx if isr[k][i])
            s += [f"**Paragraf {pi + 1}** (en yüksek {ort:.2f}, {etiket(ort, esik)}): {metin}", ""]
        if plan["rapor"] == "ayri":
            s += ["| Cümle | Birleşik | " + " | ".join(skor) + " | Başlangıç |", "|---|---|" + "---|" * len(skor) + "---|"]
            for i, (_, c) in enumerate(cl):
                s.append(f"| {i + 1} | {bir[k][i]:.2f} | " + " | ".join(f"{skor[y][k][i]:.2f}" for y in skor)
                         + f" | {c[:60].replace('|', '/')}… |")
            s.append("")
    if plan["rapor"] == "ayri":
        s += ["## Yöntem başına özet", "", "| Yöntem | AI işaretli % | Ortalama |", "|---|---|---|"]
        for y in skor:
            iy = isaretle(P, skor[y], 0.5)
            a = sum(len(c.split()) for k in P for (_, c), x in zip(P[k]["cumle"], iy[k]) if x)
            ort = sum(v for k in skor[y] for v in skor[y][k]) / max(1, sum(len(v) for v in skor[y].values()))
            s.append(f"| {y} | %{100 * a / W:.0f} | {ort:.2f} |")
        o = oner({k: [c for _, c in P[k]["cumle"]] for k in P}, hw)
        s += ["", "## Bu bilgisayar için öneri", "",
              f"{hw['cihaz'].upper()} · {hw['ram_gb']} GB RAM" + (f" · {hw['vram_gb']} GB ekran belleği" if hw["vram_gb"] else ""),
              f"Önerilen: Binoculars {o['bino'].split('/')[-1]} + {', '.join(o['yontem'])} (~{o['sure_dk']} dk)", ""]
        s += [f"- {n}" for n in o["neden"]]
    if plan.get("neden"):
        s += ["", "## Ayarın gerekçesi", ""] + [f"- {n}" for n in plan["neden"]]
    rd = rapor_dizini(girdi)
    f = rd / "ai-tarama.md"
    f.write_text("\n".join(s) + "\n", encoding="utf-8")
    (rd / "ai-tarama.json").write_text(json.dumps(
        {"plan": plan, "yuzde": round(yuzde, 1), "cumleler": {k: [c for _, c in P[k]["cumle"]] for k in P},
         "birlesik": bir, "isaretli": isr, "yontemler": skor}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"AI işaretli: %{yuzde:.0f} · Turnitin gösterimiyle {turnitin_gosterim(yuzde)}")
    return f


def metinleri_oku(girdi: list[str]) -> dict[str, list[str]]:
    out = {}
    for f in dosyalari_bul(girdi):
        ps = [p for p in paragraflar(markdown_temizle(dosya_oku(f)))
              if not p.lstrip().startswith(("|", "[", "Table", "Figure", "Tablo", "Şekil")) and len(p.split()) >= 3]
        if ps:
            out[Path(f).name] = ps
    return out


def kalibrasyon_seti() -> dict[str, dict[str, list]]:
    """{dil: {"metin": [...], "etiket": [0/1, ...]}} — insan: kalibrasyon/insan/<dil>.json; AI: kalibrasyon/ai/*.json."""
    set_: dict = {}
    for f in sorted((A / "kalibrasyon" / "insan").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for m in d.get("makaleler", []):
            for p in m["paragraflar"]:
                set_.setdefault(d["dil"], {"metin": [], "etiket": []})
                set_[d["dil"]]["metin"].append(p); set_[d["dil"]]["etiket"].append(0)
    for f in sorted((A / "kalibrasyon" / "ai").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for p in d.get("paragraflar", []):
            if p.get("tur", "ai").startswith("ai") and p.get("dil") in ("tr", "en"):
                set_.setdefault(p["dil"], {"metin": [], "etiket": []})
                set_[p["dil"]]["metin"].append(p["metin"]); set_[p["dil"]]["etiket"].append(1)
    return set_


def _auc(pos: list[float], neg: list[float]) -> float:
    if not pos or not neg:
        return 0.5
    return sum((p > n) + 0.5 * (p == n) for p in pos for n in neg) / (len(pos) * len(neg))


def uyarla(pos: list[float], neg: list[float], hedef_fpr: float = 0.05) -> dict:
    """Tek yöntem: yön, eşik (insanda ≤hedef_fpr yanlış alarm), ölçek, AUC, ağırlık."""
    yon = 1 if sum(pos) / len(pos) >= sum(neg) / len(neg) else -1
    auc = _auc([yon * a for a in pos], [yon * a for a in neg])
    sirali = sorted((yon * a for a in neg), reverse=True)
    esik = yon * sirali[min(len(sirali) - 1, int(hedef_fpr * len(sirali)))]
    med = lambda z: sorted(z)[len(z) // 2]
    return {"yon": yon, "esik": esik, "olcek": max(1e-3, abs(med(pos) - med(neg)) / 4), "auc": auc,
            "agirlik": max(0.0, (auc - 0.6) / 0.4) ** 2}


def capraz_test(ham: dict[str, list[float]], etiket: list[int], kat: int = 5, hedef: float = BIRLESIK_FPR) -> dict:
    """Katmanlı k-kat çapraz test: her katta eşik/ağırlık yalnız eğitim kısmından, başarı ayrılan kısımda ölçülür."""
    pos_i = [i for i, e in enumerate(etiket) if e]
    neg_i = [i for i, e in enumerate(etiket) if not e]
    kat = max(2, min(kat, len(pos_i), len(neg_i)))
    tp = fp = n1 = n0 = 0
    for f in range(kat):
        test = set(pos_i[f::kat] + neg_i[f::kat])
        egit = [i for i in range(len(etiket)) if i not in test]
        par = {}
        for y, x in ham.items():
            u = uyarla([x[i] for i in egit if etiket[i]], [x[i] for i in egit if not etiket[i]])
            if u["agirlik"] > 0:
                par[y] = u
        if not par:
            continue
        bs = lambda i: sum(u["agirlik"] * _sigmoid(u["yon"] * (ham[y][i] - u["esik"]) / u["olcek"]) for y, u in par.items()) \
            / sum(u["agirlik"] for u in par.values())
        esik = _yuzdelik_esik([bs(i) for i in egit if not etiket[i]], hedef)
        for i in test:
            tah = bs(i) >= esik
            if etiket[i]:
                n1 += 1; tp += tah
            else:
                n0 += 1; fp += tah
    return {"kat": kat, "ai_yakalama": round(tp / max(1, n1), 3), "yanlis_alarm": round(fp / max(1, n0), 3),
            "dogruluk": round((tp + n0 - fp) / max(1, n1 + n0), 3), "ai": n1, "insan": n0}


def makine_izi() -> str:
    """Bu bilgisayarın kısa parmak izi (ad + sistem + işlemci + hızlandırıcı; geri çevrilemez özet)."""
    import hashlib
    import platform
    return hashlib.sha1(f"{platform.node()}|{platform.system()}|{platform.machine()}|{donanim()['cihaz']}".encode()).hexdigest()[:12]


def set_izi() -> str:
    """Kalibrasyon setinin özeti: set değişince (ör. yeni AI örnekleri) kalibrasyon yenilenir."""
    import hashlib
    h = hashlib.sha1()
    for f in sorted([*(A / "kalibrasyon" / "insan").glob("*.json"), *(A / "kalibrasyon" / "ai").glob("*.json")]):
        h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()[:12]


def kalibrasyon_durumu(plan: dict) -> str | None:
    """Kalibrasyon gerekiyorsa nedeni, gerekmiyorsa None."""
    if not (A / "kalibrasyon" / "insan" / f"{plan['dil']}.json").exists():
        return None  # bu dil için kalibrasyon seti yok → varsayılan eşikler
    k = kalib_oku()
    if not k:
        return "kalibrasyon bulunamadı"
    var = (k.get("donusum") or {}).get(plan["dil"], {})
    eksik = [y for y in plan["yontem"] if anahtar(y, plan) not in var and not (y == "kalip" and plan["dil"] != "tr")]
    if eksik:
        return f"{plan['dil']} için kalibre edilmemiş yöntem: {', '.join(eksik)}"
    return None


def belge_seti(dil: str) -> tuple[dict[str, list[str]], dict[str, int]]:
    """Belge düzeyi kalibrasyon için yalnız kalibrasyon paragraflarından belgeler: insan (2 makale) ve AI (5 paragraf)."""
    doc, et = {}, {}
    f = A / "kalibrasyon" / "insan" / f"{dil}.json"
    ins = json.loads(f.read_text())["makaleler"] if f.exists() else []
    for i in range(0, len(ins) - 1, 2):
        doc[f"h{i}"] = [p if isinstance(p, str) else p["metin"] for m in ins[i:i + 2] for p in m["paragraflar"]]; et[f"h{i}"] = 0
    for g in sorted((A / "kalibrasyon" / "ai").glob("*.json")):
        ps = [p["metin"] for p in json.loads(g.read_text())["paragraflar"] if p.get("dil") == dil and p.get("tur", "ai").startswith("ai")]
        for j in range(0, len(ps), 5):
            doc[f"a{g.stem}{j}"] = ps[j:j + 5]; et[f"a{g.stem}{j}"] = 1
    return doc, et


def kalibre_belge(dil: str, bino: str, hedef_fpr: float, sinif: bool = True) -> dict | None:
    """Belge düzeyi: çalışma anındaki pencereyle parçalanmış belgelerde cümle skorundan dönüşüm, ağırlık ve insan skorları."""
    doc, et = belge_seti(dil)
    if sum(et.values()) < 5 or len(et) - sum(et.values()) < 5:
        return None
    plan = {"dil": dil, "bino": bino, "yontem": ["binoculars", "fastdetect"] + ([*HF] + (["kalip"] if dil == "tr" else []) if sinif else []),
            "yalniz_yuksek": False}
    P = parcala_kurala_gore(doc, plan)
    ham = ham_puanla(plan, {k: v["pencere"] for k, v in P.items()})
    sk = cumle_skoru(P, ham)
    out = {"donusum": {}, "agirlik": {}, "insan_skor": {}, "auc": {}, "pencere": olcek_kurali(plan)["pencere"],
           "belge": {"insan": len(et) - sum(et.values()), "ai": sum(et.values())}}
    for y, d in sk.items():
        pos = [v for k in P if et[k] for v in d[k]]
        neg = [v for k in P if not et[k] for v in d[k]]
        u = uyarla(pos, neg, hedef_fpr)
        k = anahtar(y, plan)
        out["donusum"][k] = {"esik": round(u["esik"], 4), "olcek": round(u["olcek"], 4), "yon": u["yon"]}
        out["agirlik"][k] = round(u["agirlik"], 3)
        out["auc"][k] = round(u["auc"], 3)
        out["insan_skor"][k] = [round(_sigmoid(u["yon"] * (a - u["esik"]) / u["olcek"]), 4) for a in neg]
        print(f"[{dil}] belge düzeyi {k:<28} cümle AUC {u['auc']:.2f} · ağırlık {out['agirlik'][k]}")
    return out


def kalibre(hedef_fpr: float = 0.05, diller: list[str] | None = None, yontem: list[str] | None = None,
            modeller: list[str] | None = None) -> None:
    """Etiketli setle her dil × yöntem(@model) için eşik (insanda en fazla %5 yanlış alarm), ölçek, yön, AUC ve ağırlık."""
    import datetime
    st = kalibrasyon_seti()
    hw = donanim()
    sonuc = {"surum": 1, "set": {}, "donusum": {}, "agirlik": {}, "auc": {}, "kural": {"min_kelime": MIN_ISARET_KELIME}}
    eski = json.loads(KALIB.read_text()) if KALIB.exists() else {}
    if (diller or yontem) and eski.get("makine") == makine_izi() and eski.get("set_izi") == set_izi():
        sonuc.update(eski)  # aynı bilgisayar ve set: yalnız yeniden hesaplanan anahtarlar değişir
    sonuc.update({"tarih": datetime.date.today().isoformat(), "cihaz": hw["cihaz"], "hedef_fpr": hedef_fpr,
                  "birlesik_fpr": BIRLESIK_FPR,
                  "makine": makine_izi(), "set_izi": set_izi()})
    modeller = modeller or [m for m in (BUYUK, KUCUK) if indirildi(m) and indirildi(m + "-Instruct")] or [KUCUK]
    for dil, d in st.items():
        if diller and dil not in diller:
            continue
        n1, n0 = sum(d["etiket"]), len(d["etiket"]) - sum(d["etiket"])
        sonuc["set"][dil] = {"insan": n0, "ai": n1}
        if n1 < 10 or n0 < 10:
            print(f"[{dil}] atlandı: en az 10 insan + 10 AI paragrafı gerekir (insan {n0}, AI {n1})")
            continue
        for i, bino in enumerate(modeller):
            tum = ["binoculars", "fastdetect"] + (list(HF) + ["kalip"] if i == 0 else [])
            plan = {"dil": dil, "bino": bino, "yontem": [y for y in tum if not yontem or y in yontem]}
            if not plan["yontem"]:
                continue
            ham = ham_puanla(plan, {"set": d["metin"]})
            for y, v in ham.items():
                x = v["set"]
                pos = [a for a, e in zip(x, d["etiket"]) if e]
                neg = [a for a, e in zip(x, d["etiket"]) if not e]
                u = uyarla(pos, neg, hedef_fpr)
                yon, esik, auc = u["yon"], u["esik"], u["auc"]
                k = anahtar(y, plan)
                sonuc["donusum"].setdefault(dil, {})[k] = {"esik": round(esik, 4), "olcek": round(u["olcek"], 4), "yon": yon}
                sonuc["auc"].setdefault(dil, {})[k] = round(auc, 3)
                sonuc["agirlik"].setdefault(dil, {})[k] = round(u["agirlik"], 3)
                sonuc.setdefault("insan_skor", {}).setdefault(dil, {})[k] = [round(_sigmoid(yon * (a - esik) / u["olcek"]), 4) for a in neg]
                tpr = sum(yon * a > yon * esik for a in pos) / len(pos)
                print(f"[{dil}] {k:<28} AUC {auc:.2f} · yakalama %{100 * tpr:.0f} (yanlış alarm ≤%{100 * hedef_fpr:.0f}) · ağırlık {sonuc['agirlik'][dil][k]}")
            if i == 0:  # birleşik skorun ayrılmış veride başarısı (hibrit benzeri: ağırlığı >0 tüm yöntemler)
                ct = capraz_test({y: v["set"] for y, v in ham.items()}, d["etiket"])
                sonuc.setdefault("capraz_test", {})[dil] = ct
                print(f"[{dil}] ÇAPRAZ TEST ({ct['kat']} kat, ayrılmış veri): AI yakalama %{100 * ct['ai_yakalama']:.0f} · "
                      f"insana yanlış alarm %{100 * ct['yanlis_alarm']:.0f} · doğruluk %{100 * ct['dogruluk']:.0f}")
        b = None
        for j, bino in enumerate(modeller):  # her Qwen boyu için ayrı anahtar (tam / orta profil)
            bj = kalibre_belge(dil, bino, hedef_fpr, sinif=(j == 0))
            if bj and b:
                for alan in ("donusum", "agirlik", "insan_skor", "auc"):
                    b[alan].update(bj[alan])
            elif bj:
                b = bj
        if b:
            sonuc.setdefault("belge", {})[dil] = b
    KALIB.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Kalibrasyon: {KALIB}")


def turnitin_ekle(rapor_pdf: str, ad: str | None = None, etiket: str = "bilinmiyor") -> Path:
    """B8: kullanıcının Turnitin yapay zekâ raporunu kimliksizleştirip kalibrasyon/turnitin/ai/ altına ekler
    (Turnitin uyum ölçümü için; gerçek etiket değildir, kalibrasyon setine karışmaz)."""
    import datetime
    import re as _re
    from turnitin_rapor import oku
    r = oku(rapor_pdf)
    if r.get("tur") != "ai":
        sys.exit("Bu bir Turnitin yapay zekâ raporu değil (benzerlik raporu olabilir).")
    maske = [(_re.compile(r"\b[1-9]\d{10}\b"), "[TC]"), (_re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[E-POSTA]"),
             (_re.compile(r"(?:\+?90[\s-]?)?0?5\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}"), "[TELEFON]")]
    def temiz(t: str) -> str:
        for rx, yer in maske:
            t = rx.sub(yer, t)
        return t
    ps = [p for p in r["paragraflar"] if p["kelime"] >= 5]
    dil = dil_bul(" ".join(p["metin"] for p in ps))
    ad = ad or f"kullanici-{datetime.date.today().isoformat()}-{len(list((A / 'kalibrasyon' / 'turnitin' / 'ai').glob('kullanici-*.json'))) + 1}"
    out = {"surum": 1, "kaynak": "turnitin-ai-raporu", "ad": ad, "dil": dil, "turnitin_genel_yuzde": r.get("genel_yuzde"),
           "turnitin_yuzde_gizli": r.get("yuzde_gizli", False), "kelime": r.get("kelime"), "gercek_etiket": etiket,
           "not": "Kullanıcının kendi Turnitin raporundan; kişisel bilgiler maskelendi, ad/kurum içermemesi kullanıcıya sorulur.",
           "paragraflar": [{"metin": temiz(p["metin"]), "kelime": p["kelime"], "turnitin_ai": p["vurgulu"] > 0,
                            "turnitin_vurgulu_kelime": p["vurgulu"]} for p in ps]}
    hedef = A / "kalibrasyon" / "turnitin" / "ai" / f"{ad}.json"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Eklendi: {hedef.name} · {len(ps)} paragraf · Turnitin %{r.get('genel_yuzde') if r.get('genel_yuzde') is not None else '*'} · "
          f"etiket: {etiket}. Metinde ad/kurum kalmadığını kontrol edin.")
    return hedef


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("girdi", nargs="*")
    ap.add_argument("--dil", nargs="*", help="--kalibre ile: yalnız bu diller (tr en)")
    ap.add_argument("--kalibre", action="store_true", help="isteğe bağlı: bu bilgisayara özel kalibrasyon (ÇOK uzun sürer: saatler, sıradan dizüstünde bir gün)")
    ap.add_argument("--mod", default="hibrit", choices=["hibrit", "hafif", "detay", "onerilen"])
    ap.add_argument("--oner", action="store_true", help="yalnız öneriyi yaz (model yüklemez)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--kalibrasyonsuz", action="store_true", help="otomatik kalibrasyonu atla (varsayılan eşikler)")
    ap.add_argument("--turnitin-ekle", metavar="RAPOR.pdf", help="Turnitin yapay zekâ raporunu kimliksizleştirip Turnitin uyum setine ekle")
    ap.add_argument("--kurulum-oner", action="store_true", help="kurulumdan önce: bu bilgisayara uygun profil (tam/orta/hafif)")
    ap.add_argument("--profil-indir", choices=list(PROFIL), help="profilin modellerini önceden indir")
    ap.add_argument("--etiket", default="bilinmiyor", choices=["insan", "ai", "karisik", "bilinmiyor"], help="--turnitin-ekle ile: metnin gerçek kaynağı")
    a = ap.parse_args()
    if a.turnitin_ekle:
        turnitin_ekle(a.turnitin_ekle, etiket=a.etiket)
        return
    if a.kurulum_oner:
        o = kurulum_onerisi()
        if a.json:
            return print(json.dumps({k: v for k, v in o.items() if k != "donanim"}, ensure_ascii=False))
        print(f"Önerilen yapay zekâ taraması profili: {o['profil']} ({o['neden']}) · indirme ~{o['indirme_gb']} GB · "
              f"başarı (yakalama / insana yanlış alarm): Türkçe {o['basari']['tr']}, İngilizce {o['basari']['en']}")
        print("Profiller: " + " · ".join(k + ": " + (f"≥{v['ram_gb']} GB" if v["ram_gb"] else "8 GB altı") + f" bellek, ~{v['indirme_gb']} GB indirme" for k, v in PROFIL.items()))
        return
    if a.profil_indir:
        return profil_indir(a.profil_indir)
    if a.kalibre:
        print(OZEL_KALIB_UYARI)
        return kalibre(diller=a.dil)
    if not a.girdi:
        ap.error("dosya gerekli")
    metinler = metinleri_oku(a.girdi)
    if not metinler:
        sys.exit("Değerlendirilecek metin yok.")
    if a.oner:
        o = oner(metinler)
        if a.json:
            print(json.dumps(o, ensure_ascii=False, indent=1))
            return
        hw = o["donanim"]
        print(f"Bilgisayar: {hw['cihaz'].upper()}, {hw['ram_gb']} GB RAM" + (f", {hw['vram_gb']} GB ekran belleği" if hw["vram_gb"] else "")
              + f" · Belge: {o['dil']}, {o['kelime']} kelime, ~{o['paragraf']} pencere")
        print(f"Önerilen ayar: Binoculars {o['bino'].split('/')[-1]} + {', '.join(o['yontem'])}"
              + (" · yalnız çok yüksekler" if o["yalniz_yuksek"] else "") + f" · tahmini ~{o['sure_dk']} dk")
        for n in o["neden"]:
            print(f"  - {n}")
        print("Seçenekler: onerilen | hibrit (varsayılan, tek rapor) | hafif (ağır model yok, yalnız çok yüksekler) | detay (5 yöntem, ayrı raporlar)")
        return
    plan = mod_plani(a.mod, metinler)
    neden = None if a.kalibrasyonsuz else kalibrasyon_durumu(plan)
    if neden:  # B7: ilk taramada / başka bilgisayarda / set değişince kendiliğinden, yalnız bu dil ve bu moddaki yöntemler
        print(f"Bir kerelik ayar: {neden}. Bu bilgisayara göre kalibre ediliyor ({plan['dil']}, "
              f"{', '.join(plan['yontem'])}; uzun sürebilir, sonraki taramalarda tekrarlanmaz)…")
        try:
            kalibre(diller=[plan["dil"]], yontem=plan["yontem"], modeller=[plan["bino"]])
        except (OSError, ValueError) as h:
            print(f"  kalibrasyon yapılamadı ({type(h).__name__}); varsayılan eşiklerle devam ediliyor")
        plan = mod_plani(a.mod, metinler)  # ağırlığı 0 çıkan yöntem artık plandan düşer
    P = parcala_kurala_gore(metinler, plan)
    t = time.time()
    try:
        skor = cumle_skoru(P, puanla(plan, {k: v["pencere"] for k, v in P.items()}))
    except (OSError, ValueError) as h:
        sys.exit("✗ Yapay zekâ dili modeli yüklenemedi (internet yok ya da model inmedi). "
                 f"Yalnız Türkçe kalıp denetimi: ortaklar/araclar/kontrol <dosya> --hizli ({type(h).__name__})")
    if not skor:
        sys.exit("✗ Hiçbir yöntem çalışmadı.")
    f = rapor(plan, P, skor, birlestir(plan, skor), a.girdi)
    print(f"Rapor: {f} ({time.time() - t:.0f} sn)")


if __name__ == "__main__":
    main()

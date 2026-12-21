"""Yerel AI metin dedektörü — Binoculars yöntemi (Hans ve ark., 2024).

Aynı tokenizer'ı paylaşan bir temel model (gözlemci) ve onun instruct sürümü
(icracı) ile skor = perplexity / çapraz-perplexity hesaplanır. Düşük skor =
makine üretimi olasılığı yüksek. Metin bilgisayardan çıkmaz.

Kullanım:
  uv run ortaklar/araclar/ai_dedektor.py calismalar/<alan>/ortak/bolumler/
  uv run ortaklar/araclar/ai_dedektor.py makale.docx --model Qwen/Qwen2.5-0.5B
  uv run ortaklar/araclar/ai_dedektor.py --kalibre      # kalibrasyon/insan ve kalibrasyon/ai ile eşik bul
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, str(Path(__file__).parent))
from metin import dosya_oku, dosyalari_bul, markdown_temizle, paragraflar  # noqa: E402

KOK = Path(__file__).resolve().parent
KALIB_DOSYA = KOK / "kalibrasyon" / "esik.json"
VARSAYILAN_ESIK = 0.90  # kalibrasyon yapılmadıysa kaba değer (Falcon çifti için yayımlanan ~0.90)


def cihaz() -> str:
    if torch.backends.mps.is_available():
        return "mps"
    return "cuda" if torch.cuda.is_available() else "cpu"


def az_ram() -> bool:
    """12 GB'tan az RAM: işlemcide yarım hassasiyet (bf16) — RAM ~5,5 → ~2,7 GB, puan farkı binde 1–2, ~1,5× yavaş."""
    try:
        import psutil
        return psutil.virtual_memory().total < 12e9
    except Exception:
        return True


class Binoculars:
    DILIM = 64  # sözcük dağarcığı (~150 bin) olasılıkları 64 konumluk dilimlerle: bellek sabit, sonuç aynı

    def __init__(self, gozlemci: str, icraci: str, max_token: int = 512):
        self.dev = cihaz()
        dt = torch.float16 if self.dev != "cpu" else (torch.bfloat16 if az_ram() else torch.float32)
        self.tok = AutoTokenizer.from_pretrained(gozlemci)
        if self.tok.pad_token is None:
            self.tok.pad_token = self.tok.eos_token
        yukle = lambda m: AutoModelForCausalLM.from_pretrained(m, torch_dtype=dt, low_cpu_mem_usage=True).to(self.dev).eval()
        self.obs, self.perf = yukle(gozlemci), yukle(icraci)
        self.max_token = max_token

    @torch.inference_mode()
    def skor(self, metin: str) -> float:
        enc = self.tok(metin, return_tensors="pt", truncation=True, max_length=self.max_token).to(self.dev)
        # tam logit tablosu (konum × ~150 bin) yerine gizli durumlar; logitler dilim dilim üretilir
        ho = self.obs.model(**enc).last_hidden_state[0, :-1]
        hp = self.perf.model(**enc).last_hidden_state[0, :-1]
        hedef = enc["input_ids"][0, 1:]
        ppl, x_ppl = 0.0, 0.0
        for i in range(0, hedef.shape[0], self.DILIM):
            lp = torch.log_softmax(self.perf.lm_head(hp[i:i + self.DILIM]).float(), -1)
            # log perplexity (icracı modele göre)
            ppl += -lp.gather(1, hedef[i:i + self.DILIM, None]).sum()
            # çapraz perplexity: gözlemci dağılımı ile icracı log-olasılıkları
            x_ppl += -(torch.softmax(self.obs.lm_head(ho[i:i + self.DILIM]).float(), -1) * lp).sum()
        return (ppl / x_ppl).item()


def esik_oku() -> tuple[float, bool]:
    if KALIB_DOSYA.exists():
        return json.loads(KALIB_DOSYA.read_text())["esik"], True
    return VARSAYILAN_ESIK, False


def etiket(s: float, esik: float) -> str:
    if s < esik - 0.05:
        return "AI olasılığı YÜKSEK"
    if s < esik:
        return "AI olasılığı orta"
    if s < esik + 0.05:
        return "belirsiz / insan olabilir"
    return "insan yazımı olası"


def kalibre(bino: Binoculars) -> None:
    gruplar = {}
    for ad in ("insan", "ai"):
        skorlar = []
        for f in dosyalari_bul([str(KOK / "kalibrasyon" / ad)]):
            skorlar += [bino.skor(p) for p in paragraflar(markdown_temizle(dosya_oku(f)))]
        gruplar[ad] = skorlar
        print(f"{ad}: {len(skorlar)} paragraf")
    if not gruplar["insan"] or not gruplar["ai"]:
        sys.exit("kalibrasyon/insan ve kalibrasyon/ai klasörlerine örnek metin koyun.")
    adaylar = sorted(gruplar["insan"] + gruplar["ai"])
    en_iyi = max(
        adaylar,
        key=lambda t: sum(s < t for s in gruplar["ai"]) + sum(s >= t for s in gruplar["insan"]),
    )
    dogru = sum(s < en_iyi for s in gruplar["ai"]) + sum(s >= en_iyi for s in gruplar["insan"])
    KALIB_DOSYA.write_text(json.dumps({"esik": en_iyi, "dogruluk": dogru / len(adaylar)}, indent=2))
    print(f"Eşik: {en_iyi:.4f}  (kalibrasyon doğruluğu %{100 * dogru / len(adaylar):.0f}) → {KALIB_DOSYA}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Yerel AI metin dedektörü (Binoculars)")
    ap.add_argument("girdi", nargs="+", help="dosya/klasör (md, txt, docx, pdf)")
    ap.add_argument("--model", default="Qwen/Qwen2.5-0.5B", help="gözlemci (temel) model; daha isabetli: Qwen/Qwen2.5-1.5B")
    ap.add_argument("--icraci", default=None, help="icracı model (varsayılan: <model>-Instruct)")
    ap.add_argument("--kalibre", action="store_true", help="kalibrasyon klasörleriyle eşik hesapla")
    a = ap.parse_args()

    try:
        bino = Binoculars(a.model, a.icraci or f"{a.model}-Instruct")
    except (OSError, ValueError) as h:
        sys.exit("✗ Yapay zekâ dili modeli yüklenemedi (internet bağlantısı yok ya da model indirilemedi). "
                 f"Yalnız Türkçe kalıp denetimi için: ortaklar/araclar/kontrol <dosya> --hizli\n  ({type(h).__name__})")
    if a.kalibre:
        return kalibre(bino)

    esik, kalibreli = esik_oku()
    if not kalibreli:
        print(f"⚠ Kalibrasyon yok, kaba eşik {esik} kullanılıyor. Güvenilir sonuç için --kalibre çalıştırın.\n")

    satirlar = ["# AI Dedektörü Raporu", "", f"Model: {a.model} | Eşik: {esik:.3f}", ""]
    tum = []
    for f in dosyalari_bul(a.girdi):
        ps = paragraflar(markdown_temizle(dosya_oku(f)))
        if not ps:
            continue
        print(f"== {f}")
        satirlar += [f"## {f}", "", "| # | Skor | Değerlendirme | Başlangıç |", "|---|---|---|---|"]
        for i, p in enumerate(ps, 1):
            s = bino.skor(p)
            tum.append((s, len(p.split())))
            print(f"  [{i}] {s:.3f}  {etiket(s, esik):<26} {p[:60]}…")
            satirlar.append(f"| {i} | {s:.3f} | {etiket(s, esik)} | {p[:70].replace('|', '/')}… |")
        satirlar.append("")
    if not tum:
        sys.exit("Değerlendirilecek paragraf bulunamadı (en az 15 kelimelik paragraflar).")
    ort = sum(s * n for s, n in tum) / sum(n for _, n in tum)
    ai_oran = sum(n for s, n in tum if s < esik) / sum(n for _, n in tum)
    ozet = f"Genel skor: {ort:.3f} → {etiket(ort, esik)} | AI işaretli metin oranı: %{100 * ai_oran:.0f}"
    print("\n" + ozet)
    satirlar[4:4] = [f"**{ozet}**", "", "> Not: AI dedektörleri kesin değildir; tek başına kanıt olarak kullanılmamalı.", ""]
    from yollar import rapor_dizini
    rapor = rapor_dizini(a.girdi) / "ai-dedektor.md"
    rapor.write_text("\n".join(satirlar), encoding="utf-8")
    print(f"Rapor: {rapor}")


if __name__ == "__main__":
    main()

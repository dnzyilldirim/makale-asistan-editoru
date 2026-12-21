"""Çoklu AI metin dedektörü: aynı metni birkaç bağımsız yöntemle ölçer.

Yöntemler (hepsi yerel; metin bilgisayardan çıkmaz):
  binoculars   — Hans ve ark. 2024, sıfır-atış (Qwen2.5 temel + instruct)
  fastdetect   — Fast-DetectGPT analitik ölçütü, Bao ve ark. 2024 (aynı Qwen çifti)
  desklib      — desklib/ai-text-detector-v1.01 (DeBERTa-v3-large, RAID'de üst sıralarda)
  fakespot     — fakespot-ai/roberta-base-ai-text-detection-v1
  e5lora       — MayZhou/e5-small-lora-ai-generated-detector (varsayılanda KAPALI: 12.12.2026
                 kalibrasyonunda 2009 ve 2015 insan makalelerine %100 AI verdi; --yontem e5lora ile açılır)
  chatgptrob   — Hello-SimpleAI/chatgpt-detector-roberta (eski, ChatGPT-3.5 dönemi)

Kullanım:
  uv run ortaklar/araclar/ai_coklu.py tez/tez-giris-yontem.md
  uv run ortaklar/araclar/ai_coklu.py a.md b.md --kontrol-insan insan.txt --kontrol-ai ai.md
Kontrol dosyaları verilirse her dedektörün insan ve AI metnini ayırıp ayıramadığı da raporlanır.
ortaklar/araclar/kalibrasyon/insan/ içindeki dosyalar (ChatGPT öncesi insan yazısı makaleler) her çalıştırmada
"İNSAN:" sütunları olarak eklenir; atlamak için --kalibrasyonsuz.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch
import torch.nn as nn
from transformers import (AutoConfig, AutoModel, AutoModelForSequenceClassification,
                          AutoTokenizer, PreTrainedModel)

sys.path.insert(0, str(Path(__file__).parent))
from ai_dedektor import Binoculars, cihaz, esik_oku  # noqa: E402
from metin import dosya_oku, markdown_temizle, paragraflar  # noqa: E402

from yollar import KOK, rapor_dizini
KALIB_INSAN = Path(__file__).resolve().parent / "kalibrasyon" / "insan"
MIN_KELIME = 40  # kısa paragraflar (başlık, tablo satırı) tüm dedektörlerde gürültülü
FASTDETECT_ESIK = 2.0  # analitik ölçüt; üstü AI. Kalibre edilmemiş kaba değer


class FastDetect:
    """Fast-DetectGPT analitik ölçütü: referans model örnekleme, puanlama modeli olasılık."""

    def __init__(self, bino: Binoculars):
        self.b = bino

    @torch.inference_mode()
    def skor(self, metin: str) -> float:
        b = self.b
        enc = b.tok(metin, return_tensors="pt", truncation=True, max_length=b.max_token).to(b.dev)
        ls = torch.log_softmax(b.obs(**enc).logits[:, :-1].float(), -1)   # puanlama: temel
        pr = torch.softmax(b.perf(**enc).logits[:, :-1].float(), -1)      # referans: instruct
        hedef = enc["input_ids"][:, 1:]
        ll = ls.gather(-1, hedef.unsqueeze(-1)).squeeze(-1)
        mu = (pr * ls).sum(-1)
        var = (pr * ls.square()).sum(-1) - mu.square()
        return ((ll.sum() - mu.sum()) / var.sum().clamp_min(1e-6).sqrt()).item()


class _Desklib(PreTrainedModel):
    config_class = AutoConfig

    def __init__(self, config):
        super().__init__(config)
        self.model = AutoModel.from_config(config)
        self.classifier = nn.Linear(config.hidden_size, 1)
        self.post_init()

    def forward(self, input_ids, attention_mask):
        h = self.model(input_ids, attention_mask=attention_mask)[0]
        m = attention_mask.unsqueeze(-1).float()
        return self.classifier((h * m).sum(1) / m.sum(1).clamp_min(1e-9))


class Siniflandirici:
    AI_ETIKET = ("ai", "fake", "machine", "generated", "chatgpt", "llm")

    def __init__(self, ad: str, max_len: int = 512):
        self.dev = cihaz()
        self.tok = AutoTokenizer.from_pretrained(ad)
        self.max_len = max_len
        if ad.startswith("desklib/"):
            self.m, self.ai_idx = _Desklib.from_pretrained(ad), None
        else:
            self.m = AutoModelForSequenceClassification.from_pretrained(ad)
            etiketler = {i: str(e).lower() for i, e in self.m.config.id2label.items()}
            bul = [i for i, e in etiketler.items() if any(k in e for k in self.AI_ETIKET)]
            self.ai_idx = bul[0] if bul else max(etiketler)  # LABEL_1 = AI varsayımı
            self.etiketler = etiketler
        self.m.to(self.dev).eval()

    @torch.inference_mode()
    def skor(self, metin: str) -> float:
        enc = self.tok(metin, return_tensors="pt", truncation=True, max_length=self.max_len).to(self.dev)
        enc.pop("token_type_ids", None) if self.ai_idx is None else None
        out = self.m(**enc)
        if self.ai_idx is None:
            return torch.sigmoid(out.squeeze()).item()
        return torch.softmax(out.logits.float(), -1)[0, self.ai_idx].item()


def paragraf_listesi(yol: str) -> list[str]:
    return [p for p in paragraflar(markdown_temizle(dosya_oku(Path(yol))))
            if len(p.split()) >= MIN_KELIME and not p.lstrip().startswith(("|", "[", "Table", "Figure"))]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("girdi", nargs="+")
    ap.add_argument("--kontrol-insan", help="kesin insan yazımı metin")
    ap.add_argument("--kontrol-ai", help="kesin AI yazımı metin")
    ap.add_argument("--model", default="Qwen/Qwen2.5-1.5B")
    ap.add_argument("--yontem", nargs="*",
                    default=["binoculars", "fastdetect", "desklib", "fakespot", "chatgptrob"])
    ap.add_argument("--kalibrasyonsuz", action="store_true",
                    help="kalibrasyon/insan karşılaştırma sütunlarını ekleme")
    a = ap.parse_args()

    dosyalar = {Path(f).name: f for f in a.girdi}
    if a.kontrol_insan:
        dosyalar["KONTROL-insan"] = a.kontrol_insan
    if a.kontrol_ai:
        dosyalar["KONTROL-ai"] = a.kontrol_ai
    if not a.kalibrasyonsuz and KALIB_INSAN.is_dir():
        for f in sorted(KALIB_INSAN.iterdir()):
            if f.suffix.lower() in {".md", ".txt", ".docx", ".pdf"}:
                dosyalar[f"İNSAN:{f.stem}"] = str(f)
    metinler = {k: paragraf_listesi(v) for k, v in dosyalar.items()}
    for k, ps in metinler.items():
        print(f"{k}: {len(ps)} paragraf, {sum(len(p.split()) for p in ps)} kelime")

    bino = None
    if {"binoculars", "fastdetect"} & set(a.yontem):
        bino = Binoculars(a.model, a.model + "-Instruct")
    esik_b, _ = esik_oku()
    HF = {"desklib": "desklib/ai-text-detector-v1.01",
          "fakespot": "fakespot-ai/roberta-base-ai-text-detection-v1",
          "e5lora": "MayZhou/e5-small-lora-ai-generated-detector",
          "chatgptrob": "Hello-SimpleAI/chatgpt-detector-roberta"}

    sonuc: dict = {}
    for y in a.yontem:
        if y == "binoculars":
            fn, ai_mi = bino.skor, (lambda s: s < esik_b)
        elif y == "fastdetect":
            fn, ai_mi = FastDetect(bino).skor, (lambda s: s > FASTDETECT_ESIK)
        else:
            try:
                fn, ai_mi = Siniflandirici(HF[y]).skor, (lambda s: s >= 0.5)
            except Exception as e:  # model inmemiş vb.
                print(f"[{y}] atlandı: {e}")
                continue
        sonuc[y] = {}
        for k, ps in metinler.items():
            skorlar = [fn(p) for p in ps]
            W = sum(len(p.split()) for p in ps) or 1
            oran = sum(len(p.split()) for p, s in zip(ps, skorlar) if ai_mi(s)) / W
            sonuc[y][k] = {"ai_orani": round(100 * oran, 1),
                           "ort_skor": round(sum(skorlar) / max(len(skorlar), 1), 3),
                           "paragraf": [round(s, 3) for s in skorlar]}
        print(f"[{y}] " + " | ".join(f"{k}: %{v['ai_orani']}" for k, v in sonuc[y].items()))

    # tablo
    kolon = list(metinler)
    insan_k = [k for k in kolon if k.startswith("İNSAN:")]
    satir = ["| Dedektör | " + " | ".join(kolon) + (" | İnsan kontrol maks." if insan_k else "")
             + " | İnsan/AI ayırıyor mu? |",
             "|---|" + "---|" * (len(kolon) + 1 + bool(insan_k))]
    for y, d in sonuc.items():
        ayir = "—"
        if "KONTROL-insan" in d and "KONTROL-ai" in d:
            fark = d["KONTROL-ai"]["ai_orani"] - d["KONTROL-insan"]["ai_orani"]
            ayir = "evet" if fark >= 30 else ("zayıf" if fark >= 10 else "hayır")
        maks = (f" | %{max(d[k]['ai_orani'] for k in insan_k)}" if insan_k else "")
        satir.append(f"| {y} | " + " | ".join(f"%{d[k]['ai_orani']}" for k in kolon) + maks + f" | {ayir} |")
    tablo = "\n".join(satir)
    print("\n" + tablo)
    RD = rapor_dizini(a.girdi)
    (RD / "ai-coklu.md").write_text(
        "# Çoklu AI dedektörü\n\nDeğer = AI olarak işaretlenen metnin kelime ağırlıklı oranı "
        f"({MIN_KELIME}+ kelimelik paragraflar). İNSAN: sütunları ChatGPT öncesi insan yazısı "
        "kontrol makaleleridir; bir dedektörün tezdeki değeri 'İnsan kontrol maks.' altındaysa "
        f"o dedektör metni gerçek makalelerden ayırt edemiyor demektir.\n\n{tablo}\n", encoding="utf-8")
    (RD / "ai-coklu.json").write_text(
        json.dumps({"paragraflar": metinler, "sonuc": sonuc}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Rapor: {RD / 'ai-coklu.md'}")


if __name__ == "__main__":
    main()

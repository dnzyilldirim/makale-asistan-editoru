---
name: turnitin-cleaner
description: Türkçe akademik metni (makale, TÜBİTAK 2209-A önerisi, sunum metni) yapay zekâ dedektörlerine (Turnitin, Sapling, CopyLeaks) karşı temizler ve doğal insan yazımına getirir. Kullanıcı "Turnitin temizliği yap", "yapay zekâ hissiyatını sil", "insanileştir", "AI testi çalıştır", "Sapling testine göre düzenle" dediğinde kullan.
---

# Turnitin ve Sapling temizliği (Türkçe akademik metin)

Gemini'deki `turnitin-cleaner` skill'i ve kuralının Claude karşılığıdır. Projede metin Türkçedir; ölçüt akademik-resmî registerdır.

## Önce: koruma kuralları
- Sayı, yüzde, birim, istatistik, ilaç adı, doz, atıf numarası ve Tablo/Şekil referansı değişmez. Kaynakta olmayan bilgi eklenmez.
- Çalışmaya özel ve konu kural dosyalarındaki terim ve hat kuralları (ör. anket/ölçek ayrımı) korunur.

## Adımlar
1. **Ön ölçüm:** Metni dosyaya al (bölüm dosyasıysa doğrudan) ve çalıştır:
   ```bash
   python3 ortaklar/araclar/detect_tr_ai.py <dosya> --register akademik-resmi --json
   ```
   Kullanıcının elinde Turnitin yapay zekâ raporu varsa önce `ortaklar/araclar/turnitin <rapor.pdf>` ile işaretli paragrafları çıkar; temizliği onlardan başlat.
   Tüm hat için: `ortaklar/araclar/kontrol <dosya>` (kalıp + AI dedektörü + intihal; rapor `raporlar/kontrol-ozet.md`).
2. **Yeniden yazım** (yalnız işaretli paragraflarda):
   - **Kalıp sinyali → 0:** "hayati önem taşımaktadır", "önem arz etmektedir", "bu bağlamda", "ışık tutmaktadır", "gözler önüne sermektedir", "büyük bir titizlikle", "çetrefilli süreç", "madalyonun diğer yüzü" ve benzeri dolgu/çeviri deyimleri ayıklanır.
   - **Cümle ritmi (burstiness CoV ≥ 0,40; hedef 0,50–0,85):** 3–8 kelimelik kısa klinik saptamalar ile 20–35 kelimelik gerekçe cümleleri harmanlanır; 15–20 kelimelik tekdüze bloklar kırılır.
   - **Ek serisi ≤ 2:** Art arda `-dır/-dir`, `-mektedir`, `-ılmıştır` sonları kırılır; geniş zaman, geçmiş zaman ve etken çatı nöbetleşe kullanılır.
   - **Kelime çeşitliliği:** TTR ≥ 0,40, Guiraud ≥ 25; aynı klinik terim zorla eşanlamlıyla değiştirilmez, cümle kuruluşu çeşitlendirilir.
   - **Özne ve çatı:** Gereksiz edilgen yerine araştırmacının/hekimin eylemi etken fiille anlatılır (Yöntem'de edilgen serbesttir).
3. **Son ölçüm:** Aynı komutla yeniden ölç; hedefe ulaşmayan paragrafları bir tur daha düzelt (en fazla 2 tur).
4. **Biçim (Google Docs / Word'e aktarılacaksa):** Gövde paragrafları iki yana yaslı; tablolar metin genişliğine (≈468 pt) sabit, taşmaz.

## Çıktı
1. Temiz metin (blok halinde ya da dosyada düzenlenmiş).
2. Kısa doğrulama tablosu: kalıp sinyali, burstiness CoV, en uzun ek serisi, TTR; önce → sonra.

Not: Yerel ölçüm, dergi/üniversite dedektörünün sonucunu garanti etmez; puanı ipucu olarak kullan ve kullanıcıya böyle bildir.

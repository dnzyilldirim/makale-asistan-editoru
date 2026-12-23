---
name: fikir
description: Fikir/seed aşaması — kullanıcı bir araştırma fikri, merak ettiği bir konu ya da "şunu çalışmak/yazmak istiyorum", "bir fikrim var", "bu konuda ne yapılabilir", "nereden başlamalıyım" dediğinde kullan. Fikri soru sorarak netleştirir, başlangıç okuma listesi çıkarır, kullanıcı okuduktan sonra okuduklarından literatürü genişletir ve PDF'leri indirme sayfasıyla toplar.
---

# Fikir → kaynak → literatür

Amaç: kullanıcının fikrini geliştirmek ve ilk kaynaklara kolayca ulaşmasını sağlamak. Kendiliğinden makale metni yazma. Her adımda kısa konuş, tek seferde en fazla 3 soru sor.

## 1. Fikri netleştir
- Sor (tek mesajda, sade): Kimde/hangi hastalarda? Neyi göstermek/öğrenmek istiyorsunuz? Elinizde ne var (vaka, veri, hasta grubu, zaman)?
- Cevaba göre 2–3 net araştırma sorusu ve uygun çalışma türü öner (vaka raporu, kesitsel, kohort, derleme, ölçek geliştirme…); birini seçtir.
- Çalışma yoksa aç: `ortaklar/araclar/calisma ekle KOD "Ad" --tur ... --dil ... --durum "Fikir aşaması"` (aynı konuda başka çalışma varsa `--alan`).

## 2. Başlangıç okuma listesi
- İngilizce anahtar kelimelerle: `ortaklar/araclar/fikir baslangic "keywords" --calisma KOD` (derleme ve kılavuz öncelikli 8 kaynak; çıktı kısa tablo). Konu dışı çıkanları ele, gerekirse sorguyu daraltıp bir kez daha çalıştır.
- Listeyi kullanıcıya 1 satır/kaynak göster ve neden okuması gerektiğini söyle.
- PDF'ler için: `ortaklar/araclar/fikir indir --liste baslangic --calisma KOD` komutunu ARKA PLANDA çalıştır. Açık erişimlileri kendisi indirir; kalanlar için tarayıcıda sayfa açılır. Kullanıcıya söyle: "Açılan sayfada her makaleyi açıp indirin, 'İndirdim'e basın, sonunda 'Tamamla'ya basın; dosyaları ben yerleştiririm." Komut bitince çıktıdaki özeti aktar (yerleşen, bulunamayan).
- "Okuyup döndüğünüzde hangilerini yararlı bulduğunuzu söyleyin" de; `calisma durum KOD "Başlangıç okuması"`.

## 3. Kullanıcı okuduktan sonra
- Sor: Hangi kaynakları okudunuz, hangileri fikrinize en yakın? Fikriniz nasıl netleşti? (Araştırma sorusunu güncelle, `NOTLAR.md`'ye yaz.)
- Okuduğu ve yararlı bulduğu kaynakların DOI'lerinden tohum: `ortaklar/araclar/fikir tohum DOI ... --alt-konu "ad=İngilizce sorgu" --calisma KOD`.
- Literatür genişletme: `uv run ortaklar/araclar/literatur_tarama.py --tohum <çalışma>/literatur/literatur_tohum.json`. Claude yalnızca `adaylar.md`'nin ilk 30 satırını okur; en ilgili 10–15 adayı kısa liste olarak sun, kullanıcıya seçtir.
- Seçilenleri indir: `fikir indir --liste adaylar --sec DOI ... --calisma KOD` (arka planda; aynı sayfa ve Tamamla akışı).
- İnenler kütüphaneye otomatik eklenir; kart gerekiyorsa `kaynak kart ID`.

## Kurallar
- Kaynak uydurma; liste yalnızca araç çıktısından.
- İndirilenler klasöründe yalnızca bu oturumda inen ve listeyle eşleşen PDF'ler taşınır; eşleşmeyen dosyalara dokunulmaz, yalnızca yarım inmiş dosyalar ve aynı makalenin kopyaları silinir.
- Kurum girişi isteyen makaleler için kullanıcıya üniversite kütüphanesi/VPN ile açmasını öner.

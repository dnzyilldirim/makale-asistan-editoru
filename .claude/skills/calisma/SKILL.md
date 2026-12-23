---
name: calisma
description: Devam eden çalışmaları (makale, vaka raporu, okul projesi) listeler, yeni çalışma ekler, durum günceller, çalışmayı arşive alır veya arşivden geri getirir. Kullanıcı "çalışmalar", "hangi çalışmalar var", "yeni çalışma", "vaka raporu başlat", "arşive al", "arşivden çıkar", "durumu güncelle" dediğinde veya /calisma yazdığında kullan.
---

# Çalışma kaydı

Kayıt: `calismalar/calismalar.json`. Elle düzenleme; her işlemi `ortaklar/araclar/calisma` ile yap.

| İstek | Komut |
|---|---|
| Listele | `ortaklar/araclar/calisma liste` |
| Yeni çalışma | `ortaklar/araclar/calisma ekle KOD "Ad" --tur "vaka raporu" --dil İngilizce --hedef "Dergi"` (klasör otomatik: `calismalar/KOD/`) |
| Çalışmaya özel kural | `ortaklar/araclar/calisma kural KOD "kural metni"` |
| Durum güncelle | `ortaklar/araclar/calisma durum KOD "kısa durum"` |
| Arşive al | `ortaklar/araclar/calisma arsivle KOD --not "neden"` |
| Arşivden geri | `ortaklar/araclar/calisma geri KOD` |

Kurallar:
1. KOD kısa, küçük harf, tireli olsun (ör. `vaka-lamotrijin-gebelik`). Tür seçenekleri: araştırma makalesi, vaka raporu, derleme, okul projesi, bildiri, diğer.
2. Yeni çalışmada eksik bilgiyi (tür, dil, hedef dergi) tek soruda sor. `ekle` komutu `calismalar/KOD/` klasörünü, `CALISMAYA-OZEL-KURALLAR.md` ve `NOTLAR.md` dosyalarını kendisi açar.
3. **Klasör yalıtımı:** Bir çalışmayla ilgili her dosya (taslak, not, kaynak PDF'i, tablo, çıktı, cover letter) yalnızca o çalışmanın klasörüne kaydedilir; başka çalışmanın klasörüne ya da proje köküne yazılmaz.
4. **Kural yalıtımı:** Çalışma seçilince önce o çalışmanın özel kurallar dosyasını oku. Kullanıcının yalnızca o çalışmaya özgü verdiği kuralı `kural` komutuyla o dosyaya yaz. Kullanıcı açıkça "genel kural" / "tüm çalışmalar" demedikçe AGENTS.md'ye, skill'lere ya da ajanlara ekleme. Bir çalışmanın özel kuralını başka çalışmaya uygulama; belirsizse sor.
5. Arşivleme yalnızca kayıttan çıkarır; hiçbir dosyayı taşımaz veya silmez. Arşivlemeden önce kullanıcıya hangi çalışmanın arşive gideceğini tek satırla onaylat.
6. Bir oturumda önemli bir adım bittiğinde (ör. bölüm yazıldı, gönderildi, hakem yanıtı geldi) kullanıcıya durum satırını güncellemeyi öner.
7. İngilizce çalışmalarda `ingilizce-makale` skill'ini, Türkçe metnin dil düzenlemesinde `akademik-editor` ajanını (düzenleme departmanı) kullan; çalışmanın kendine ait bir skill'i varsa (kural dosyasında yazar) onu uygula. Alanın `ortak/KONU-KURALLARI.md` dosyası varsa onu da oku.

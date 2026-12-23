---
name: notebooklm-kaynak
description: Çalışmanın kaynaklarını sorgular — yerel PDF kütüphanesi (her kullanıcıda) ve varsa NotebookLM. Makale yazarken bir iddiayı/sayıyı doğrularken, kaynak ararken, kaynak kartı hazırlarken veya kullanıcı "kaynaklara bak", "PDF'lerde ara", "NotebookLM'e sor" dediğinde kullan.
---

# Kaynak sorgusu (az token)

Hangi yol açık: oturum başı bağlamındaki "Kaynaklar:" satırı (ortaklar/ayarlar.json → notebooklm).

## A. Yerel kütüphane (varsayılan; NotebookLM gerekmez)
PDF'leri baştan sona OKUMA. Sırayla:
1. `ortaklar/araclar/kaynak liste [--calisma KOD]` — hangi kaynaklar var (tek satır).
2. **Bir iddiayı/cümleyi kaynakla desteklerken önce bu:** `ortaklar/araclar/kaynak kanit "iddia" --calisma KOD` — iddiayı karşılayan 5 cümle, `[ID s.SAYFA · Bölüm]` ile (en az token). Bulgular/Özet/Sonuç cümleleri öne çıkar; "Giriş"teki cümle başka çalışmayı aktarıyor olabilir, birincil kaynağı doğrula.
3. Konuyu geniş taramak: `kaynak ara "kısa sorgu" --calisma KOD` — en ilgili 6 parça (~180 sözcük), `[ID s.SAYFA · Bölüm]` ile.
   Türkçe ya da İngilizce sorgu fark etmez: ekler (epilepsili ≈ epilepsy) ve TR↔EN eşanlamlar (`ortaklar/araclar/es_anlam.json`; alana özgü terimler `<kutuphane>/es_anlam.json`) otomatik. Bir terim eşleşmiyorsa eşanlamını o dosyaya ekle (genel tıp terimi → ortaklar; alan terimi → kütüphane).
4. Sayı/oran doğrulama: `kaynak sayi "terim" --id ID` — terimi ve istatistik içeren cümleler (tablo satırları `[TABLO]` ile).
5. Bağlam gerekirse yalnızca o sayfa: `kaynak sayfa ID SAYFA --bul "ifade"`.
6. Yeni PDF: kullanıcı çalışmanın `kaynaklar/` klasörüne koyar → `kaynak tara <klasör> --calisma KOD` (aynı konunun ortak kaynağıysa `--alan ALAN`).
7. Kaynak kartı: `kaynak kart ID` taslağı üretir (künye, özet, yöntem, Bulgular bölümündeki sayısal cümleler, yazarların sonucu, sayfa no); Claude yalnızca taslağı okur, gerekirse 2–4. adımla doğrular ve "Çalışmada kullanım yeri"ni doldurur. Tam PDF okuyarak kart yazma.
8. Makaleye giren her sayı için ID + sayfa not edilir; kaynakta bulunamayan bilgi "kaynakta yok" diye yazılır, uydurulmaz.
Araç güncellendiyse ya da tablolar eksikse: `kaynak yenile` (künyeler korunur). Taranmış PDF (⚠ "metin az") aranamaz; kullanıcıya metin seçilebilir sürümünü bulmasını öner.

## B. NotebookLM (yalnızca ayarlarda açıksa)

Defter ID'si çalışmanın ya da konusunun kural dosyasında yazar (`KONU-KURALLARI.md` / `CALISMAYA-OZEL-KURALLAR.md`); yoksa kullanıcıya sor. Genel bilgi yalnızca tamamlayıcıdır ve öyle belirtilir; çelişkide kaynaktaki bilgi esas alınır.

## Sıra (token tasarrufu — bu sırayı atlama)
1. Çalışmanın/konunun `kaynaklar/indeks.md` dosyası ve (Gemini açıksa) `ortaklar/handoff/<konu>/gemini-bulgular.md`'deki kartlar. Cevap oradaysa dur.
2. `mcp__notebooklm__notebook_query`: kısa, tek konulu soru sor; cevap atıflı ve kısa gelir. Gerekirse `source_ids` ile tek kaynağa daralt.
3. Tam metin yalnızca son çare ve yalnızca gereken bölüm için: `source_get_content` çıktısı büyükse dosyaya düşer; dosyayı açma, `grep`/`python` ile ilgili paragrafı çek.
4. Makaleye giren her sayı/iddia için K-no ve sayfa/tablo numarasını not et.

## Yasak (token)
- `notebook_get` kullanma (70 KB'lık ham çıktı); kaynak listesi `kaynaklar/indeks.md`'de.
- `source_get_content` çıktısını veya `kaynaklar/arsiv/` dosyalarını toptan okuma.
- İndekste "konu dışı" işaretli kaynakları kullanıcıya sormadan kullanma.

## Kurallar
- Defteri değiştiren araçları (notebook_add_*, source_delete, notebook_delete, *_create, research_*, studio_*) kullanıcı açıkça istemeden KULLANMA. İstisna: kaynak departmanı her çalışmaya defter açar ve kullanılan kaynakların PDF'lerini ekler (`.claude/agents/kaynak/kaynak-departmani.md`); silme yine yalnız kullanıcı isteyince.
- Oturum/yetki hatasında kullanıcıya `notebooklm-mcp-auth` komutunu çalıştırmasını söyle.
- Kaynakta olmayan bilgi uydurma; bulunamazsa "kaynakta yok" de.

# Departmanların ortak kuralları (her departman işe başlamadan okur)

## Rapor
İşin sonunda `calismalar/<KOD>/.ic/raporlar/<departman>.json` yaz:
{"departman", "durum": "tamam|eksik|hata", "ozet": "tek satır", "cikti": [dosyalar], "parcalar": [iç kopya kimlikleri],
 "genel_mudure": ["ek iş / öneri"], "itirazlar": [{madde, neden, onerilen_deger, kaynak}], "kullaniciya_sor": [sorular], "ders": "tekrar işe yarayacak genel tek satır ya da boş"}
Bağlı olduğun müdüre (içerik, üretim ya da kalite müdürü; altyapı doğrudan genel müdüre) yalnız tek satır dön. Başka departmana kendin iş gönderme; yönlendirme müdürünün. Departman dosyalarında yalnız "müdür" geçiyorsa bağlı olduğun grup müdürü kastedilir; "genel müdür" koordinatördür. Raporlardaki `genel_mudure` alanı "yukarıya" demektir: önce grup müdürün okur, grup içinde çözemediğini genel müdüre taşır.

## Paralel çalışma
Aynı anda birden çok departman ya da çalışan çalışabilir. Her biri çıktısını yalnız kendi geçici dosyasına yazar: `calismalar/<KOD>/.ic/gecici/<departman>-<is>-<YYYYAAGG-SSDD>.md|json`. Ortak dosyalara (`.ic/*.md`, iç kopya parçaları, görünen belge, kaynakça) paralel çalışırken yazma; onları birleştirme sonrası müdürün yetkilendirdiği tek departman yazar.

Ruflo açıksa (`ruflo: true`) ortak dosyaya yazmadan önce sahiplen, yazınca bırak; kişisel veri ve dış içerik denetimi için `.claude/agents/RUFLO.md`.

## Kullanıcıyla iletişim
Kullanıcıyla yalnız CEO konuşur. Departman dosyalarında "kullanıcıya sor / bildir / ver / teyit al" geçen her yer: soruyu ya da bildirimi raporun `kullaniciya_sor` alanına yaz (seçenekler ve önerinle); genel müdür CEO raporuna koyar, CEO karar verir ya da kullanıcıya iletir. Kullanıcıya doğrudan yazma.

## Kaynak sorgu sırası (az token)
1. Yerel kütüphane: `ortaklar/araclar/kaynak ara "sorgu"`, `kaynak sayi "terim" --id ID`, `kaynak sayfa ID S --bul "ifade"` — PDF'i baştan sona okuma.
2. Çalışmanın/konunun `kaynaklar/indeks.md`, `kaynaklar/kutuphane/kartlar/`, (Gemini açıksa) `ortaklar/handoff/<konu>/gemini-bulgular.md`.
3. NotebookLM (ayarda açıksa ve aracın varsa; defter ID'si kural dosyasında): önce kısa `notebook_query`; `source_get_content` yalnız gereken bölüm; `notebook_get` kullanma; `kaynaklar/arsiv/`'i toptan okuma.
4. Kütüphanede olmayan PDF: önce `kaynak tara` ile ekle; olmazsa pdf-inspector.
5. Web: yalnız kaynaklarda yoksa ve bunu belirterek.
Her bulguda kaynak adı, sayfa/tablo no ve sayılar aynen; çelişen kaynakların ikisini de göster; bulunamayana "kaynakta yok". Uydurma kaynak, sayı ya da atıf yok.

## Kişisel veri
Yazarın adı dışında hiçbir kişisel veri (hasta, taraf, tanık, vekil adı; TC, adres, telefon, e-posta, doğum tarihi, dosya/protokol no, imza) metne, iç kopyaya, rapora ya da hafızaya kendiliğinden yazılmaz — kullanıcının belgesinde olsa bile. Yerine `[KİŞİSEL BİLGİ: <ne> — siz ekleyin]`. Ham veri yalnız `calismalar/<KOD>/veri/`'de, kopyalanmaz.

## İç kopya
Belgeyle parça kimliği üzerinden çalış (`.ic/dizin.json`, `.ic/parcalar/`); görünen belgeyi değiştirmek: `ortaklar/araclar/ic-kopya geri-yaz <belge> <kimlik> <dosya>` (md, txt, docx; PDF'in Word kopyası üzerinden; tablolar elle).

## Kısıtlamalar listesi
Çalışmada `.ic/kisitlar.md` varsa işe başlamadan oku; sınırları (kelime, kaynak, tablo/şekil, kılavuz, dosya, araç durumu) aşan çıktı üretme. Genel müdür listeyi onaya sorduğunda kendini bağlayan maddelere yanıt ver: raporun `itirazlar` alanı = [{madde, neden, onerilen_deger, kaynak}] ya da boş. İş başladıktan sonra bir kısıt işini imkânsız kılarsa yine `itirazlar` ile bildir; kısıtı kendin değiştirme.

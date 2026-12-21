---
name: ingilizce-makale
description: İngilizce tıbbi makale yazımı ve düzenlemesi — özgün araştırma (ör. ölçek geliştirme/validasyon) ve vaka raporu. İngilizce makale bölümü, özet (abstract), başlık sayfası, cover letter, hakem yanıtı (response to reviewers) yazarken ya da "English manuscript", "case report", "vaka raporu", "abstract", "cover letter" geçtiğinde kullan. Türkçe metinlerde KULLANMA.
---

# İngilizce tıbbi makale (araştırma ve vaka raporu)

Kullanıcı bir hekim. Metni o yazar, kararlar onundur; sen taslak, düzenleme ve kontrol yaparsın. Kullanıcıyla Türkçe konuş, metni İngilizce yaz.

## 1. Başlamadan
1. Hangi çalışma olduğunu netleştir (`calisma` skill'i, `calismalar/calismalar.json`). O çalışmanın `CALISMAYA-OZEL-KURALLAR.md` dosyasını oku ve bu skill'le birlikte uygula; çakışırsa çalışmaya özel kural geçerlidir. Tüm yeni dosyaları o çalışmanın klasörüne kaydet. Hedef dergi kayıtlıysa o derginin yazar yönergesine (kelime sınırı, özet yapısı, kaynak stili, ABD/İngiliz yazımı) uy; belli değilse sor, yoksa ICMJE + AMA (Vancouver numaralı atıf) + ABD İngilizcesi varsay.
2. Doğru raporlama kılavuzunu seç ve bölümleri ona göre kur:
   | Çalışma | Kılavuz |
   |---|---|
   | Vaka raporu / vaka serisi | CARE (13 madde; zaman çizelgesi, hasta perspektifi, onam) |
   | Ölçek geliştirme / validasyon | COSMIN raporlama önerileri (+ kesitsel veri için STROBE) |
   | Kesitsel / kohort / vaka-kontrol | STROBE |
   | Randomize çalışma | CONSORT |
   | Sistematik derleme | PRISMA 2020 |
   | Tanısal doğruluk | STARD |
   Bitince kılavuz kontrol listesini madde madde doldurup eksikleri kullanıcıya göster.
3. Hasta mahremiyeti: vaka raporunda ad, baş harf, dosya no, kesin tarih, kurum adı, yüz/görüntüde kimliklendirici öğe yer almaz. Yazılı hasta onamı (dergi formu) olduğunu kullanıcıya sor ve metne "Written informed consent was obtained…" cümlesini yalnızca kullanıcı onaylarsa koy.

## 2. Yazım kuralları
- **Sayısal ve bilimsel sadakat:** Sayı, birim, istatistik, ilaç adı, doz, atıf numarası ve tablo/şekil numarası aynen korunur. Kaynakta olmayan bulgu, sayı veya atıf eklenmez; eksik bilgi `[TO CONFIRM: …]` ile işaretlenir.
- **Kaynak:** Atıf uydurulmaz. Yeni kaynak gerekiyorsa PubMed/CrossRef'te bulunup DOI ile doğrulanır; teslim öncesi `ortaklar/araclar/kaynakca-kontrol <dosya>` çalıştırılır.
- **Zaman:** Yöntem ve bulgular geçmiş zaman; yerleşik bilgi ve sonuç yorumu geniş zaman. Vaka sunumu kronolojik ve geçmiş zaman.
- **Ses:** Yöntemde edilgen kabul edilir, ama "we" ile etken çatı da kullanılabilir (çoğu dergi kabul eder); Tartışmada etken çatı tercih edilir.
- **Kısaltmalar:** İlk geçişte açılır (özet ve ana metin ayrı ayrı); özetteki kısaltma sayısı en aza indirilir.
- **İlaç ve terim:** Uluslararası jenerik ad (INN); güncel uluslararası sınıflama terimleri; kişi öncelikli dil ("patients with diabetes", "diabetic patients" değil). Alan/çalışma kural dosyasındaki terim listesi önceliklidir.
- **Sayı biçimi:** Ondalık nokta (2.5 mg), yüzde sayıdan sonra (32%), sayı–birim arasında boşluk, cümle başında sayı yazıyla, p değeri "P < .001" veya derginin stili; %95 güven aralığı "95% CI".
- **Kaçınılacak kalıplar (yapay zekâ ve çeviri kokusu):** "plays a crucial/pivotal role", "delve into", "in the realm of", "it is worth noting that", "shed light on", "a testament to", "navigate the complexities", "underscore", "multifaceted", "landscape", "paving the way", art arda "Furthermore/Moreover/Additionally". Yerine somut fiil ve doğrudan iddia.
- **Ritim:** Paragraf iddiayla başlar; cümle uzunluğu değişkenlik gösterir; üçlü liste simetrisi her yerde kurulmaz; abartı sıfatı ("novel", "groundbreaking", "unprecedented") kanıt yoksa kullanılmaz. Vaka raporunda "rare", "first reported" iddiası literatür taramasıyla desteklenmeden yazılmaz.

## 3. Bölüm iskeletleri
**Özgün araştırma (IMRaD):** Title (bilgilendirici, ≤ derginin sınırı) → Structured abstract (Background/Objective, Methods, Results, Conclusions) → Keywords (MeSH) → Introduction (bilinen → boşluk → amaç; son paragraf amaç) → Methods (tasarım, katılımcılar, araç, analiz, etik onay no.) → Results (metinde tabloyu tekrarlama) → Discussion (ana bulgu → literatürle karşılaştırma → güçlü/zayıf yönler → klinik/araştırma çıkarımı) → Conclusions → Declarations (ethics, consent, data availability, funding, COI, author contributions/CRediT, AI use statement).

**Vaka raporu (CARE):** Title ("case report" ifadesi geçer) → Abstract (Introduction, Case presentation, Conclusions) → Introduction (neden yayımlanmaya değer, kısa) → Case presentation (demografi kimliksiz, öykü, muayene, tetkikler, tanı, tedavi, izlem; zaman çizelgesi tablosu) → Discussion (literatür, mekanizma, ayırıcı tanı, sınırlılık) → Conclusion (tek ana mesaj) → Patient perspective (varsa) → Consent statement.

## 4. Ek çıktılar
- **Cover letter:** Editöre hitap, başlık ve tür, tek paragrafta katkı ve neden bu dergi, özgünlük ve başka yere gönderilmediği beyanı, etik/onam, çıkar çatışması, önerilen hakem (kullanıcı isterse). Uydurma hakem adı yazılmaz.
- **Response to reviewers:** Her yorumu aynen alıntıla → nazik ve somut yanıt → değişikliğin yeri (sayfa/satır). Kabul edilmeyen öneride kanıtla gerekçe.
- **Yapay zekâ beyanı:** Dergi istiyorsa kullanıcıya hatırlat; metni kullanıcı onaylar.

## 5. Bitiş kontrolü (tek geçiş)
1. Sayı/atıf/tablo numaraları eksiksiz mi; `[TO CONFIRM]` işaretleri listelendi mi?
2. Kelime sayısı (özet ve ana metin ayrı) dergi sınırında mı? Ölç ve raporla.
3. Kılavuz kontrol listesi doldu mu?
4. Kaynakça `ortaklar/araclar/kaynakca-kontrol` ile kontrol edildi mi?
5. Kullanıcıya en fazla 6 maddelik kısa rapor (Türkçe).

Derin dil düzenlemesi gerekiyorsa `academic-editor-en` ajanına yalnızca ilgili dosya/bölümü ver.

## 6. Ayrıntılı başvuru dosyaları (yalnız gerektiğinde, yalnız ilgili olanı oku)
`referans/` klasörü (kaynak: paper-writer-skill, MIT):
- `reporting-guidelines-full.md` — STROBE, CARE, STARD vb. madde madde kontrol listeleri (3. adım)
- `statistical-reporting.md` — istatistik raporlama kuralları (Results/Methods yazarken)
- `case-report.md` — CARE vaka raporu şablonu · `limitations-guide.md` — sınırlılıklar paragrafı
- `cover-letter.md`, `declarations.md`, `ai-disclosure.md` — gönderim belgeleri
- `desk-rejection-prevention.md` — göndermeden önce editör ön eleme kontrolü
Bu dosyalar İngilizcedir; kuralları buradaki yazım kurallarıyla çelişirse bu SKILL.md geçerlidir.

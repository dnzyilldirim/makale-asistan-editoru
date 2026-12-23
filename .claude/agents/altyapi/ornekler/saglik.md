# Örnek akış: SAĞLIK (ana alan; uyarlanır, kopyalanmaz)
Kollar: (1) tıp ve eczacılık — pakette kurulu (`mudur/AKISLAR.md`); (2) **sağlık bilimleri** — hekim dışı sağlık meslekleri (hemşirelik, fizyoterapi, ebelik, odyoloji, beslenme-diyetetik) ve sağlığa girmek zorunda kalan ara alanlar; (3) diş hekimliği; (4) veteriner. Tıp eğitimi bu ana alanda (tıp kolu).

## Kol: sağlık bilimleri
Belge türleri: klinik çalışma, ölçek uyarlama, sistematik derleme.
- kaynak: fizyoterapide PEDro; beslenmede PubMed; profildeki veritabanları.
- yöntem: girişim tanımı → TIDieR; beslenme → STROBE-nut; ölçek → COSMIN; derleme → PRISMA.
- istatistik: tekrarlı ölçümler, etki büyüklüğü, minimal klinik önemli fark.
- bulgular ve yorumlama: ölçüm zamanlarına göre tablo.

### Hemşirelik
Belge türleri: hemşirelik bakım planı, vaka raporu, nitel çalışma, kesitsel çalışma, eğitim müdahalesi.
- kaynak: CINAHL, PubMed; profildeki veritabanları.
- yöntem: nitel → COREQ; müdahale → CONSORT / TREND; bakım planında NANDA-I tanıları, NIC/NOC.
- istatistik: nitel çalışmada çalışmaz; müdahalede ön-son test karşılaştırması.
- bulgular ve yorumlama: nitelde tema ve alt temalar, katılımcı alıntıları (kodlu, kimliksiz); bakım planında tanı–hedef–girişim–değerlendirme tablosu.
- denetim: katılımcı alıntılarında tanınabilirlik.

## Kol: diş hekimliği
Belge türleri: vaka raporu, klinik çalışma, in vitro (laboratuvar) çalışma, derleme.
- kaynak: PubMed, Cochrane Oral Health; profildeki veritabanları.
- yöntem: in vitro → CRIS; klinik → CONSORT / STROBE; vaka → CARE; ağız sağlığı indeksleri ve ölçüm kalibrasyonu (gözlemci uyumu).
- istatistik: in vitro'da gruplar arası karşılaştırma (ör. ANOVA), gözlemci uyumu (kappa/ICC).
- bulgular ve yorumlama: intraoral fotoğraf ve radyografi tabloları; vaka raporunda kronolojik tablo.
- denetim: fotoğraf/radyografide hasta tanınabilir mi; onam.

## Kol: veteriner
Belge türleri: vaka raporu, hayvan deneyi, epidemiyolojik çalışma.
- kaynak: CAB Abstracts, PubMed; profildeki veritabanları.
- yöntem: hayvan deneyi → ARRIVE ve hayvan deneyleri etik kurulu; epidemiyoloji → STROBE-Vet; vaka → CARE.
- istatistik: hayvan sayısı gerekçesi (güç analizi).
- denetim: hayvan sahibi bilgisi kişisel veridir (yer tutucu).

## Listede olmayan sağlık alanı (temel)
Tıp ve eczacılık akışı (`.claude/agents/mudur/AKISLAR.md`) temel alınır; fark yalnız profilden gelir:
- kaynak: çalışma alanının veritabanları (`calisma_alanlari.json` → veritabani).
- yöntem: çalışma alanına özgü çalışma türleri ve raporlama kılavuzları (`calisma_alanlari.json` → calismalar, raporlama).
- yazım: kaynak stili profildeki gibi; eksik tür için yazar kataloğu.
Sıra değişmez: rapor → yazım (biçim) → kaynak ⇄ amaç → yöntem (+ istatistik) → bulgular ve yorumlama → sonuç ve tartışma → yazım (metin) → düzenleme → denetim.

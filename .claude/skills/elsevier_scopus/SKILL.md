---
name: elsevier_scopus
description: Elsevier Scopus veritabanında literatür arar, DOI ile özet/atıf sayısı çeker. Literatür taraması, kaynak bulma, bir makalenin özetini veya kaç atıf aldığını öğrenme, Elsevier/Scopus/ScienceDirect geçtiğinde kullan.
---

# Elsevier / Scopus

Anahtar: `~/.env` içindeki `ELSEVIER_API_KEY` (değeri asla yazdırma; yoksa credentials skill'indeki protokolle kullanıcıdan iste).

```bash
uv run scripts/elsevier_api.py search 'TITLE-ABS-KEY(polymersome* AND "drug delivery") AND PUBYEAR > 2019' --count 25
uv run scripts/elsevier_api.py abstract 10.1016/j.jconrel.2012.01.041
uv run scripts/elsevier_api.py refs 10.1016/j.jconrel.2012.01.041
uv run scripts/elsevier_api.py check                       # kurum yetkisi var mı
uv run scripts/elsevier_api.py pdf 10.1016/... cikti.pdf   # tam metin PDF
```

- Sorgu dili: Scopus (TITLE-ABS-KEY, AUTHKEY, PUBYEAR, DOCTYPE(re) = derleme, DOCTYPE(ar) = araştırma, LIMIT-TO yok). Varsayılan sıralama atıf sayısına göre azalan.
- Kurum ağı dışında: arama (STANDARD) ve özet çalışır. `refs`, ScienceDirect tam metni ve COMPLETE görünüm 401/403 verebilir → kaynakça için OpenAlex (`literature_search_openalex`, `referenced_works`) kullan; tam metin için üniversite VPN'i gerekir.
- Kota: Scopus Search haftalık ~20.000 istek; toplu taramada `--count 25` ve sayfalama yeterli.

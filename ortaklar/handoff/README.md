# Claude ↔ Gemini iletişim klasörü (makale projesi)

Makale **Türkçe** yazılır; bulgular ve kartlar da Türkçe yazılır. Kaynaklar NotebookLM'dedir (çalışmanın defteri). Birincil referans her zaman NotebookLM'deki kaynaklardır; genel bilgi yalnızca tamamlayıcıdır ve öyle belirtilir.

| Dosya | Yön | Ne için |
|---|---|---|
| `claude-istek.md` | Claude → Gemini | Claude'un Gemini'den istediği işler. Gemini yapar, bitenleri [x] işaretler. |
| `gemini-bulgular.md` | Gemini → Claude | Gemini'nin bulguları ve kaynak kartları. |
| `gemini-istek.md` | Gemini → Claude | Gemini'nin Claude'dan istediği işler. Claude yapınca [x] işaretler, cevabı altına "Claude:" satırıyla yazar. |
| `gemini-devir-prompt.md` | Kullanıcı → Gemini | Gemini'nin önceki sohbetindeki bilgileri Claude'a devretmesi için yapıştırılacak komut. |
| `gemini-devir.md` | Gemini → Claude | Önceki sohbetin devir raporu (kararlar, hedef dergi, terimler, taslaklar, açık işler). |
| `antigravity-prompt.md` | Kullanıcı → Gemini | Gemini'ye yapıştırılacak ortak çalışma komutu (workspace, dosya sahipliği, Claude'u çağırma, ajan aktarımı). |
| `gemini-ajanlar/` | Gemini → Claude | Gemini'nin kullandığı ajan, skill ve MCP tanımları; Claude bunları kendi tarafına kurar. |

## İş bölümü
- **Gemini:** NotebookLM'deki kaynakları okur; kaynak kartı çıkarır, makaledeki iddiaları kaynaklara karşı doğrular, eksik/yanlış atıfları bulur. `calismalar/<konu>/ortak/bolumler/` dosyalarını kendisi düzenlemez; gerekirse Claude'u `claude -p` ile çağırır.
- **Claude:** `calismalar/<konu>/ortak/bolumler/` metnini yazar ve düzenler, `ortaklar/araclar/kontrol` ile denetler, istatistik analizlerini (`calismalar/<konu>/ortak/analiz/`) yürütür, kaynakçayı tutar.

## Bulgu biçimi
```
## [tarih] Başlık
- Bölüm/Kaynak: 02-yontem.md, 3. paragraf / Kaynak: Yazar 2024 (NotebookLM adı)
- Sorun: "...%35..." deniyor, kaynakta %32 (s. 4, Tablo 2)
- Beklenen: %32; atıf Yazar 2024
- Öneri (varsa): ...
```

## Kaynak kartı biçimi (iki kademe — token tasarrufu)
**Ön kart** (her yeni aday için; yalnızca özet/abstract'tan, tam metin AÇILMAZ). `calismalar/<konu>/ortak/kaynaklar/indeks.md` tablosuna tek satır:
```
| K-xx | İlk yazar Yıl, Dergi — kısa başlık | tür | kelime | NotebookLM ID / DOI |
```
**Tam kart** (yalnızca makalede gerçekten atıf yapılacak kaynak için; gerekli bilgi `notebook_query` ile hedefli sorularak alınır, tam metin toptan okunmaz):
```
### [K-01] Yazar, Yıl — Kısa başlık
- ID/DOI: · Tür: · Örneklem/yöntem: (1 satır)
- Bulgular: sayı — sayfa/tablo (en fazla 4 madde)
- Kullanım yeri: · Sınırlılık: (1 satır)
```
Kurallar: kısa ve uygulanabilir yaz; sayıları ve sayfa numaralarını kaynaktan aynen al; kaynakta olmayanı yazma, emin değilsen "doğrulanamadı" de.

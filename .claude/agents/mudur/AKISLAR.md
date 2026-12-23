# Çalışma alanına göre departman akışları (genel müdür kullanır)
Genel müdür çalışmanın çalışma alanına (kural dosyasındaki `Çalışma alanı:`, yoksa `ortaklar/ayarlar.json` → `calisma_alani`) bakar ve buradaki akışı uygular; her departmana yalnız kendi satırını verir. Pakette yalnız tıp ve eczacılık akışı kuruludur. Diğer çalışma alanlarının akışı kullanıcının bilgisayarında `ortaklar/akislar/<calisma_alani>.md` dosyasındadır; yoksa genel müdür önce altyapı-akış departmanını çalıştırır ve o dosyayı kurdurur. Profil ayrıntısı (kaynak stili, raporlama, veritabanları): `ortaklar/araclar/calisma_alanlari.json`.

## Tıp ve eczacılık (kurulu)
Ajan dosyalarındaki tanımlar aynen; sıra: rapor → yazım (biçim) → kaynak ⇄ amaç → yöntem → sınırlar ve kısıtlamalar listesi → (gerekirse) istatistik → bulgular ve yorumlama → sonuç ve tartışma → yazım (metin) → düzenleme → denetim → hakem (iç hakemlik → revizyon akışı) → altyapı (gönderim paketi).

## Yeni çalışma alanı
Diğer tüm alanlar: altyapı-akış departmanı önce ana alana bağlar (D bölümü), sonra `ortaklar/akislar/<calisma_alani>.md` olarak kurar (`.claude/agents/altyapi/altyapi-akis.md`). Bu dosyalar güncellemede ezilmez, pakete girmez.

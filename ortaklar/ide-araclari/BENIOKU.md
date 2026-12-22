# IDE yardımcı araçları (isteğe bağlı)

Asistan ilk kurulumda sorar; kullanıcı "evet" derse `ortaklar/ide-araclari/kur` çalıştırılır.

| Araç | Ne işe yarar | Nereye kurulur |
|---|---|---|
| RTK (Rust Token Killer) | Terminal komutlarının çıktısını kısaltır; uzun oturumlarda token harcaması belirgin azalır | `rtk` programı + `~/.claude/settings.json` içine kanca + `~/.claude/RTK.md` |
| Durum satırı | Alt satırda model adı, 5 saatlik ve 7 günlük kullanım yüzdesi | `~/.claude/statusline-limits.py` + `statusLine` ayarı |

Bilgisayara (proje dışına) yazdığı için kurulum her zaman kullanıcıya sorularak yapılır.

## Zotero (isteğe bağlı kaynak yöneticisi)
- Program: zotero.org'dan indirilip Uygulamalar'a kurulur. Bağlantı aracı: `uv tool install zotero-mcp-server`.
- Zotero'da yerel bağlantı açılır (Ayarlar → Gelişmiş → "Allow other applications…") ve yazma izni için `zotero-mcp authorize-local` çalıştırılıp Zotero'daki pencerede "Always Allow" seçilir.
- Tam MCP sunucusu **kurulmaz**: her mesajda ~8.000 token harcar. Bunun yerine `.claude/skills/zotero-cli` (yalnız gerektiğinde yüklenir) ve kısa çıktılı `ortaklar/araclar/zotero` kullanılır.

## Google Docs / Drive / Slaytlar (isteğe bağlı ek özellik — biraz teknik bilgi ister)
**Antigravity (Gemini) kullanıyorsanız bu adımlara gerek yok:** Antigravity'nin resmî Google Docs, Google Drive ve Google Sheets eklentileri, Antigravity'ye girdiğiniz Google hesabıyla çalışır; asistan ilk açılışta tek tıkla ekleme kartlarını gösterir. Aşağıdaki adımlar **Claude Code** içindir.

Bağlanınca asistan Google Docs, Slaytlar ve E-tablolardaki belgelerinizi doğrudan okuyup yalnız değişen kısmı düzenleyebilir. Kurulum yaklaşık 10 dakika; Google Cloud'da birkaç ayar gerekir. Asistan adım adım eşlik eder.
1. https://console.cloud.google.com → üstteki proje menüsü → **New project** (ad örn. "makale-asistani") → Create.
2. **APIs & Services → Library**: sırayla *Google Docs API*, *Google Drive API*, *Google Slides API*, *Google Sheets API* → her birinde **Enable**.
3. **Google Auth Platform** (eski adı "OAuth consent screen") → Get started:
   - App name (örn. "makale-asistani"), User support email: kendi e-postanız → Audience: **External** → Contact information: kendi e-postanız → kabul → Create.
   - **Audience → Test users → Add users**: kendi e-postanız.
4. **Clients → Create client** → Application type: **Desktop app** → Create → **Download JSON** (dosya İndirilenler'e iner).
5. Asistana söyleyin: "Google'ı bağla, dosya İndirilenler'de". Asistan `ortaklar/araclar/google kur --json <dosya> --eposta <e-postanız>` çalıştırır; programı (Claude Code / Antigravity) yeniden başlatın. İlk kullanımda tarayıcıda Google girişi açılır → hesabı seçin → "Google hasn't verified this app" uyarısında **Advanced → Go to … (unsafe)** → izinleri onaylayın (uygulama sizin; güvenli).
6. (Önerilir) Uygulama "Testing" modundayken izin **7 günde bir** yenilenir. Kalıcı olması için: **Audience → Publish app**. Düğme pasifse **Branding** sayfasındaki zorunlu alanları (App name, User support email, en alttaki *Developer contact information*) doldurup kaydedin; yine pasifse Testing modunda kalabilirsiniz (yalnız haftada bir yeniden giriş).
- Durum: `ortaklar/araclar/google durum` · Kaldırma: `ortaklar/araclar/google kaldir`. Anahtarlar yalnız `~/.env`'de durur, pakete girmez.
- Yalnız docs/drive/sheets/slides açılır; e-posta ve takvim erişimi verilmez.

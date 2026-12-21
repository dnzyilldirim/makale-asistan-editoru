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

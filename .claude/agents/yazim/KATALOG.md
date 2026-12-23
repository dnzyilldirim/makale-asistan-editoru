# Yazım ajanı kataloğu (yazım departmanı müdürü kullanır)
Tür → ajan/beceri. Eksik tür için müdür kullanıcıyı yönlendirerek yeni ajan oluşturur ve buraya ekler. Ajan dosyalarında şahsi bilgi olmaz. Editörler (`akademik-editor`, `academic-editor-en`) ve `turnitin-cleaner` düzenleme departmanınındır (`.claude/agents/duzenleme/`). Müdürün kendi ajanları (ör. `kilavuz-ic-tarayici`) burada değil, `.claude/agents/mudur/` altında.

| Tür / iş | Ajan veya beceri |
|---|---|
| Kılavuz → görünen biçim şablonu | `kilavuz-bicim-tarayici` |
| Türkçe akademik metin | yazım departmanı kendisi (çalışma kuralları + `.ic/bicim-sablonu.md`) |
| İngilizce makale / vaka raporu / cover letter / hakem yanıtı | `ingilizce-makale` (beceri) |
| Dilekçe, emsal karar | `hukuk-emsal` (beceri) |
| Okul/kurum projesi, kuruma özgü belge | kullanıcının kendi becerisi varsa (çalışmanın kural dosyasında yazar; paket dışı), yoksa yazım departmanı kılavuza göre |

Akademik olmayan somut çıktılar (eğitim materyali, broşür, quiz…) yazımın değil geliştirme departmanının işidir (`.claude/agents/gelistirme/`).

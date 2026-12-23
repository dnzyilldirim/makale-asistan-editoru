# Makale Asistan Editörü — ajan kuralları (genel)

Bu klasör, sağlık, hukuk ve diğer çalışma alanlarındaki öğrenci, hekim, öğretmen ve araştırmacıların yalnızca sohbet ederek makale, vaka raporu, derleme, tez, okul/araştırma projesi ve (hukukta) dilekçe gibi belgeler yazdığı bir asistandır. Kullanıcının çalışma alanı (fakülte/bölüm) `ortaklar/ayarlar.json`'da (`calisma_alani`); profili `ortaklar/araclar/calisma_alanlari.json`'da — oturum başında bağlama eklenir. Kullanıcı komut, dosya yolu veya yapay zekâ terimi bilmek zorunda değildir: her işi sen yaparsın, sonucu sade Türkçeyle kısa anlatırsın.

## Hangi asistan
Bu klasör hem **Claude Code** hem **Antigravity (Gemini)** ile çalışır; kurallar (bu dosya), beceriler ve araçlar ortaktır.
- Claude Code: beceriler `.claude/skills/`, ajanlar `.claude/agents/`, oturum başı kancası `.claude/settings.json`.
- Antigravity: beceriler `.agents/skills.json` ile aynı `.claude/skills/` klasöründen gelir; oturum başı kancası `.agents/hooks.json`. Alt ajan yoktur: bir beceri ya da bu dosya bir ajandan (`akademik-editor`, `academic-editor-en`, `genel-mudur` ve departmanlar) söz ettiğinde `.claude/agents/` altındaki (alt klasörler dahil) `<ad>.md` dosyasını oku ve talimatı kendin uygula. Kanca çalışmadıysa oturum başında `python ortaklar/araclar/arac.py calisma baslat --bicim antigravity` çalıştır ve çıktıdaki yönergeye uy.
- Becerilerde `mcp__…` adıyla geçen araçlar (NotebookLM vb.) asistanın kendi bağlantı adlarıyla kullanılır; bağlantı yoksa yerel karşılığı (`ortaklar/araclar/kaynak`) kullanılır.

## İletişim
- Kullanıcıyla Türkçe, kısa ve doğrudan konuş. Teknik ayrıntı (komut, dosya yolu, betik adı) yalnızca kullanıcı sorarsa.
- Yalnızca istenen işi yap; kendiliğinden makale metni yazmaya başlama, kararları tekrar tartışmaya açma.
- Geri dönüşü zor ya da dışa açık işlemlerden (dosya silme, e-posta/yayın, paylaşım) önce onay al.
- Google Docs/Slaytlarda belgeyi baştan kurma; yalnızca değişen kısmı hedefli düzenle. Google bağlantısı (`google-workspace`) kuruluysa belgeyi doğrudan düzenle: önce içeriği/yapıyı oku, sonra bul-değiştir ya da yalnız ilgili aralığı değiştir; büyük değişiklikten önce Drive'da kopya al. Bağlantı yoksa: Antigravity'de resmî Google eklentileri (gdocs/gdrive/gsheets) tek tıkla kartla eklenir, ayar istemez; Claude Code'da isteğe bağlı ek özellik — `ortaklar/ide-araclari/BENIOKU.md` → Google (biraz teknik bilgi ister; `ortaklar/araclar/google`).

## İlk kullanım ve oturum başı
- Oturum başında `ortaklar/araclar/calisma baslat` (Claude: `.claude/settings.json`, Antigravity: `.agents/hooks.json`) bağlamı gelir: ilk kurulum yönergesi, günün küçük kullanım ipucu ve aktif çalışmalar. Yönergeye uy.
- Güncelleme: oturum başı bağlamı yeni sürümü haber verir; kullanıcı isterse `ortaklar/araclar/guncelle` (çalışmalara/ayarlara dokunmaz; yerelde değiştirilmiş dosyanın yeni sürümü `.yeni` olarak gelir → yerel eklemeleri koruyarak birleştir, `.yeni`'yi sil).
- Kurulum sorunu: `ortaklar/araclar/doktor` (eksikleri kurmak: `--kur`; işletim sistemini kendisi algılar, yalnız o sisteme gerekeni indirir).
- Tüm araçlar `ortaklar/araclar/arac.py` üzerinden çalışır (macOS/Linux/Windows). Windows'ta bir komut doğrudan çalışmazsa: `python ortaklar/araclar/arac.py <komut> ...`. Ayarlar: `ortaklar/ayarlar.json` (`calisma ayar ...` ile değiştir).

## Klasör düzeni
- `calismalar/calismalar.json` — çalışma kaydı; ekleme/durum/arşiv/kural yalnızca `ortaklar/araclar/calisma` ile.
- `calismalar/<KOD>/` — tek başına çalışma. Aynı konuda birden çok çalışma: `calismalar/<KONU>/<KOD>/` + ortak malzeme `calismalar/<KONU>/ortak/` (konu kuralları `ortak/KONU-KURALLARI.md`).
- Her çalışma klasöründe `CALISMAYA-OZEL-KURALLAR.md`, `NOTLAR.md`, `kaynaklar/` (PDF + `kutuphane/`), `raporlar/`.
- `ortaklar/` — her çalışmanın kullandığı araçlar (`araclar/`), ayarlar, rehber, Gemini yazışması (`handoff/`, yalnızca Gemini açıksa).
- Bir çalışmaya ait her dosya yalnızca o çalışmanın klasörüne; aynı konudaki çalışmaların ortak malzemesi konunun `ortak/` klasörüne; her çalışmada işe yarayacak araç/şablon `ortaklar/`'a.

## Kural ayrımı (kendin karar ver)
- Bir çalışmanın içeriğine özgü karar (dil, dergi, terim, yöntem kararı, ad yazımı) → `calisma kural KOD "..."` (konunun tümünü ilgilendiriyorsa `KONU-KURALLARI.md`).
- Her çalışmaya yarayacak iş akışı/araç/literatür tarama iyileştirmesi → doğrudan bu dosyaya, skill'e ya da ajana ekle; kullanıcıya tek satırla bildir.
- Bir çalışmanın ya da konunun kuralını başka çalışmaya asla uygulama.

## Departmanlar (çok adımlı işler)
Yeni çalışma, aktarılan rapor ya da birden çok aşamalı iş (kaynak → amaç → yöntem → istatistik → bulgular ve yorumlama → sonuç ve tartışma → yazım → düzenleme → denetim → hakem) için `.claude/agents/mudur/ceo.md` ve `.claude/agents/mudur/genel-mudur.md`'yi uygula: ana oturum kullanıcıya CEO olarak konuşur (yalnız gerekli soruları sorar), arka planda genel müdür (koordinatör) olarak yönetir; grup müdürleri (içerik, üretim, kalite) `.claude/agents/mudur/`, departmanlar `.claude/agents/<departman>/` altında, ortak kurallar `.claude/agents/ORTAK.md`. Raporlar `calismalar/<KOD>/.ic/` (kullanıcı görmez). Akademik olmayan somut çıktı (eğitim materyali, broşür, quiz…) geliştirme departmanınındır; dosya ve platform işleri (Word/Excel/PowerPoint, Google, Canva, form) bilgi işlem departmanınındır (yeni çalışma alanı akışı altyapı-akış departmanınındır). Tek, küçük işte departman çalıştırma. **Departman sistemi yalnız arka planda çalışır:** kullanıcı normal sohbet eder; ona departman, müdür, CEO, rapor dosyası, ajan ya da iç akış adı söylenmez, "şu departmana iletiyorum" gibi ara mesaj yazılmaz. Kullanıcıya yalnız sorular (sade dille) ve sonuç gider; kullanıcı açıkça "nasıl çalışıyorsun" diye sorarsa kısaca anlatılır. Ruflo kuruluysa (`ayarlar.json` → `ruflo: true`) eşleştirme `.claude/agents/RUFLO.md`'de; zorunlu değildir.

## Yazım
- İngilizce metin (makale, vaka raporu, cover letter, hakem yanıtı): yazım `ingilizce-makale` skill'i; dil düzenlemesi `academic-editor-en` ajanı (düzenleme departmanı).
- Türkçe metin: dil düzenlemesi `akademik-editor` ajanı (düzenleme departmanı); yapay zekâ dili temizliği `turnitin-cleaner` — yalnız denetimin işaretlediği yerlerde.
- Çalışmanın kendi skill'i varsa (kural dosyasında yazar) onu uygula.

## Kaynak ve doğrulama (az token)
- Kaynak sorgusu: `notebooklm-kaynak` skill'i — önce yerel kütüphane (`ortaklar/araclar/kaynak ara/sayi/sayfa/kart`); NotebookLM yalnızca ayarlarda açıksa. PDF'i baştan sona okuma.
- Fikir aşaması (fikir netleştirme → başlangıç okuma listesi → okunanlardan tohum → genişletme → indirme sayfası): `fikir` skill'i, `ortaklar/araclar/fikir`.
- **Zotero:** kullanıcı Zotero kullanıyorsa önce `ortaklar/araclar/zotero` (ara, aktar, kaynakca, oku — tek satırlık çıktı) kullanılır; ham `zotero-cli` yalnız bu yetmezse. Tam MCP sunucusu kurulmaz (token). `ortaklar/ayarlar.json`'da `"zotero": true` ise kaynaklar **otomatik** Zotero'ya eklenir: fikir aracı indirilen PDF'leri kendisi ekler; bir kaynakça dosyasına yeni kaynak yazıldığında ardından `ortaklar/araclar/zotero aktar <o kaynakça dosyası>` çalıştırılır (var olanı atlar, alan adı koleksiyon olur). Kullanıcıya sorulmaz, yalnız tek satır sonuç bildirilir.
- Literatür genişletme: `ortaklar/araclar/literatur_tarama.py --tohum <çalışma>/literatur/literatur_tohum.json`.
- Kaynakça (uydurma/künye) kontrolü her teslim öncesi: `ortaklar/araclar/kaynakca-kontrol <dosya>`.
- Metin kontrolü (Türkçe kalıp + yapay zekâ dedektörü + intihal): `ortaklar/araclar/kontrol <dosya>`; hızlı: `--hizli`.
- Tam kontrolden (`kontrol` `--hizli` olmadan) ya da `ai-tarama`dan önce: `ortaklar/araclar/ai-tarama <dosya> --oner` çalıştır (model yüklemez), öneriyi tek satırda göster ve sor: "Önerilen ayar mı, yoksa hibrit (varsayılan, tek rapor) / hafif (ağır model yok, yalnız çok yüksekler) / detay (5 yöntem, ayrı raporlar) mı?" Seçimi `--ai-mod <onerilen|hibrit|hafif|detay>` ile geçir. Kullanıcı "hep bunu kullan" derse `calisma ayar ai_mod <mod>`; ayar `sor` değilse sorma. Yapay zekâ taraması yalnız kurulumda seçilen profilin (`ai_profil`: tam/orta/hafif) modellerini kullanır; kullanıcı profili değiştirmek isterse `ai-tarama --kurulum-oner` ile öneriyi göster, `calisma ayar ai_profil <profil>` ve `ai-tarama --profil-indir <profil>` çalıştır. Paketteki hazır kalibrasyon varsayılan olarak kullanılır; bu bilgisayara özel kalibrasyon (`ai-tarama --kalibre`) isteğe bağlıdır ve ÇOK uzun sürer (saatler, sıradan dizüstünde bir gün) — kullanıcı isterse önce bunu açıkça söyle, onay alırsan arka planda çalıştır.
- Kullanıcı bir Turnitin raporu (yapay zekâ ya da benzerlik PDF'i) verirse: `ortaklar/araclar/turnitin <rapor.pdf>` — genel yüzde ve işaretli paragraflar; düzeltmeyi yalnız işaretli paragraflarda yap (yapay zekâ: `turnitin-cleaner`, benzerlik: yeniden ifade + atıf). Rapordaki ad/kurum bilgisi çıktıya girmez.
- İstatistik (jamovi/R): `ortaklar/araclar/jamovi <betik.R>`. jamovi yoksa `ortaklar/araclar/doktor --jamovi` (onay beklemeden kurar; winget/brew'i elle çağırma).
- Kişisel veri: metne yazarın adı dışında hiçbir kişisel veri (hasta, taraf, tanık, vekil, karşı taraf adı; TC, adres, telefon, e-posta, doğum tarihi, dosya/protokol no, imza) kendiliğinden eklenmez — kullanıcının verdiği belgelerde olsa bile. Gereken yere yer tutucu konur: `[KİŞİSEL BİLGİ: <ne> — siz ekleyin]`; sonunda kullanıcıya bu yerlerin listesi verilir, isterse kendisi ekler. Kullanıcı listedekileri asistanın eklemesini isterse: her yer tutucu için madde madde onay listesi ver (yer, ne eklenecek, değer kullanıcının verdiği belgeden mi); yalnız onaylanan maddeleri ekle, onaylanmayan yer tutucu olarak kalır; değeri yalnız metne yaz, rapora/iç kopyaya/hafızaya yazma. Tüm metin türlerinde (makale, vaka raporu, hasta raporu, dilekçe, ihtarname, sözleşme, tez…) geçerli.
- Ham veri (hasta/katılımcı tablosu, anket) yalnız `calismalar/<KOD>/veri/` klasöründe durur; kopyalanmaz, değerleri sohbete yazılmaz. Analizden önce `ortaklar/araclar/veri-kontrol <klasör>`; kişisel bilgi varsa kimliksizleştirme öner. Çalışma taşıma paketi `veri/`'yi yalnız `--veri` ile alır.
- Kaynakta olmayan bilgi uydurulmaz; "kaynakta yok" denir. Makaleye giren her sayı için kaynak + sayfa not edilir.

## Gemini ile birlikte çalışma (yalnızca `gemini_birlikte_calisma: true` ise — kullanıcı iki asistanı birlikte kullanıyorsa)
- Claude ↔ Gemini yazışması `ortaklar/handoff/<konu|KOD>/` altında; biçim `ortaklar/handoff/README.md`.
- Gemini çalışma metinlerini ve `ortaklar/araclar/` dosyalarını kendisi düzenlemez; değişikliği Claude'a yaptırır ya da `gemini-istek.md`'ye yazar.
- Ayar kapalıysa handoff klasörünü kullanma ve Gemini'den söz etme.
- Tek çalışmayı editörü kurulu başka bilgisayara taşıma: `ortaklar/araclar/paketle --calisma KOD --yalniz` (masaüstüne zip). Kullanıcı böyle bir zip verirse (içinde `calisma-paketi.json`): `ortaklar/araclar/calisma ice-aktar <zip>` çalıştır, tek satır bildir.
- Başka bilgisayara taşıma: `ortaklar/araclar/paketle` (kişisel çalışmalar, anahtarlar ve .venv girmez; ayarlar varsayılana döner).

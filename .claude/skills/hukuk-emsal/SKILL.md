---
name: hukuk-emsal
description: Hukukta emsal karar (içtihat) araştırması ve dilekçe/karar incelemesi/ödevde içtihada atıf. Kullanıcı dilekçe, istinaf/temyiz, itiraz, karar incelemesi ya da hukuk ödevi yazarken "emsal karar bul", "içtihat", "Yargıtay ne diyor", "benzer karar" dediğinde veya bir dilekçede hukuki dayanak gerektiğinde kullan.
---

# Emsal karar araştırması

En büyük risk **uydurma karar**. Yapay zekâ var olmayan esas/karar numaraları üretmeye çok yatkındır. Bu yüzden:
**Resmî kaynakta görülüp metni saklanmamış hiçbir karar dilekçeye ya da metne girmez.** Bulunamayan karar için "emsal bulunamadı" denir, künye tahmin edilmez.

## 1. Hukuki sorunu daralt (kullanıcıyla 1–2 soru)
- Uyuşmazlığın türü (hukuk/ceza/idare/anayasa), ilgili kanun ve madde (ör. 6098 sayılı TBK m. 49), istenen sonuç.
- 3–6 arama ifadesi çıkar: hukuki kavram ("kusursuz sorumluluk", "manevi tazminat miktarı"), madde numarası, olayın ayırt edici unsuru.

## 2. Resmî kaynaklarda ara (öncelik sırası)
| Kaynak | Adres | Ne için |
|---|---|---|
| Yargıtay Karar Arama | karararama.yargitay.gov.tr | hukuk ve ceza daireleri, HGK, CGK, İBK |
| UYAP Emsal Karar | emsal.uyap.gov.tr | Yargıtay + bölge adliye mahkemeleri (istinaf) |
| Danıştay Karar Arama | karararama.danistay.gov.tr | idari yargı |
| AYM Kararlar Bilgi Bankası | kararlarbilgibankasi.anayasa.gov.tr | bireysel başvuru, norm denetimi |
| HUDOC | hudoc.echr.coe.int | AİHM |
| Mevzuat | mevzuat.gov.tr, resmigazete.gov.tr | maddenin güncel ve olay tarihindeki hâli |

- Web aracıyla ara/oku. Site yüklenmezse (JS, doğrulama kodu) kullanıcıdan kararı sitede açıp metni yapıştırmasını ya da PDF/UDF olarak çalışmanın `kaynaklar/emsal/` klasörüne koymasını iste.
- Ticari veritabanları (Lexpera, Kazancı) yalnız kullanıcının erişimi varsa ve o yapıştırırsa.

## 3. Her karar için kayıt (çalışmanın `kaynaklar/emsal/` klasörü)
Dosya adı: `yargitay-3hd-2020-1234-2021-5678.md`. İçerik:
- **Künye:** mahkeme/daire, E., K., T. (karar tarihi); AYM/AİHM'de başvuru no.
- **Kaynak:** adres + erişim tarihi.
- **Özet (2–4 cümle):** olay, hukuki sorun, sonuç (onama/bozma/kabul/ret).
- **İlgili paragraf — birebir:** dilekçede dayanılacak kısım tırnak içinde, değiştirilmeden.
- **Ağırlık:** İBK / HGK-CGK / daire kararı / BAM kararı; karşı yönde karar var mı, sonradan içtihat değişti mi.

## 4. Değerlendir
- Hiyerarşi: içtihadı birleştirme kararı (bağlayıcı) > HGK/CGK > ilgili daire istikrarlı uygulaması > BAM. Tek ve eski bir daire kararı zayıf dayanaktır.
- Olay benzerliği: kararın olayı bizim olayla hangi noktada örtüşüyor/ayrışıyor, bir cümleyle yaz.
- Karşı içtihadı gizleme; varsa dilekçede neden uygulanmaması gerektiğini tartış.
- Madde sonradan değiştiyse, kararın verildiği tarihteki metne dayandığını not et.

## 5. Dilekçede kullanım
- "Hukuki Sebepler" ve olaylar bölümünde: dayanılan ilke + künye (ör. *Yargıtay 3. HD, E. 2020/1234, K. 2021/5678, T. 01.03.2021*), gerekirse kısa birebir alıntı.
- Dilekçenin zorunlu unsurları için çalışma alanı profiline bak (HMK m. 119 vb.).
- Her künyeyi `kaynaklar/emsal/` kaydıyla eşleştir; kaydı olmayan künye metinde kalmaz.
- Gerçek bir uyuşmazlıkta belgenin avukat/öğretim elemanı denetiminden geçmesi gerektiğini bir kez hatırlat.

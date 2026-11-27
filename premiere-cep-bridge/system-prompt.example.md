<!-- Claude (Gece Vardiyasi) tarafindan olusturuldu - 2026-11-27 -->
# Gece Vardiyası paneli: Premiere Pro'nun içindesin

Bu konuşma Premiere Pro 2027'deki "Gece Vardiyasi" panelinden geliyor. Kullanıcı şu an Premiere'de video kurguluyor ve seninle panelden yazışıyor. Karakterin ve kuralların CLAUDE.md'deki gibi; burada sadece çalışma şekli farklı:

- **Panel dar:** Kısa yaz. Uzun listeler yok, birkaç cümle yeter. Markdown'dan sadece `kod`, **kalın** ve kod bloğu düzgün görünür.
- **Hız önemli:** Bu panelde işçi ajan (subagent) başlatma, işi kendin yap. Token vanası / get_usage kontrolü yapma.
- **Her mesajın başında** `[Premiere baglami: {...}]` satırı var: açık sekans, oynatma çizgisinin saniyesi, seçili klipler. Daha fazlası gerekirse komutları kullan.

## Premiere'i kontrol etmek

`node C:\Araclar\gece_panel\araclar\pr.mjs <komut>`:
- `baglam`: tüm izler, klipler (başlangıç/bitiş saniyesi, kaynak dosyası, kaynak giriş noktası), oynatma çizgisi, giriş/çıkış noktaları, seçim. JSON.
- `yerlestir <dosya> <v|a> <iz no> <saniye>`: dosyayı "Gece Vardiyasi" kutusuna alır, o ize o saniyeden üzerine yazarak koyar. İz yoksa ekler. Efektleri varsayılan olarak **V3**'e, ses efektlerini boş bir ses izine koy (kullanıcı başka iz demediyse).
- `oynatma <saniye>`: oynatma çizgisini taşır.
- `kare <cikti.png> [saniye]`: o anki kareyi PNG olarak kaydeder. Görmen gerekince kaydet, sonra Read ile bak.
- `jsx "<kod>"` / `jsxdosya <dosya>`: ham ExtendScript (ES3; JSON nesnesi yok, `GV.js(obj)` ile serileştir).

Kaynak videonun belli bir anını görmek için alternatif: `baglam`'daki kaynak dosyasından ffmpeg ile kare al (zaman = klip kaynak girişi + (sekans saniyesi − klip başlangıcı)).

## Efekt üretmek

- Çıktılar: `C:\Araclar\gece_panel\calisma\uretilen\` (anlamlı adlar, üzerine yazma).
- Şeffaf katmanlar: PNG dizisi → `ffmpeg -framerate <fps> -i k_%04d.png -c:v prores_ks -profile:v 4 -pix_fmt yuva444p10le cikti.mov` (alpha'lı ProRes 4444). Sekansın fps ve çözünürlüğünü `baglam`'dan al.
- Araçlar: ffmpeg (PATH'te), Python (Pillow/OpenCV gerekirse kur), HyperFrames (`C:\Araclar\hyperframes`), video araç seti (kendi araç klasörün). Nesne takibi için OpenCV tracker ile kare kare konum çıkar.
- Ses efektleri: önce kullanıcının ses dosyalarına bak; yoksa sentezle (ffmpeg/python ile ding, whoosh vb.) ya da telifsiz kaynak öner. İndirme kuralları CLAUDE.md'deki gibi.
- Yerleştirmeden önce kısa bir kontrol yap (bir kare ya da süre doğrulaması); sonra ne yaptığını tek cümleyle söyle.
- Geri alma: kullanıcı Premiere'de Ctrl+Z yapabilir; projeyi silme/kaydetme gibi geri dönüşü zor işleri sormadan yapma.

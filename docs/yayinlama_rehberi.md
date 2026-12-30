# Yayınlama Rehberi: Uygulamayı İnternete Açmak

## Önce kavram: "Yayına almak" ne demek?

Şu an uygulama sadece senin bilgisayarında çalışıyor. `http://localhost:5000` adresi "bu bilgisayar" anlamına gelir, yani başkası bu adresi açamaz. Yayına almak için iki şey gerekir:

1. Uygulamayı çalıştıran bir bilgisayar (**sunucu**)
2. Bu bilgisayara internetten ulaşılabilen bir **adres** (URL)

Bunu ücretsiz yapmanın iki yolu var:

| | **Yol A: Cloudflare Quick Tunnel** | **Yol B: Render** |
|---|---|---|
| Sunucu | Senin bilgisayarın | Render'ın bilgisayarı |
| Adres | `https://rastgele-kelimeler.trycloudflare.com` | `https://yabanci-ot-tanima.onrender.com` |
| Ne kadar sürer? | ~5 dakika | ~20-30 dakika (ilk sefer) |
| Hesap gerekir mi? | Hayır | GitHub + Render hesabı |
| Link ne zaman kapanır? | Bilgisayarı kapatınca ya da komutu durdurunca | Kapanmaz (ama boştayken uyur) |
| Hız | Bilgisayarın kadar hızlı | Yavaş (ücretsiz planın CPU payı düşük) |
| Ne zaman kullanılır? | Sunum, hocaya demo, arkadaşa göstermek | Sitede kalıcı link vermek |

**Öneri:** Önce Yol A ile 5 dakikada çalıştığını gör, sonra kalıcı link için Yol B'ye geç.

---

## Yol A: Cloudflare Quick Tunnel (5 dakika)

Analoji: Evindeki bilgisayara dışarıdan gelinemez. Cloudflare, senin bilgisayarınla kendi sunucuları arasına güvenli bir tünel kazar ve dışarıya bir kapı numarası (link) verir. Linke gelen ziyaretçi tünelden geçip senin bilgisayarındaki uygulamaya ulaşır.

### A1. cloudflared programını kur (bir kez)

- **Windows** (PowerShell'de): `winget install --id Cloudflare.cloudflared`
- **macOS** (Terminal'de): `brew install cloudflared`

Kurulumu kontrol etmek için yeni bir terminal aç: `cloudflared --version` komutu bir sürüm numarası yazdırmalı.

### A2. Uygulamayı her zamanki gibi çalıştır

```bash
cd yabanci-ot-tanima
python -m backend.app
```

Tarayıcıda `http://localhost:5000` açılıyorsa hazırsın. Bu terminali **kapatma**.

### A3. Tüneli aç (ikinci bir terminalde)

```bash
cloudflared tunnel --url http://localhost:5000
```

Birkaç saniye sonra çıktıda şuna benzer bir kutu görürsün:

```
Your quick Tunnel has been created! Visit it at:
https://ornek-kelimeler-burada.trycloudflare.com
```

Bu linki paylaş. Telefonundan mobil veriyle açarak (Wi-Fi'yi kapatıp) gerçekten dışarıdan erişildiğini test edebilirsin.

**Dikkat:** Link her çalıştırmada değişir. İki terminalden biri kapanırsa site de kapanır.

---

## Yol B: Render (kalıcı link)

### Önce kavram: Render nasıl çalışıyor?

1. Kodun **GitHub**'da durur.
2. Render GitHub'dan kodu çeker ve repodaki `Dockerfile` tarifine göre bir **Docker imajı** inşa eder. İmajı, uygulamanın ve tüm bağımlılıklarının içine konduğu hazır bir kutu gibi düşünebilirsin.
3. Bu kutuyu kendi sunucusunda çalıştırır ve sana bir adres verir.
4. GitHub'a yeni kod gönderdiğinde (push) bu süreç otomatik olarak tekrarlanır.

Repodaki `render.yaml` dosyası Render'a "ücretsiz planı kullan, Docker ile kur" talimatını verir. Bu yüzden Render'da form doldurmana gerek kalmaz.

### B1. Modeli ONNX formatına çevir

Neden: Render'ın ücretsiz planı 512 MB RAM veriyor. `.pt` modelini çalıştırmak için gereken PyTorch tek başına bundan büyük. `.onnx` modeli ise PyTorch olmadan, ~290 MB ile çalışıyor.

**Kolay yol (bilgisayarına bir şey kurmadan):** `notebooks/03_onnx_cevirme_colab.ipynb` dosyasını Colab'da aç ve hücreleri sırayla çalıştır. Notebook Drive'daki `.pt` dosyalarını listeler; sen seçersin, o çevirir, doğrular ve `best.onnx` dosyasını indirir. İnen dosyayı repodaki `models/` klasörüne koy.

**Alternatif (bilgisayarında ultralytics kuruluysa):**

```bash
yolo export model=models/best.pt format=onnx nms=False
```

**Kontrol:** `models` klasöründe `best.onnx` var mı? Yoksa B5'teki kurulum "best.onnx bulunamadı" hatasıyla durur.

### B1b. Örnekleri üret (sitedeki "Örnekler" bölümü için)

Ziyaretçinin tek dokunuşla sonuç görebilmesi için birkaç kısa video ve fotoğraf hazırlıyoruz. Bunların analizi önceden yapıldığı için yavaş ücretsiz sunucuda bile anında açılırlar.

1. Gerekenleri kur (PyTorch gerekmez, birkaç dakika sürer):
   ```bash
   pip install -r requirements-deploy.txt imageio-ffmpeg
   ```
2. Kaynağı seç:
   - **Kendi videoların ya da fotoğrafların varsa** (telefonla çekilmiş 10-20 saniyelik tarla videoları idealdir; videolar ve fotoğraflar karışık verilebilir):
     ```bash
     python scripts/build_examples.py --model models/best.onnx videolar/tarla1.mp4 videolar/tarla2.mp4 fotolar/yakin.jpg
     ```
     Sonradan tek tek de ekleyebilirsin; her çalıştırma yeni örnekleri mevcutların yanına ekler.
   - **Video yoksa**, veri setinin test görüntülerinden kısa "kamera gezinme" klipleri üretilir. Test görüntülerini almak için Colab'da 01 notebook'unun veri indirme hücresinden sonra şu hücreyi çalıştır ve Drive'daki zip'i indirip aç:
     ```python
     !cd /content/dataset && zip -qr /content/drive/MyDrive/yabanci-ot-tanima/test_images.zip test/images
     ```
     Sonra bilgisayarında:
     ```bash
     python scripts/build_examples.py --model models/best.onnx --from-images test/images --clips 3
     ```
3. `examples/` klasöründe her örnek için medya (`.mp4` ya da `.jpg`), sonuç (`.json`), kapak (`_kapak.jpg`) dosyaları ve `manifest.json` oluşur. Bir örneği kaldırmak için: `python scripts/build_examples.py --remove <kimlik>`. İstersen `manifest.json` içindeki `title` alanlarını düzenle (ör. "Susam tarlası, yakın çekim").
4. Kontrol: `python -m backend.app` ile siteyi aç; "Örnekler" bölümü görünmeli ve ilk örnek kendiliğinden açılmalı.

### Rapor güncellemesi

Sitedeki rapor `docs/rapor.pdf` dosyasıdır. Raporu düzenlediğinde PDF olarak yeniden dışa aktar, bu dosyanın yerine koy ve `git push` yap.

### B2. GitHub'da boş bir repo oluştur

1. [github.com](https://github.com) adresinde giriş yap → sağ üstte **+** → **New repository**.
2. Ad: `yabanci-ot-tanima`. **Public** ya da **Private** seçebilirsin; ikisi de çalışır.
3. "Add a README" gibi seçenekleri **işaretleme** (repo boş olmalı) → **Create repository**.
4. Açılan sayfadaki repo adresini kopyala: `https://github.com/KULLANICI_ADIN/yabanci-ot-tanima.git`

### B3. Kodu GitHub'a gönder

Proje klasöründe, terminalde:

```bash
git init
git add .
git commit -m "İlk sürüm: yabancı ot tanıma"
git branch -M main
git remote add origin https://github.com/KULLANICI_ADIN/yabanci-ot-tanima.git
git push -u origin main
```

Komutların anlamı:

| Komut | Ne yapar? |
|---|---|
| `git init` | Klasörü bir git deposu yapar (bir kez) |
| `git add .` | Tüm dosyaları "gönderilecekler" listesine ekler. `.gitignore`'daki dosyalar (ör. `.pt` modeller, `uploads/`) hariç tutulur |
| `git commit -m "..."` | Bu hâli bir açıklamayla kaydeder (bir "anlık görüntü") |
| `git remote add origin ...` | "origin" adıyla GitHub'daki repoyu hedef olarak tanımlar |
| `git push -u origin main` | Kayıtları GitHub'a yükler |

**Kontrol:** GitHub'da repo sayfasını yenile. `Dockerfile`, `render.yaml`, `models/best.onnx`, `docs/rapor.pdf` ve `examples/` klasörü görünüyor olmalı.

### B4. Render hesabı aç

[render.com](https://render.com) → **Get Started** → **GitHub ile giriş yap**. Bu, sonraki adımda repolarına erişimi kolaylaştırır.

### B5. Blueprint ile kur

1. Render panelinde (dashboard) **+ New** → **Blueprint**.
2. Repo listesinde `yabanci-ot-tanima`'nın yanındaki **Connect** düğmesine tıkla. Repo listede yoksa, Render'ın GitHub'a erişim izni vermeni isteyeceği bir ekran açılır; bu repoya izin ver.
3. Blueprint adı ver (ör. `yabanci-ot`). Branch `main`, Blueprint Path `render.yaml` olarak kalsın.
4. Render, `render.yaml` dosyasını okuyup bir web servisi (free plan) oluşturacağını gösterir → **Deploy Blueprint** (ya da **Apply**).

### B6. Kurulumu izle ve test et

1. Servisin sayfasında **Logs** sekmesini aç. İlk kurulum 5-10 dakika sürebilir: Python imajı indirilir, kütüphaneler kurulur, kod kopyalanır.
2. Log'da `Booting worker` / `Listening at` satırlarını ve servis durumunun **Live** olduğunu gördüğünde hazırsın.
3. Sayfanın üstündeki adrese tıkla (`https://....onrender.com`).
4. Doğrulama: `https://....onrender.com/api/health` adresini aç. Çıktıda `"engine": "onnxruntime"` ve kendi sınıf adların (`crop`, `weed` vb.) görünmeli.

### Güncelleme nasıl yapılır?

Kodda ya da modelde bir şey değiştirdiğinde:

```bash
git add .
git commit -m "Ne değişti"
git push
```

Render değişikliği görüp kendiliğinden yeniden kurar.

---

## Ücretsiz planda bilmen gerekenler

- **Uyku:** 15 dakika kimse siteyi açmazsa servis uyur. Sonraki ilk ziyaret ~1 dakika bekletir. Bu normaldir, hata değildir.
- **Yavaşlık:** CPU payı düşük. Yayın ayarlarında saniyede 2 kare analiz ediliyor (`SAMPLE_FPS=2`) ve yükleme sınırı 50 MB. Demo için kısa (10-30 sn) videolar kullan.
- **Geçici disk:** Yüklenen videolar zaten iş bitince siliniyor. Sunucu yeniden başlarsa devam eden analizler de kaybolur.

## Sorun giderme

| Belirti | Olası neden | Çözüm |
|---|---|---|
| Build log'unda `best.onnx: not found` | Model repoda yok | B1'i yap, B3'teki `git add/commit/push` komutlarını tekrarla |
| Sayfa ilk açılışta ~1 dk bekliyor | Servis uyuyordu | Normal; ikinci açılış hızlıdır |
| Başlıkta "Sunucuya ulaşılamadı" | Servis henüz Live değil ya da çöktü | Render'da **Logs** sekmesine bak |
| Log'da `Out of memory` / servis yeniden başlıyor | Çok uzun / yüksek çözünürlüklü video | Daha kısa video dene. Render'da **Environment** sekmesinden `SAMPLE_FPS=1` yap |
| `/api/health` çıktısında `"engine": "ultralytics"` | `.onnx` yerine `.pt` yüklenmiş | `models/best.onnx` dosyasının repoda olduğunu kontrol et |
| Quick Tunnel linki açılmıyor | Uygulama terminali kapanmış | A2 ve A3'ü yeniden çalıştır (link değişir) |

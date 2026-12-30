# Yabancı Ot Tanıma — Web Tabanlı Video Analizi

Kullanıcı bir tarla videosu ya da fotoğrafı yükler veya telefonunun kamerasıyla çeker. Sistem fotoğrafı ya da videonun karelerini tarar ve yabancı otları tespit eder (object detection). Sonuç kutular hâlinde görüntünün üzerinde gösterilir ve bir özet tabloyla raporlanır. Sitede ayrıca analizi önceden yapılmış **örnek kesitler** vardır; tıklandığında sonuç beklemeden açılır.

- **Model:** YOLO26n, COCO ağırlıklarından ince ayar (50 epoch, 640 px)
- **Veri seti:** [Crop and Weed Detection Dataset](https://universe.roboflow.com/indian-institute-of-information-technology-kancheepuram/crop-and-weed-detection-jqdh6) (Roboflow Universe, CC BY 4.0; susam ekini, `crop` / `weed`)
- **Sonuç (doğrulama, 260 görüntü):** mAP50 0,866 · mAP50-95 0,567 · kesinlik 0,839 · duyarlılık 0,804
- **Rapor:** [`docs/rapor.pdf`](docs/rapor.pdf) (sitede üst çubuktaki "Raporu aç / İndir")

![Mimari](assets/mimari.svg)

Sistem iki ayrı fazdan oluşur:

1. **Eğitim (bir kez, Google Colab):** Hazır etiketli bir veri setiyle YOLO26 modeli ince ayardan geçirilir (fine-tuning). Çıktı, birkaç MB'lık `best.pt` dosyasıdır. Gigabaytlarca veri senin bilgisayarına hiç inmez.
2. **Kullanım (web uygulaması):** Flask sunucusu bu modeli yükler ve yüklenen her videoyu analiz eder.

---

## Klasör yapısı

```
yabanci-ot-tanima/
├── backend/
│   ├── app.py         # Flask: REST uç noktaları + statik dosyalar
│   ├── jobs.py        # Arka plan iş kuyruğu (upload → işle → sonuç)
│   ├── detector.py    # Video analizi: Ultralytics (.pt) veya ONNX Runtime (.onnx) motoru
│   └── config.py      # Tüm ayarlar (ortam değişkenleriyle değiştirilebilir)
├── frontend/
│   ├── index.html     # Tek sayfa: görüntü alanı, sayaç, kamera/dosya, örnekler, özet
│   ├── app.js         # XHR yükleme + polling + canvas'a kutu çizimi
│   ├── style.css      # Mobil öncelikli düzen
│   └── fonts/         # Schibsted Grotesk (OFL lisanslı, Türkçe karakter destekli)
├── notebooks/
│   ├── 01_veri_ve_egitim_colab.ipynb   # Colab'da veri indirme + eğitim
│   ├── 02_model_iyilestirme_colab.ipynb
│   └── 03_onnx_cevirme_colab.ipynb     # Drive'daki .pt → best.onnx (yayın için)
├── docs/
│   ├── rapor.pdf                       # Bildiri formatında rapor (sitede görüntülenir/indirilir)
│   └── yayinlama_rehberi.md            # Adım adım ücretsiz yayınlama
├── examples/          # Örnekler: video/fotoğraf + sonuç JSON + kapak (build_examples.py üretir)
├── scripts/
│   └── build_examples.py               # Video ve fotoğraf örneklerini üretir
├── models/            # best.pt (git'e girmez) / best.onnx (yayın için repoda)
├── Dockerfile, requirements-deploy.txt, render.yaml   # yayın dosyaları
├── uploads/           # geçici video dosyaları (iş bitince silinir)
├── tests/test_api.py
└── assets/mimari.svg
```

---

## Hızlı başlangıç

### 1) Uygulamayı yerelde çalıştır

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m backend.app            # http://localhost:5000
```

`models/best.pt` henüz yoksa sistem otomatik olarak genel `yolo26n.pt` modelini indirip kullanır. Bu model ot tanımaz (insan, araba gibi 80 genel sınıfı tanır), ama **hattın uçtan uca çalıştığını** test etmek için yeterli. Arayüzün üstünde bu durum bir uyarıyla gösterilir.

### 2) Modeli Colab'da eğit

1. `notebooks/01_veri_ve_egitim_colab.ipynb` dosyasını Colab'da aç (`Dosya → Not defteri yükle`).
2. Notebook'taki adımları sırayla izle: GPU seç → Roboflow API anahtarını Secrets'a ekle → veri setini seç → eğit.
3. İnen `best.pt` dosyasını `models/best.pt` konumuna koy ve sunucuyu yeniden başlat.

### 2b) Modeli iyileştir (isteğe bağlı)

`notebooks/02_model_iyilestirme_colab.ipynb` şu adımları içerir:

- Önceki modeli teşhis eder: sınıf bazında precision/recall değerleri ve öğrenme eğrisine bakarak "daha uzun eğitim işe yarar mı?" sorusunu cevaplar.
- En iyi güven eşiğini F1 eğrisinden hesaplar.
- Tek değişkenli deneyler çalıştırır (daha uzun eğitim, `s` modeli, `imgsz=960`) ve sonuçları CPU hızıyla birlikte karşılaştırır.
- Kendi videolarından modelin kararsız kaldığı kareleri seçip Roboflow'a yükler (hard example mining).

### 2c) Örnekleri üret (video ve fotoğraf)

Örneklerin sonuçları önceden hesaplanır. Bu sayede ziyaretçi tıkladığında, yavaş bir ücretsiz sunucuda bile sonuç anında açılır. Betik PyTorch gerektirmez:

```bash
pip install -r requirements-deploy.txt imageio-ffmpeg

# Videolar ve fotoğraflar karışık verilebilir; tür dosya uzantısından anlaşılır:
python scripts/build_examples.py --model models/best.onnx tarla1.mp4 tarla2.mov yakin_cekim.jpg

# Sonradan bir örnek daha eklemek: mevcutların YANINA eklenir, üzerine yazmaz
python scripts/build_examples.py --model models/best.onnx tarla3.mp4

# Video yoksa: veri setinin test görüntülerinden kısa "kamera gezinme" klipleri
python scripts/build_examples.py --model models/best.onnx --from-images test/images --clips 3

# Bir örneği kaldırmak (kimlik = dosya adından türetilen ad, ör. tarla1.mp4 -> tarla1)
python scripts/build_examples.py --remove tarla1
```

Her örneğin kimliği dosya adından gelir. Aynı dosyayı tekrar verirsen sadece kendi kaydı güncellenir; başka klasördeki aynı adlı dosya `-2` ekiyle ayrı kaydedilir. Çıktılar `examples/` klasörüne yazılır. Başlıkları `examples/manifest.json` içinde düzenleyebilirsin; betik tekrar çalıştığında düzenlediğin başlıkları korur.

### 3) Testler

```bash
pytest -q
```

Testler gerçek model yerine sahte bir dedektör kullanır, bu yüzden saniyeler içinde biter.

---

## Yayınlama (ücretsiz)

> Adım adım, ekran ekran anlatım için: **[docs/yayinlama_rehberi.md](docs/yayinlama_rehberi.md)**. Aşağısı kısa özettir.

İki çıkarım motoru var. Geliştirmede `.pt` + PyTorch (`requirements.txt`), yayında ise `.onnx` + onnxruntime (`requirements-deploy.txt`, PyTorch yok) kullanılır. Bunun nedeni bellek: PyTorch tek başına 512 MB'ı aşar, ONNX sürümü ise bir videoyu işlerken toplamda ~290 MB'ta kalır (ölçüldü).

### 0) Modeli ONNX'e çevir (bir kez)

```bash
yolo export model=models/best.pt format=onnx nms=False
# çıkan best.onnx dosyası models/ klasöründe olmalı
```

(Bilgisayarında ultralytics yoksa: `03_onnx_cevirme_colab.ipynb` bunu Colab'da yapıp dosyayı indirir.)

### A) 5 dakikada test linki: Cloudflare Quick Tunnel

Kendi bilgisayarında çalışan uygulamaya geçici bir `https://...trycloudflare.com` adresi verir. Hesap gerekmez.

```bash
python -m backend.app                              # 1. terminal
cloudflared tunnel --url http://localhost:5000     # 2. terminal → çıkan linki paylaş
```

Link, bilgisayarın açık ve komut çalıştığı sürece yaşar. Hızlı bir demo ya da ödev sunumu için idealdir.

### B) Kalıcı link: Render (Docker, ücretsiz plan)

1. `models/best.onnx` dosyasını repoya ekleyip GitHub'a gönder (`.gitignore` bu dosyaya izin verir).
2. [render.com](https://render.com) → **New → Blueprint** → repoyu seç. `render.yaml` ayarları otomatik okunur.
3. Kurulum bitince `https://yabanci-ot-tanima.onrender.com` gibi bir adres alırsın.

Ücretsiz planın kısıtları: 15 dakika istek gelmezse uyur ve ilk istekte ~1 dakikada uyanır. CPU payı düşük olduğu için analiz yavaştır; bu yüzden imajda `SAMPLE_FPS=2` ve `MAX_UPLOAD_MB=50` ayarlıdır.

### C) Alternatif: Hugging Face Spaces (Docker)

Aynı `Dockerfile` ile çalışır (port 7860 hazır). Yeni bir Space oluştururken SDK olarak **Docker** seç ve repo içeriğini yükle; Space'in `README.md` dosyasının en üstüne şunu ekle:

```yaml
---
title: Yabanci Ot Tanima
sdk: docker
app_port: 7860
---
```

Not: Hugging Face'in ücretsiz CPU donanımına erişim 2026 ortasından beri bazı hesaplarda kısıtlanmış görünüyor. Space başlamazsa Render'ı kullan.

---

## API

| Metot | Yol | Açıklama | Başarılı yanıt |
|---|---|---|---|
| GET | `/api/health` | Yüklü model ve sınıflar | 200 |
| POST | `/api/videos` | `multipart/form-data`, alan adı `video` | **202** + `{id, status}` |
| POST | `/api/images` | `multipart/form-data`, alan adı `image` (JPG, PNG, WEBP) | 200 + sonuç (hemen) |
| GET | `/api/examples` | Örneklerin listesi | 200 |
| GET | `/api/jobs/<id>` | `queued` / `processing` / `done` / `error` + `progress` | 200 |
| GET | `/api/jobs/<id>/result` | Kare kare tespitler + özet | 200 (hazır değilse 409) |

Örnek sonuç (kısaltılmış):

```json
{
  "sample_interval": 0.2,
  "frames": [
    {"t": 0.0, "boxes": [{"x": 0.12, "y": 0.40, "w": 0.08, "h": 0.10,
                          "label": "weed", "conf": 0.81, "is_weed": true}]}
  ],
  "summary": {"analysed_frames": 150, "weed_frames": 97,
              "weed_frame_ratio": 0.647, "detections_per_class": {"weed": 412, "crop": 230}}
}
```

---

## Tasarım kararları: neden böyle?

### Neden PHP değil de Flask?
Model Python'da çalışıyor (Ultralytics/PyTorch). PHP seçseydik videoyu PHP'den bir Python sürecine aktarmamız gerekirdi. Bu da iki dil, iki çalışma zamanı ve aralarında bir köprü demek. Flask ile model ve API aynı süreçte yaşar. Bu, en az hareketli parçaya sahip seçenek.

### Neden 202 Accepted + polling?
Bir dakikalık videoyu CPU'da analiz etmek birkaç dakika sürebilir. Bu işi HTTP isteğinin içinde yaparsak tarayıcı, Nginx gibi bir ters vekil (reverse proxy) ya da hosting sağlayıcısı isteği zaman aşımıyla keser. Bunun yerine:

1. Sunucu dosyayı alır, işi kuyruğa koyar ve hemen `202 Accepted` + `job_id` döner.
2. İş arka plandaki bir thread'de çalışır.
3. Frontend her saniye `/api/jobs/<id>` adresine sorarak ilerleme çubuğunu günceller.

Bunu restoranda sipariş fişi almaya benzetebilirsin: tezgâhta yemek pişene kadar beklemezsin, numaranı alıp masana oturursun.

**Alternatifler:** WebSocket ya da Server-Sent Events ile sunucu ilerlemeyi kendisi "iter" (push). Daha anlık olur ama MVP için polling hem daha basit hem yeterli. Üretimde bellek içi kuyruğun yerini **Celery/RQ + Redis** alır, çünkü sunucu yeniden başlarsa bellekteki işler kaybolur.

### Neden işaretlenmiş video üretmek yerine JSON + canvas?
İlk akla gelen yol, sunucuda kutuları videoya çizip yeni bir MP4 üretmek. Ama bunun iki sorunu var:

- OpenCV'nin varsayılan MP4 codec'i (`mp4v`) tarayıcılarda oynamaz. H.264'e yeniden kodlamak için ffmpeg gerekir ve bu ciddi bir işlem süresi ekler.
- Kullanıcı aynı videoyu iki kez taşımış olur: bir kez yükler, sonra işaretlenmiş halini indirir.

Bunun yerine sunucu sadece **koordinatları** döner (birkaç KB). Tarayıcı, kullanıcının kendi diskteki dosyasını oynatır (`URL.createObjectURL`) ve o anki zamana denk gelen kutuları videonun üstündeki `<canvas>` katmanına çizer. Ek kazanç olarak güven eşiğini ya da renkleri değiştirmek için videoyu yeniden işlemek gerekmez.

### Neden koordinatlar 0-1 aralığında (normalize)?
Video sunucuda 1920×1080 olarak işlenir, ama ekranda 800×450 boyutunda görünebilir. Piksel koordinatı dönseydik frontend her seferinde ölçek hesaplamak zorunda kalırdı. `x=0.12`, "genişliğin %12'si" demektir ve video hangi boyutta gösterilirse gösterilsin doğru yere düşer.

### Neden her kareyi değil, saniyede 5 kareyi analiz ediyoruz?
25 fps bir videoda art arda gelen kareler neredeyse aynıdır. Saniyede 5 kare (`SAMPLE_FPS=5`) görsel olarak yeterlidir ve işlemi 5 kat hızlandırır. `cap.grab()` ile atlanan kareler decode bile edilmez. Frontend, o anki zamana en yakın analiz karesini **ikili arama (binary search)** ile O(log n) sürede bulur.

### Neden tek işçili (max_workers=1) thread havuzu?
Elimizde tek bir model ve tek bir CPU/GPU var. İki videoyu paralel işlemek toplam süreyi kısaltmaz, sadece belleği ikiye katlar. Kuyruktaki işler sırayla çalışır.

---

## Ayarlar (ortam değişkenleri)

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `MODEL_PATH` | `models/best.pt` | Eğitilmiş model |
| `CONF_THRESHOLD` | `0.35` | Bu güvenin altındaki tespitler atılır |
| `SAMPLE_FPS` | `5` | Saniyede analiz edilen kare sayısı |
| `IMG_SIZE` | `640` | Eğitimdeki `imgsz` ile aynı olmalı |
| `MAX_UPLOAD_MB` | `200` | Yükleme sınırı |
| `WEED_KEYWORDS` | `weed,ot,yabanci` | Sınıf adında bunlardan biri geçerse "ot" sayılır (kırmızı) |

Örnek: `CONF_THRESHOLD=0.5 SAMPLE_FPS=2 python -m backend.app`

Ayarları kodda değil ortamda tutmak **12-Factor App**'in "Config" ilkesidir: aynı kod, farklı makinede farklı ayarla çalışır.

---

## Sınırlar ve sonraki adımlar

- **Veri, modelden önemlidir.** Model, eğitim verisine benzeyen görüntülerde iyi çalışır. Kendi videoların farklıysa (çekim açısı, ekin türü, ışık), en etkili iyileştirme kendi videolarından kareler alıp Roboflow'da etiketleyerek veri setine eklemektir.
- Bellek içi iş listesi sunucu yeniden başlayınca sıfırlanır (MVP için kabul edilebilir).
- Olası eklemeler: ot yoğunluğu ısı haritası, sonuçları CSV olarak indirme, işaretlenmiş video dışa aktarma, ONNX ile CPU çıkarımını hızlandırma.

> **Lisans notu:** Ultralytics YOLO, AGPL-3.0 lisanslıdır. Ders projesi ve açık kaynak kullanım için sorun yok. Kapalı kaynak ticari bir ürüne dönüşürse lisans koşullarına yeniden bakmak gerekir.

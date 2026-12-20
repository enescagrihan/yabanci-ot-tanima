# Literatür Taraması: Görüntü Tabanlı Yabancı Ot Tespiti

> **Site için kısa özet.** Bu çalışma, tarla videolarındaki yabancı otları derin öğrenme tabanlı bir nesne tespit modeliyle (YOLO26) bulan, web üzerinden kullanılabilen bir sistemdir. Literatürde yabancı ot tespiti, renk indekslerine ve elle tasarlanmış özelliklere dayanan klasik görüntü işleme yöntemlerinden, özellikleri veriden kendisi öğrenen evrişimli sinir ağlarına (CNN) doğru gelişmiştir. Bu proje söz konusu gelişimin güncel ucunda yer alır: tek aşamalı (one-stage) bir dedektörü, genel nesneler üzerinde önceden eğitilmiş ağırlıklardan başlayarak etiketli ekin/ot görüntüleriyle ince ayardan geçirir (aktarım öğrenmesi). Video karelerini analiz ederek her bitki için konum ve "ekin / yabancı ot" kararı üretir.

---

## 1. Problem: Neden yabancı ot tespiti?

Yabancı otlar ekinle ışık, su ve besin için rekabet eder. Bitki koruma literatürünün en çok atıf alan derlemelerinden birinde Oerke (2006), hiç mücadele yapılmadığı senaryoda yabancı otların zararlı organizma grupları arasında en yüksek potansiyel ürün kaybına (%34) yol açtığını, hayvansal zararlıların (%18) ve patojenlerin (%16) bunun gerisinde kaldığını raporlamıştır.

Geleneksel mücadele, tarlanın tamamına eşit dozda herbisit uygulamaktır. Otun **nerede** olduğunu bilmek, ilacı sadece gereken noktaya uygulamayı (bölgeye özgü / hassas uygulama) mümkün kılar. Bu da maliyet ve çevresel yük açısından doğrudan kazanç demektir. Görüntü tabanlı tespit, bu "nerede?" sorusunun en ucuz cevabıdır: sıradan bir RGB kamera yeterlidir.

## 2. Literatürdeki gelişim

Hasan vd. (2021), tipik bir yabancı ot tespit sistemini dört adımda özetler: görüntü edinimi, ön işleme, özellik çıkarımı ve sınıflandırma/tespit. Yöntemler arasındaki temel fark, **özellik çıkarımının kim tarafından yapıldığıdır**: klasik yöntemlerde mühendis, derin öğrenmede ise ağın kendisi.

### 2.1 Klasik görüntü işleme (1990'lar – 2010'lar)

- **Renk indeksleri.** Woebbecke vd. (1995), bitkilerin kırmızı-yeşil-mavi kromatik koordinatlarının toprak ve bitki artıklarından belirgin biçimde farklı olduğunu göstermiş; `2g − r − b` biçimindeki indeksin (sonradan **ExG, Excess Green** adıyla yaygınlaşmıştır) bitkiyi arka plandan ayırmada başarılı olduğunu bulmuştur. Meyer ve Neto (2008), farklı ışık koşullarında daha kararlı çalışan **ExG − ExR** indeksini önermiştir.
- **Elle tasarlanmış özellikler + makine öğrenmesi.** Bitki topraktan ayrıldıktan sonra şekil (yaprak alanı, en-boy oranı), renk ve doku özellikleri hesaplanır ve SVM, AdaBoost veya Random Forest gibi bir sınıflandırıcıya verilir.
- **Sınırlılık.** Renk indeksleri "bitki mi, toprak mı?" sorusunu iyi cevaplar. Ancak ekin de ot da yeşil olduğu için "**hangi** bitki?" sorusunda yetersiz kalır. Işık değişimi, gölge ve üst üste binen yapraklar elle tasarlanmış özellikleri kolayca bozar.

### 2.2 Derin öğrenme ile sınıflandırma (2015 – )

- **dos Santos Ferreira vd. (2017)**, Brezilya'da bir soya tarlasını drone ile görüntüleyip toprak, soya, geniş yapraklı ve dar yapraklı (çim tipi) ot sınıflarından oluşan 15 binden fazla görüntülük bir veri seti oluşturmuştur. Evrişimli sinir ağlarını (ConvNet), elle tasarlanmış şekil/renk/doku özellikleriyle beslenen SVM, AdaBoost ve Random Forest ile karşılaştırmış ve ConvNet ile %98'in üzerinde doğruluğa ulaşmıştır. Bu çalışma, derin öğrenmenin bu alanda klasik yaklaşımları geride bıraktığını gösteren erken ve çok atıf alan örneklerdendir.
- **Olsen vd. (2019) – DeepWeeds.** Kuzey Avustralya'daki sekiz farklı bölgeden, sekiz zararlı ot türüne ait 17.509 etiketli görüntü içeren açık bir veri seti yayımlamıştır. ResNet50 ağıyla ortalama %95,7 sınıflandırma doğruluğu raporlamıştır. Çalışma, laboratuvar koşulları yerine bitkilerin **doğal ortamında** çekilmiş verinin önemini vurgular.
- **Sınırlılık.** Sınıflandırma görüntünün tamamına tek bir etiket verir ("bu karede X otu var"). Bir karede birden çok bitki olduğunda her birinin **konumunu** vermez.

### 2.3 Nesne tespiti: konum + sınıf birlikte (2016 – )

- **Redmon vd. (2016) – YOLO.** Nesne tespitini, tek bir sinir ağının tüm görüntüye bir kez bakarak kutu koordinatlarını ve sınıf olasılıklarını doğrudan tahmin ettiği bir regresyon problemi olarak yeniden tanımlamıştır. Bu "tek aşamalı" yaklaşım, gerçek zamanlı video işlemeyi mümkün kılmıştır. Projemizdeki model bu ailenin güncel üyesidir.
- **Dang vd. (2023) – YOLOWeeds.** ABD pamuk tarlalarından 12 ot sınıfına ait 5.648 görüntü ve 9.370 kutu içeren **CottonWeedDet12** veri setini yayımlamış, YOLOv3'ten YOLOv7'ye yedi sürümden 25 dedektörü bu veri üzerinde karşılaştırmıştır. Küçük modellerin (YOLOv5n/s) gerçek zamanlı ot tespiti için güçlü bir aday olduğunu ve veri artırımının (data augmentation) doğruluğu yükselttiğini raporlamıştır.
- **Jocher vd. (2026) – YOLO26.** Ultralytics'in güncel model ailesidir. Çift başlı (dual-head) bir tasarımla **NMS gerektirmeyen uçtan uca** çıkarım yapar ve Distribution Focal Loss'u tamamen kaldırarak daha hafif bir tespit başlığı elde eder. Projede kullanılan model budur.
- **Alternatif paradigma.** Güncel karşılaştırmalı çalışmalar, alanda iki ana paradigmanın öne çıktığını belirtir: piksel düzeyinde ekin/ot haritası çıkaran anlamsal bölütleme (ör. U-Net türevleri) ve kutu tabanlı nesne tespiti. Bölütleme daha hassas konum verir ama etiketleme maliyeti çok daha yüksektir.

**Özet tablo**

| Dönem | Yaklaşım | "Bitki mi?" | "Hangi bitki?" | "Nerede?" | Örnek |
|---|---|---|---|---|---|
| Klasik | Renk indeksi + eşikleme | ✓ | ✗ | Kaba | Woebbecke vd. 1995 |
| Klasik | Elle özellik + SVM/RF | ✓ | Kısmen | Kaba | dos Santos Ferreira vd. 2017 (karşılaştırma) |
| Derin öğrenme | CNN ile sınıflandırma | ✓ | ✓ | ✗ | Olsen vd. 2019 |
| Derin öğrenme | Nesne tespiti (YOLO) | ✓ | ✓ | ✓ (kutu) | Dang vd. 2023, **bu proje** |
| Derin öğrenme | Anlamsal bölütleme | ✓ | ✓ | ✓ (piksel) | U-Net türevleri |

## 3. Bu çalışmanın temelleri

| Proje bileşeni | Dayandığı kavram / literatür |
|---|---|
| Tek geçişte kutu + sınıf tahmini | Tek aşamalı nesne tespiti, YOLO (Redmon vd., 2016) |
| Model mimarisi | YOLO26, NMS gerektirmeyen uçtan uca tespit (Jocher vd., 2026) |
| COCO ağırlıklarından başlayıp ot verisiyle ince ayar | Aktarım öğrenmesi: önceden öğrenilmiş genel özelliklerin yeni göreve taşınabilirliği (Yosinski vd., 2014); COCO veri seti (Lin vd., 2014) |
| Etiketli crop/weed veri setleri | Açık tarımsal veri seti geleneği: DeepWeeds (Olsen vd., 2019), CottonWeedDet12 (Dang vd., 2023) |
| Başarı ölçütü: mAP50, mAP50-95 | PASCAL VOC (Everingham vd., 2010) ve COCO değerlendirme protokolleri |
| Modelin kararsız kaldığı karelerle veri büyütme | Zor örnek madenciliği (Shrivastava vd., 2016) ve aktif öğrenme fikri |
| Bitkiyi topraktan ayıran renk ipucu | ExG renk indeksi (Woebbecke vd., 1995). Klasik yöntemde elle hesaplanır; CNN'in ilk katmanları benzer bilgiyi kendiliğinden öğrenir |

## 4. Uygulama görüntülerden ekini ve otu nasıl ayırt ediyor?

![Model nasıl tanıyor](../assets/nasil_taniyor.svg)

Sistem iki aşamada çalışır.

**A. Videodan karelere.** Yüklenen video OpenCV ile okunur ve saniyede belirli sayıda kare (varsayılan 5; yayın sürümünde 2) seçilir. Ardışık kareler birbirine çok benzediği için her kareyi işlemek gereksizdir. Her kare, en-boy oranı korunarak 640×640 piksele ölçeklenir. Kalan boşluk gri ile doldurulur (letterbox); eğitimde de aynı işlem yapıldığı için çıkarımda da yapılması gerekir.

**B. Kareden karara (YOLO26).**

1. **Omurga (backbone):** Art arda gelen evrişim katmanları görüntüden özellik haritaları çıkarır. İlk katmanlar kenar ve renk geçişleri gibi basit örüntüleri, derin katmanlar ise yaprak şekli, damar ve doku gibi karmaşık örüntüleri yakalar. Klasik yöntemlerde mühendisin tek tek tasarladığı özellikler burada veriden öğrenilir.
2. **Boyun (neck):** Farklı derinliklerdeki özellik haritalarını birleştirir. Böylece aynı karedeki küçük bir filiz ile büyük, olgun bir bitki aynı anda tespit edilebilir.
3. **Baş (head):** Görüntünün her bölgesi için bir kutu (x1, y1, x2, y2) ve her sınıf için bir olasılık üretir (ör. `weed: 0.85`, `crop: 0.13`). YOLO26'da bu çıktı doğrudan nihai sonuçtur; çakışan kutuları elemek için ayrı bir NMS adımına gerek yoktur.
4. **Eşik:** Güveni `CONF_THRESHOLD` değerinin altında kalan tahminler atılır. Kalan kutular 0-1 aralığına normalize edilip tarayıcıya gönderilir ve video oynarken üzerine çizilir.

**Model "ekin" ile "otu" neye bakarak ayırıyor?** Kesin cevap ağın ağırlıklarında dağınık hâlde durur ve doğrudan okunamaz. Ancak literatürde ve eğitim verisinde ayırt edici olduğu bilinen ipuçları şunlardır: yeşil renk (bitki/toprak ayrımı), yaprak şekli (dar yapraklı çim tipi ile geniş yapraklı türler), yüzey dokusu ve damar deseni, bitkinin boyutu ve büyüme evresi, ve bağlam (ekim sırası üzerinde mi, sıra arasında mı). Ağ bu ipuçlarını **etiketli örneklerden** öğrenir. Bu yüzden eğitim verisinde görmediği bir ekin türü, kamera açısı veya ışık koşulunda performansı düşebilir.

## 5. Sınırlılıklar ve literatürdeki açık sorunlar

- **Alan kayması (domain shift).** Bir veri setinde eğitilen model, başka bölge, ekin veya çekim koşulunda aynı başarıyı göstermeyebilir. CottonWeedDet12'nin veri kartı da setin güney ABD pamuk üretimi dışındaki ekin, bölge ve büyüme koşulları için doğrulanmadığını açıkça belirtir. Bu projede bu soruna, kullanıcının kendi videolarından modelin kararsız kaldığı karelerin seçilip etiketlenmesiyle yaklaşılmıştır.
- **Büyüme evresi çeşitliliği.** Aynı türün farklı büyüme evrelerindeki görünümü çok farklı olabilir. Coleman vd. (2023), Palmer amaranth'ın sekiz büyüme evresini 26 farklı YOLO varyantıyla tanımaya çalışmış ve bunun araba, bardak gibi şekli sabit nesnelere göre çok daha zor bir problem olduğunu göstermiştir.
- **Etiketleme maliyeti.** Kutu çizmek zahmetlidir. Az etiketle öğrenmek için yarı denetimli (semi-supervised) yöntemler aktif bir araştırma konusudur.
- **Kare bazlı analiz.** Sistem her kareyi bağımsız değerlendirir. Ardışık karelerdeki tutarlılığı kullanan nesne izleme (tracking) yaklaşımları, tekil yanlış tespitleri azaltmak için doğal bir sonraki adımdır.

## Kaynakça

- Coleman, G. R. Y., Kutugata, M., Walsh, M. J., & Bagavathiannan, M. (2023). *Multi-growth stage plant recognition: a case study of Palmer amaranth (Amaranthus palmeri) in cotton (Gossypium hirsutum).* arXiv:2307.15816.
- Dang, F., Chen, D., Lu, Y., & Li, Z. (2023). YOLOWeeds: A novel benchmark of YOLO object detectors for multi-class weed detection in cotton production systems. *Computers and Electronics in Agriculture, 205*, 107655. https://doi.org/10.1016/j.compag.2023.107655
- dos Santos Ferreira, A., Freitas, D. M., da Silva, G. G., Pistori, H., & Folhes, M. T. (2017). Weed detection in soybean crops using ConvNets. *Computers and Electronics in Agriculture, 143*, 314–324. https://doi.org/10.1016/j.compag.2017.10.027
- Everingham, M., Van Gool, L., Williams, C. K. I., Winn, J., & Zisserman, A. (2010). The PASCAL Visual Object Classes (VOC) Challenge. *International Journal of Computer Vision, 88*(2), 303–338.
- Hasan, A. S. M. M., Sohel, F., Diepeveen, D., Laga, H., & Jones, M. G. K. (2021). A survey of deep learning techniques for weed detection from images. *Computers and Electronics in Agriculture, 184*, 106067. arXiv:2103.01415
- Jocher, G., Qiu, J., Liu, M., Lyu, S., Akyon, F. C., & Kalfaoglu, M. E. (2026). *Ultralytics YOLO26: Unified Real-Time End-to-End Vision Models.* arXiv:2606.03748.
- Lin, T.-Y., Maire, M., Belongie, S., Hays, J., Perona, P., Ramanan, D., Dollár, P., & Zitnick, C. L. (2014). Microsoft COCO: Common Objects in Context. *ECCV 2014*, 740–755.
- Meyer, G. E., & Neto, J. C. (2008). Verification of color vegetation indices for automated crop imaging applications. *Computers and Electronics in Agriculture, 63*(2), 282–293.
- Oerke, E.-C. (2006). Crop losses to pests. *The Journal of Agricultural Science, 144*(1), 31–43. https://doi.org/10.1017/S0021859605005708
- Olsen, A., Konovalov, D. A., Philippa, B., Ridd, P., Wood, J. C., Johns, J., ... & White, R. D. (2019). DeepWeeds: A multiclass weed species image dataset for deep learning. *Scientific Reports, 9*, 2058. https://doi.org/10.1038/s41598-018-38343-3
- Redmon, J., Divvala, S., Girshick, R., & Farhadi, A. (2016). You Only Look Once: Unified, real-time object detection. *Proceedings of the IEEE CVPR*, 779–788.
- Shrivastava, A., Gupta, A., & Girshick, R. (2016). Training region-based object detectors with online hard example mining. *Proceedings of the IEEE CVPR*, 761–769.
- Woebbecke, D. M., Meyer, G. E., Von Bargen, K., & Mortensen, D. A. (1995). Color indices for weed identification under various soil, residue, and lighting conditions. *Transactions of the ASAE, 38*(1), 259–269.
- Yosinski, J., Clune, J., Bengio, Y., & Lipson, H. (2014). How transferable are features in deep neural networks? *Advances in Neural Information Processing Systems 27.*

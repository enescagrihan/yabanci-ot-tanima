"""Sitedeki "Örnekler" bölümü için video ve fotoğraf örnekleri üretir.

Neden önceden hesaplıyoruz? Ücretsiz sunucunun CPU'su yavaş. Örnekler önceden
analiz edilip examples/ klasörüne konursa, ziyaretçi tıkladığında sonuç anında açılır.

Kullanım (proje kök klasöründe). Videolar ve fotoğraflar karışık verilebilir;
betik dosya uzantısına bakıp hangisi olduğunu anlar:

    python scripts/build_examples.py --model models/best.onnx tarla1.mp4 tarla2.mov yakin_cekim.jpg

Betiği istediğin kadar tekrar çalıştırabilirsin: her örneğin kimliği dosya adından
gelir (tarla1.mp4 -> "tarla1"), yeni örnekler mevcutların YANINA eklenir.
Aynı dosyayı tekrar verirsen yalnızca kendi kaydı güncellenir.

    # Video yoksa: test görüntülerinden kamera üzerlerinde geziniyormuş gibi klipler
    python scripts/build_examples.py --model models/best.onnx --from-images test/images --clips 3

    # Bir örneği listeden çıkar:
    python scripts/build_examples.py --remove tarla1

Gerekenler (PyTorch gerekmez):  pip install -r requirements-deploy.txt imageio-ffmpeg
Çıktı: examples/<kimlik>.(mp4|jpg), <kimlik>.json, <kimlik>_kapak.jpg ve examples/manifest.json.
Başlıkları sonra manifest.json içinde düzenleyebilirsin; tekrar çalıştırmada korunur.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
FPS = 25
MAX_SIDE = 1280          # web için uzun kenar sınırı (video)
PHOTO_MAX_SIDE = 1600    # web için uzun kenar sınırı (fotoğraf)
CLIP_SIZE = (960, 540)   # görüntülerden üretilen kliplerin boyutu (16:9)
WEED_BGR, CROP_BGR = (31, 90, 255), (87, 217, 126)   # sitedeki renklerle aynı: #FF5A1F turuncu / #7ED957 yeşil

TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def slugify(name: str) -> str:
    """'Tarla Çekimi (2).MOV' -> 'tarla-cekimi-2'. URL'de ve dosya adında güvenli kimlik."""
    s = re.sub(r"[^a-z0-9]+", "-", name.translate(TR).lower()).strip("-")
    return s or "ornek"


def unique_id(base: str, source: str, by_id: dict) -> str:
    """Kimlik başka bir kaynağa aitse sonuna -2, -3 ... ekle. Aynı kaynaksa aynı kimliği kullan
    (yeniden çalıştırma = güncelleme, üzerine yazma hatası değil)."""
    ex_id, n = base, 2
    while ex_id in by_id and by_id[ex_id].get("source") != source:
        ex_id, n = f"{base}-{n}", n + 1
    return ex_id


def source_key(text: str) -> str:
    """Kaynağın kısa parmak izi. Tam dosya yolunu (C:\\Users\\...) manifest'e yazmıyoruz,
    çünkü manifest sitede herkese açık; sadece "aynı dosya mı?" sorusunu cevaplayacak kadar bilgi."""
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"  # sistemde kuruluysa


# ---------------------------------------------------------------- medya hazırlama
def transcode(src: Path, dst: Path) -> None:
    """Her tarayıcının oynatabildiği H.264 MP4'e çevir: ses yok, en fazla 1280 px,
    faststart (video tamamen inmeden oynamaya başlar). Telefonun döndürme bilgisi
    bu adımda piksellere uygulanır, böylece sonraki adımlarda döndürme derdi kalmaz."""
    scale = f"scale='if(gt(iw,ih),min({MAX_SIDE},iw),-2)':'if(gt(iw,ih),-2,min({MAX_SIDE},ih))'"
    cmd = [ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(src), "-an", "-vf", f"{scale},fps={FPS}",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(dst)]
    subprocess.run(cmd, check=True)


def prepare_photo(src: Path, dst: Path) -> None:
    """Fotoğrafı EXIF yönüne göre döndürüp web boyutuna indir ve JPG kaydet.
    Döndürmeyi piksellere uyguladığımız için tarayıcı ile model aynı görüntüyü görür."""
    img = cv2.imread(str(src), cv2.IMREAD_COLOR)   # EXIF yönünü uygular
    if img is None:
        raise ValueError(f"{src} okunamadı (JPG, PNG veya WEBP olmalı).")
    h, w = img.shape[:2]
    scale = min(1.0, PHOTO_MAX_SIDE / max(h, w))
    if scale < 1:
        img = cv2.resize(img, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(dst), img, [cv2.IMWRITE_JPEG_QUALITY, 86])


def pan_clip(images: list[Path], dst: Path, seconds: float = 3.0) -> None:
    """Her görüntünün üzerinde 16:9'luk bir pencereyi yavaşça kaydırarak klip üret.
    Bu, tarlada yürüyen bir kameranın görüntüsünü taklit eder."""
    out_w, out_h = CLIP_SIZE
    cmd = [ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{out_w}x{out_h}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
           "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(seconds * FPS)
    for path in images:
        img = cv2.imread(str(path))
        if img is None:
            continue
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        h, w = img.shape[:2]
        cw = min(w, h * out_w / out_h)
        ch = cw * out_h / out_w
        for i in range(n):
            s = i / max(1, n - 1)
            s = s * s * (3 - 2 * s)                     # yumuşak başla, yumuşak dur
            x0, y0 = (w - cw) * s, (h - ch) * s         # sol üstten sağ alta doğru kay
            m = np.float32([[out_w / cw, 0, -x0 * out_w / cw], [0, out_h / ch, -y0 * out_h / ch]])
            proc.stdin.write(cv2.warpAffine(img, m, (out_w, out_h), flags=cv2.INTER_LINEAR).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg klip üretemedi")


# ---------------------------------------------------------------- kapak resmi
def draw_boxes(img: np.ndarray, boxes: list[dict]) -> np.ndarray:
    h, w = img.shape[:2]
    t = max(2, w // 320)
    for b in sorted(boxes, key=lambda b: b["is_weed"]):          # otlar en üstte çizilsin
        p1 = (int(b["x"] * w), int(b["y"] * h))
        p2 = (int((b["x"] + b["w"]) * w), int((b["y"] + b["h"]) * h))
        cv2.rectangle(img, p1, p2, WEED_BGR if b["is_weed"] else CROP_BGR,
                      t + (1 if b["is_weed"] else 0), cv2.LINE_AA)
    return img


def save_poster(img: np.ndarray, boxes: list[dict], dst: Path) -> None:
    img = draw_boxes(img.copy(), boxes)
    h, w = img.shape[:2]
    img = cv2.resize(img, (640, round(h * 640 / w)), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(dst), img, [cv2.IMWRITE_JPEG_QUALITY, 82])


def video_poster(video: Path, result: dict, dst: Path) -> None:
    """En çok ot içeren analiz karesini kapak yap."""
    best = max(result["frames"], key=lambda f: (sum(b["is_weed"] for b in f["boxes"]), len(f["boxes"])),
               default={"t": 0, "boxes": []})
    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_MSEC, best["t"] * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"{video} kapak karesi okunamadı")
    save_poster(frame, best["boxes"], dst)


# ---------------------------------------------------------------- açıklama
def describe(result: dict, origin: str) -> str:
    s = result["summary"]
    if result["kind"] == "image":
        return f"{origin}, {s['weed_count']} ot, {s['other_count']} ekin"
    return f"{origin}, {result['video']['duration']:.0f} sn, ot görülen kare: %{s['weed_frame_ratio'] * 100:.0f}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="*", type=Path, help="video ve/veya fotoğraf dosyaları")
    ap.add_argument("--model", type=Path, default=ROOT / "models" / "best.onnx")
    ap.add_argument("--from-images", type=Path, help="test görüntülerinden klip üretilecek klasör")
    ap.add_argument("--clips", type=int, default=3, help="görüntülerden kaç klip üretilsin")
    ap.add_argument("--per-clip", type=int, default=2, help="her klipte kaç görüntü olsun")
    ap.add_argument("--sample-fps", type=float, default=5.0, help="örnek videolarda saniyede analiz edilen kare")
    ap.add_argument("--remove", nargs="+", metavar="KIMLIK", help="bu kimlikteki örnekleri sil")
    ap.add_argument("--out", type=Path, default=ROOT / "examples")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    manifest_path = args.out / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    by_id = {m["id"]: m for m in manifest}   # dict ekleme sırasını korur -> sitedeki sıra

    def save_manifest() -> None:
        manifest_path.write_text(json.dumps(list(by_id.values()), ensure_ascii=False, indent=2),
                                 encoding="utf-8")

    if args.remove:
        for ex_id in args.remove:
            item = by_id.pop(ex_id, None)
            if item is None:
                print(f"'{ex_id}' bulunamadı. Mevcut: {', '.join(by_id) or '(boş)'}")
                continue
            for key in ("media", "video", "poster", "result"):
                if item.get(key):
                    (args.out / item[key]).unlink(missing_ok=True)
            print(f"'{ex_id}' silindi.")
        save_manifest()
        if not args.inputs and not args.from_images:
            return

    if not args.inputs and not args.from_images:
        ap.error("En az bir video/fotoğraf ya da --from-images klasörü ver.")
    if not args.model.exists():
        ap.error(f"Model bulunamadı: {args.model}")
    bad = [p for p in args.inputs if p.suffix.lower() not in VIDEO_EXT | IMAGE_EXT]
    if bad:
        ap.error("Tanınmayan dosya türü: " + ", ".join(map(str, bad)))
    missing = [p for p in args.inputs if not p.exists()]
    if missing:
        ap.error("Dosya bulunamadı: " + ", ".join(map(str, missing)))

    # config modülü ayarları import anında okuduğu için önce ortam değişkenini ayarlıyoruz.
    os.environ["SAMPLE_FPS"] = str(args.sample_fps)
    from backend.detector import load_detector

    detector = load_detector(args.model)

    # (kaynak, kimlik tabanı, başlık, tür, üretici)
    jobs = []
    for src in args.inputs:
        kind = "image" if src.suffix.lower() in IMAGE_EXT else "video"
        jobs.append((source_key(str(src.resolve())), slugify(src.stem), src.stem, kind, src))
    if args.from_images:
        images = sorted(p for p in args.from_images.iterdir() if p.suffix.lower() in IMAGE_EXT)
        need = args.clips * args.per_clip
        if len(images) < need:
            ap.error(f"{args.from_images} içinde {need} görüntü gerekli, {len(images)} var.")
        random.Random(args.seed).shuffle(images)
        for c in range(args.clips):
            group = images[c * args.per_clip:(c + 1) * args.per_clip]
            source = source_key("klip:" + "|".join(str(p.resolve()) for p in group))
            jobs.append((source, f"klip-{slugify(group[0].stem)[:24]}", f"Test görüntüleri {c + 1}",
                         "clip", group))

    for source, base, title, kind, src in jobs:
        ex_id = unique_id(base, source, by_id)
        poster = args.out / f"{ex_id}_kapak.jpg"
        result_path = args.out / f"{ex_id}.json"
        print(f"[{ex_id}] hazırlanıyor…")

        if kind == "image":
            media = args.out / f"{ex_id}.jpg"
            prepare_photo(src, media)
            result = detector.process_image(media)
            save_poster(cv2.imread(str(media)), result["boxes"], poster)
            origin = "Fotoğraf"
        else:
            media = args.out / f"{ex_id}.mp4"
            if kind == "clip":
                pan_clip(src, media)
                origin = "Test görüntülerinden klip"
            else:
                transcode(src, media)
                origin = "Video"
            print(f"[{ex_id}] analiz ediliyor…")
            result = detector.process_video(media)
            video_poster(media, result, poster)

        result_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        prev = by_id.get(ex_id, {})
        by_id[ex_id] = {
            "id": ex_id,
            "kind": "image" if kind == "image" else "video",
            "title": prev.get("title", title),        # elle düzenlenmiş başlık korunur
            "description": describe(result, origin),
            "media": media.name,
            "poster": poster.name,
            "result": result_path.name,
            "source": source,
        }
        save_manifest()   # her örnekten sonra kaydet: yarıda kesilirse öncekiler kaybolmaz
        print(f"[{ex_id}] bitti: {by_id[ex_id]['description']}")

    print(f"\nToplam {len(by_id)} örnek: {', '.join(by_id)}")


if __name__ == "__main__":
    main()

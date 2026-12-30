"""Video üzerinde yabancı ot tespiti.

İki çıkarım (inference) motoru var, ikisi de aynı arayüzü sunar:

* UltralyticsDetector -> .pt dosyası, PyTorch gerekir (~2 GB). Geliştirme için rahat.
* OnnxDetector        -> .onnx dosyası, sadece onnxruntime + OpenCV (~150 MB RAM).
                         512 MB RAM veren ücretsiz sunuculara sığar.

Videoyu kare kare okuma ve özetleme mantığı BaseDetector'da tek yerde durur;
alt sınıflar sadece "tek kare -> kutular" adımını uygular (Template Method deseni).

Bu modül web'den tamamen bağımsızdır: Flask'ı bilmez.
"""
from __future__ import annotations

import ast
import logging
import threading
from collections import Counter
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from . import config

log = logging.getLogger(__name__)

ProgressCallback = Callable[[float], None]


def is_weed(class_name: str) -> bool:
    name = class_name.lower()
    return any(k in name for k in config.WEED_KEYWORDS)


def _box(x1, y1, x2, y2, conf, label, width, height) -> dict:
    # Koordinatları 0-1 aralığına normalize ediyoruz: frontend videoyu
    # hangi boyutta gösterirse göstersin kutular doğru yere düşer.
    # float(): numpy tipleri (np.float32) JSON'a çevrilemez, saf Python float'a dönüştürüyoruz.
    x1, x2 = max(0.0, float(x1)), min(float(width), float(x2))
    y1, y2 = max(0.0, float(y1)), min(float(height), float(y2))
    return {
        "x": round(x1 / width, 4), "y": round(y1 / height, 4),
        "w": round((x2 - x1) / width, 4), "h": round((y2 - y1) / height, 4),
        "label": label, "conf": round(float(conf), 3), "is_weed": is_weed(label),
    }


class BaseDetector:
    engine = "base"
    model_source: str
    is_fallback: bool = False
    class_names: dict[int, str]

    def info(self) -> dict:
        return {
            "model": Path(self.model_source).name,
            "engine": self.engine,
            "is_fallback": self.is_fallback,
            "classes": list(self.class_names.values()),
            "conf_threshold": config.CONF_THRESHOLD,
            "sample_fps": config.SAMPLE_FPS,
        }

    # Model tek; aynı anda iki iş parçacığı (ör. arka planda video + istekte fotoğraf)
    # modeli çağırabilir. Kilit kare bazında sıraya sokar: fotoğraf, uzun bir videonun
    # bitmesini beklemez, iki kare arasına girer.
    _model_lock = threading.Lock()

    def detect(self, frame: np.ndarray) -> list[dict]:
        with self._model_lock:
            return self._infer(frame)

    def _infer(self, frame: np.ndarray) -> list[dict]:  # pragma: no cover
        raise NotImplementedError

    @staticmethod
    def _tally(boxes: list[dict]) -> dict:
        weeds = sum(b["is_weed"] for b in boxes)
        return {"weed_count": weeds, "other_count": len(boxes) - weeds}

    def process_image(self, image_path: Path) -> dict:
        # IMREAD_COLOR telefon fotoğraflarındaki EXIF döndürme bilgisini uygular;
        # tarayıcı da <img>'yi aynı şekilde döndürdüğü için kutular hizalı kalır.
        img = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Fotoğraf açılamadı. JPG, PNG veya WEBP gönder "
                             "(iPhone HEIC ise ayarlardan 'En Uyumlu' biçimi seç).")
        h, w = img.shape[:2]
        boxes = self.detect(img)
        counts = Counter(b["label"] for b in boxes)
        return {
            "kind": "image",
            "image": {"width": w, "height": h},
            "boxes": boxes,
            "summary": {**self._tally(boxes), "detections_per_class": dict(counts)},
            "model": self.info(),
        }

    def process_video(self, video_path: Path, on_progress: ProgressCallback | None = None) -> dict:
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError("Video açılamadı; dosya bozuk ya da codec desteklenmiyor.")

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
        # Telefon videolarında görüntü "döndürme" bilgisiyle saklanır (dikey çekim).
        # OpenCV kareleri döndürülmüş verir ama CAP_PROP_FRAME_WIDTH/HEIGHT çoğu zaman
        # döndürülmemiş değeri söyler. Bu yüzden gerçek boyutu ilk çözülen kareden alıyoruz.
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        size_from_frame = False
        step = max(1, round(fps / config.SAMPLE_FPS))

        frames: list[dict] = []
        class_counts: Counter[str] = Counter()
        weed_frames = 0
        idx = 0
        try:
            while True:
                # grab() kareyi decode etmeden atlar; sadece analiz edeceğimiz
                # kareleri retrieve() ile çözeriz -> belirgin hız kazancı.
                if not cap.grab():
                    break
                if idx % step == 0:
                    ok, frame = cap.retrieve()
                    if ok and not size_from_frame:
                        height, width = frame.shape[:2]
                        size_from_frame = True
                    if ok:
                        boxes = self.detect(frame)
                        frames.append({"t": round(idx / fps, 3), "boxes": boxes})
                        class_counts.update(b["label"] for b in boxes)
                        if any(b["is_weed"] for b in boxes):
                            weed_frames += 1
                    if on_progress and total:
                        on_progress(min(idx / total, 0.99))
                idx += 1
        finally:
            cap.release()

        analysed = len(frames)
        all_boxes = [b for f in frames for b in f["boxes"]]
        return {
            "kind": "video",
            "video": {"fps": fps, "frame_count": idx, "width": width, "height": height,
                      "duration": round(idx / fps, 2)},
            "sample_interval": round(step / fps, 3),
            "frames": frames,
            "summary": {
                "analysed_frames": analysed,
                "weed_frames": weed_frames,
                "weed_frame_ratio": round(weed_frames / analysed, 3) if analysed else 0.0,
                "detections_per_class": dict(class_counts),
                **self._tally(all_boxes),
            },
            "model": self.info(),
        }


class UltralyticsDetector(BaseDetector):
    engine = "ultralytics"

    def __init__(self, model_source: str, is_fallback: bool = False):
        from ultralytics import YOLO  # geç import: ONNX kurulumunda PyTorch gerekmesin

        self.model_source = model_source
        self.is_fallback = is_fallback
        self.model = YOLO(model_source)
        self.class_names = self.model.names

    def _infer(self, frame: np.ndarray) -> list[dict]:
        h, w = frame.shape[:2]
        r = self.model.predict(frame, conf=config.CONF_THRESHOLD, imgsz=config.IMG_SIZE,
                               verbose=False)[0]
        return [
            _box(*xyxy, conf, self.class_names[int(cls)], w, h)
            for xyxy, conf, cls in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(),
                                       r.boxes.cls.tolist())
        ]


class OnnxDetector(BaseDetector):
    """PyTorch'suz çıkarım. Ultralytics'in yaptığı ön/son işlemeyi elle yapıyoruz."""

    engine = "onnxruntime"

    def __init__(self, model_source: str):
        import onnxruntime as ort

        self.model_source = model_source
        self.session = ort.InferenceSession(model_source, providers=["CPUExecutionProvider"])
        meta = self.session.get_modelmeta().custom_metadata_map
        # Ultralytics sınıf adlarını ve giriş boyutunu dosyanın içine metadata olarak yazar.
        self.class_names = {int(k): v for k, v in ast.literal_eval(meta["names"]).items()}
        imgsz = ast.literal_eval(meta.get("imgsz", "[640, 640]"))
        self.input_h, self.input_w = (imgsz, imgsz) if isinstance(imgsz, int) else imgsz
        self.input_name = self.session.get_inputs()[0].name

    def _letterbox(self, frame: np.ndarray):
        """En-boy oranını bozmadan yeniden boyutlandır, kalan kısmı gri (114) ile doldur.
        Eğitimde de aynı işlem yapıldığı için çıkarımda da aynısı yapılmalı."""
        h, w = frame.shape[:2]
        scale = min(self.input_w / w, self.input_h / h)
        nw, nh = round(w * scale), round(h * scale)
        pad_x, pad_y = (self.input_w - nw) / 2, (self.input_h - nh) / 2
        resized = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        top, left = round(pad_y - 0.1), round(pad_x - 0.1)
        canvas = cv2.copyMakeBorder(resized, top, self.input_h - nh - top, left,
                                    self.input_w - nw - left, cv2.BORDER_CONSTANT,
                                    value=(114, 114, 114))
        blob = cv2.dnn.blobFromImage(canvas, 1 / 255.0, swapRB=True)  # BGR->RGB, HWC->NCHW
        return blob, scale, left, top

    def _infer(self, frame: np.ndarray) -> list[dict]:
        h, w = frame.shape[:2]
        blob, scale, pad_x, pad_y = self._letterbox(frame)
        out = self.session.run(None, {self.input_name: blob})[0][0]

        if out.ndim == 2 and out.shape[1] == 6:
            # Uçtan uca (NMS-free) çıktı: [x1, y1, x2, y2, skor, sınıf]
            dets = out[out[:, 4] >= config.CONF_THRESHOLD]
            boxes, scores, classes = dets[:, :4], dets[:, 4], dets[:, 5].astype(int)
        else:
            # Klasik çıktı: (4 + sınıf_sayısı, aday_sayısı) -> NMS bizim işimiz
            preds = out.T
            cls_scores = preds[:, 4:]
            classes = cls_scores.argmax(axis=1)
            scores = cls_scores[np.arange(len(preds)), classes]
            keep = scores >= config.CONF_THRESHOLD
            cx, cy, bw, bh = preds[keep, :4].T
            boxes = np.stack([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], axis=1)
            scores, classes = scores[keep], classes[keep]
            idx = cv2.dnn.NMSBoxesBatched(
                [[float(b[0]), float(b[1]), float(b[2] - b[0]), float(b[3] - b[1])] for b in boxes],
                scores.tolist(), classes.tolist(), config.CONF_THRESHOLD, 0.7)
            idx = np.array(idx, dtype=int).flatten()
            boxes, scores, classes = boxes[idx], scores[idx], classes[idx]

        result = []
        for (x1, y1, x2, y2), s, c in zip(boxes, scores, classes):
            # Letterbox'ı geri al: dolguyu çıkar, ölçeği tersine çevir.
            result.append(_box((x1 - pad_x) / scale, (y1 - pad_y) / scale,
                               (x2 - pad_x) / scale, (y2 - pad_y) / scale,
                               s, self.class_names[int(c)], w, h))
        return result


def load_detector(model_path: Path | str | None = None) -> BaseDetector:
    """Uygun motoru seç: .onnx -> OnnxDetector, .pt -> UltralyticsDetector."""
    candidates = [Path(model_path)] if model_path else [
        config.MODEL_PATH, config.MODEL_PATH.with_suffix(".onnx")]
    for path in candidates:
        if path.exists():
            log.info("Model yükleniyor: %s", path)
            if path.suffix == ".onnx":
                return OnnxDetector(str(path))
            return UltralyticsDetector(str(path))

    log.warning("Eğitilmiş model bulunamadı, genel model (%s) kullanılıyor. Bu model ot tanımaz!",
                config.FALLBACK_MODEL)
    return UltralyticsDetector(config.FALLBACK_MODEL, is_fallback=True)

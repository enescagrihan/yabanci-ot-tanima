"""Uygulama ayarları.

Tüm ayarlar ortam değişkeninden (environment variable) okunur; böylece kodu
değiştirmeden farklı makinede farklı model/eşik kullanabiliriz (12-Factor: III. Config).
"""
import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

# Colab'da eğitilen model buraya konur. Yoksa COCO ile eğitilmiş genel model
# kullanılır (sadece hattın çalıştığını test etmek için; ot tanımaz).
MODEL_PATH = Path(os.getenv("MODEL_PATH", ROOT_DIR / "models" / "best.pt"))
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "yolo26n.pt")

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", ROOT_DIR / "uploads"))
FRONTEND_DIR = ROOT_DIR / "frontend"
DOCS_DIR = ROOT_DIR / "docs"
ASSETS_DIR = ROOT_DIR / "assets"

CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD", "0.35"))
# Saniyede kaç kare analiz edilecek. 25 fps videonun her karesini işlemek
# CPU'da çok yavaştır; 5 fps görsel olarak yeterli, 5 kat daha hızlıdır.
SAMPLE_FPS = float(os.getenv("SAMPLE_FPS", "5"))
IMG_SIZE = int(os.getenv("IMG_SIZE", "640"))

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "200"))
ALLOWED_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}

# Sınıf adında bu kelimelerden biri geçiyorsa "yabancı ot" sayılır.
WEED_KEYWORDS = tuple(
    k.strip().lower() for k in os.getenv("WEED_KEYWORDS", "weed,ot,yabanci").split(",") if k.strip()
)

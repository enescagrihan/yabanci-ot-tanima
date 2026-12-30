# Yayın imajı: Render, Hugging Face Spaces, Koyeb vb. Docker destekleyen her yerde çalışır.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MODEL_PATH=/app/models/best.onnx \
    SAMPLE_FPS=2 \
    MAX_UPLOAD_MB=50 \
    PORT=7860

WORKDIR /app
COPY requirements-deploy.txt .
RUN pip install --no-cache-dir -r requirements-deploy.txt

COPY backend/ backend/
COPY frontend/ frontend/
COPY docs/rapor.pdf docs/rapor.pdf
COPY examples/ examples/
COPY models/best.onnx models/best.onnx

# Bazı platformlar (ör. HF Spaces) konteyneri root olmayan kullanıcıyla çalıştırır.
RUN mkdir -p uploads && useradd -m -u 1000 app && chown -R app /app
USER app

EXPOSE 7860
# -w 1: iş listesi bellekte tutulduğu için TEK süreç olmalı (iki süreç birbirinin
#        işlerini göremez). Eşzamanlılığı süreç yerine thread'lerle sağlıyoruz.
CMD gunicorn -w 1 --threads 4 --timeout 120 -b 0.0.0.0:${PORT} "backend.app:create_app()"

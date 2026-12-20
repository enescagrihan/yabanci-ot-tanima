"""Flask uygulaması: REST API + statik frontend.

Uç noktalar (endpoints):
    GET  /api/health                -> model bilgisi
    POST /api/videos                -> video yükle, 202 + job_id döner
    GET  /api/jobs/<id>             -> durum ve ilerleme
    GET  /api/jobs/<id>/result      -> kare kare tespit sonuçları (JSON)
"""
from __future__ import annotations

import logging
import uuid
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from . import config
from .detector import BaseDetector, load_detector
from .jobs import JobManager


def create_app(detector: BaseDetector | None = None) -> Flask:
    """Application factory: testte sahte (fake) dedektör enjekte edebilmek için."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    jobs = JobManager(detector or load_detector())

    @app.get("/")
    def index():
        return send_from_directory(config.FRONTEND_DIR, "index.html")

    @app.get("/yontem")
    def method_page():
        return send_from_directory(config.FRONTEND_DIR, "yontem.html")

    @app.get("/static/<path:filename>")
    def static_files(filename: str):
        return send_from_directory(config.FRONTEND_DIR, filename)

    # Literatür dokümanı ve görselleri repodaki tek kaynaktan (docs/, assets/) sunulur;
    # README'de ve sitede aynı dosya görünür, kopya tutulmaz (DRY).
    @app.get("/docs/<path:filename>")
    def docs_files(filename: str):
        return send_from_directory(config.DOCS_DIR, filename)

    @app.get("/assets/<path:filename>")
    def asset_files(filename: str):
        return send_from_directory(config.ASSETS_DIR, filename)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", **jobs.detector.info()})

    @app.post("/api/videos")
    def upload_video():
        file = request.files.get("video")
        if file is None or not file.filename:
            return jsonify({"error": "'video' alanında dosya bekleniyor."}), 400
        ext = Path(file.filename).suffix.lower()
        if ext not in config.ALLOWED_EXTENSIONS:
            return jsonify({"error": f"Desteklenmeyen uzantı: {ext}",
                            "allowed": sorted(config.ALLOWED_EXTENSIONS)}), 415
        # Kullanıcının dosya adını asla doğrudan kullanmıyoruz (path traversal riski).
        path = config.UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
        file.save(path)
        job = jobs.submit(path)
        return jsonify(job.public()), 202

    @app.get("/api/jobs/<job_id>")
    def job_status(job_id: str):
        job = jobs.get(job_id)
        if job is None:
            return jsonify({"error": "İş bulunamadı."}), 404
        return jsonify(job.public())

    @app.get("/api/jobs/<job_id>/result")
    def job_result(job_id: str):
        job = jobs.get(job_id)
        if job is None:
            return jsonify({"error": "İş bulunamadı."}), 404
        if job.status != "done":
            return jsonify({"error": "Sonuç henüz hazır değil.", **job.public()}), 409
        return jsonify(job.result)

    @app.errorhandler(413)
    def too_large(_):
        return jsonify({"error": f"Dosya {config.MAX_UPLOAD_MB} MB sınırını aşıyor."}), 413

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5000, debug=False)

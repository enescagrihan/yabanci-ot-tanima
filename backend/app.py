"""Flask uygulaması: REST API + statik frontend.

Uç noktalar (endpoints):
    GET  /api/health                -> model bilgisi
    POST /api/videos                -> video yükle, 202 + job_id döner (arka planda işlenir)
    POST /api/images                -> fotoğraf yükle, sonuç hemen döner (tek kare, hızlı)
    GET  /api/jobs/<id>             -> durum ve ilerleme
    GET  /api/jobs/<id>/result      -> kare kare tespit sonuçları (JSON)
    GET  /api/examples              -> örnek kesitlerin listesi
    GET  /examples/<dosya>          -> örnek kesit videosu, kapağı, sonucu
    GET  /rapor                     -> raporu tarayıcıda göster (PDF)
    GET  /rapor/indir               -> raporu indir
"""
from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file, send_from_directory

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

    @app.get("/static/<path:filename>")
    def static_files(filename: str):
        return send_from_directory(config.FRONTEND_DIR, filename)

    # ---------- Rapor ----------
    # Aynı dosya iki şekilde sunulur: "inline" tarayıcının PDF görüntüleyicisinde açar,
    # "attachment" doğrudan indirir. Fark sadece Content-Disposition başlığındadır.
    @app.get("/rapor")
    def report_view():
        if not config.REPORT_PATH.exists():
            abort(404)
        return send_file(config.REPORT_PATH, mimetype="application/pdf")

    @app.get("/rapor/indir")
    def report_download():
        if not config.REPORT_PATH.exists():
            abort(404)
        return send_file(config.REPORT_PATH, mimetype="application/pdf", as_attachment=True,
                         download_name="Yabanci_Ot_Tespiti_Rapor.pdf")

    # ---------- Örnek kesitler ----------
    # Sonuçlar önceden hesaplanmıştır: sunucu bu videoları yeniden analiz etmez,
    # bu yüzden yavaş ücretsiz sunucuda bile örnekler anında açılır.
    @app.get("/api/examples")
    def examples_list():
        manifest = config.EXAMPLES_DIR / "manifest.json"
        if not manifest.exists():
            return jsonify([])
        items = json.loads(manifest.read_text(encoding="utf-8"))
        return jsonify([
            # "media" yeni alan; eski manifest'lerdeki "video" alanı da kabul edilir.
            {**it, "kind": it.get("kind", "video"),
             "media_url": f"/examples/{it.get('media') or it['video']}",
             "poster_url": f"/examples/{it['poster']}",
             "result_url": f"/examples/{it['result']}"}
            for it in items
        ])

    @app.get("/examples/<path:filename>")
    def example_files(filename: str):
        return send_from_directory(config.EXAMPLES_DIR, filename, max_age=86400)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "max_upload_mb": config.MAX_UPLOAD_MB,
                        "report": config.REPORT_PATH.exists(), **jobs.detector.info()})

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

    @app.post("/api/images")
    def upload_image():
        # Fotoğraf tek karedir (CPU'da ~60 ms); iş kuyruğuna gerek yok, sonucu hemen dönüyoruz.
        file = request.files.get("image")
        if file is None or not file.filename:
            return jsonify({"error": "'image' alanında fotoğraf bekleniyor."}), 400
        ext = Path(file.filename).suffix.lower()
        if ext not in config.IMAGE_EXTENSIONS:
            hint = " iPhone'da Ayarlar > Kamera > Biçimler > 'En Uyumlu' seç." if ext in {".heic", ".heif"} else ""
            return jsonify({"error": f"Bu fotoğraf biçimi desteklenmiyor ({ext}).{hint}",
                            "allowed": sorted(config.IMAGE_EXTENSIONS)}), 415
        path = config.UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
        file.save(path)
        try:
            return jsonify(jobs.detector.process_image(path))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 422
        finally:
            path.unlink(missing_ok=True)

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
    create_app().run(host="0.0.0.0", port=5001, debug=False)

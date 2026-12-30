"""API testleri. Gerçek model yerine sahte (fake) dedektör kullanır; saniyeler içinde biter.

Çalıştırma:  pytest -q
"""
import io
import time

import pytest

from backend.app import create_app


class FakeDetector:
    def info(self):
        return {"model": "fake.pt", "is_fallback": False, "classes": ["crop", "weed"],
                "conf_threshold": 0.35, "sample_fps": 5}

    def process_image(self, path):
        return {"kind": "image", "image": {"width": 4, "height": 3},
                "boxes": [{"x": .1, "y": .1, "w": .2, "h": .2, "label": "weed", "conf": .9, "is_weed": True}],
                "summary": {"weed_count": 1, "other_count": 0, "detections_per_class": {"weed": 1}},
                "model": self.info()}

    def process_video(self, path, on_progress=None):
        if on_progress:
            on_progress(0.5)
        return {
            "video": {"fps": 25, "frame_count": 50, "width": 640, "height": 480, "duration": 2.0},
            "sample_interval": 0.2,
            "frames": [{"t": 0.0, "boxes": [{"x": .1, "y": .1, "w": .2, "h": .2, "label": "weed",
                                             "conf": .9, "is_weed": True}]}],
            "summary": {"analysed_frames": 1, "weed_frames": 1, "weed_frame_ratio": 1.0,
                        "detections_per_class": {"weed": 1}},
            "model": self.info(),
        }


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.config.UPLOAD_DIR", tmp_path)
    return create_app(detector=FakeDetector()).test_client()


def wait_done(client, job_id, timeout=5):
    end = time.time() + timeout
    while time.time() < end:
        job = client.get(f"/api/jobs/{job_id}").get_json()
        if job["status"] in ("done", "error"):
            return job
        time.sleep(0.05)
    raise TimeoutError


def test_health(client):
    assert client.get("/api/health").get_json()["status"] == "ok"


def test_upload_and_result(client):
    data = {"video": (io.BytesIO(b"fake"), "tarla.mp4")}
    res = client.post("/api/videos", data=data, content_type="multipart/form-data")
    assert res.status_code == 202
    job = wait_done(client, res.get_json()["id"])
    assert job["status"] == "done"
    result = client.get(f"/api/jobs/{job['id']}/result").get_json()
    assert result["summary"]["weed_frames"] == 1


def test_rejects_bad_extension(client):
    data = {"video": (io.BytesIO(b"x"), "kotu.exe")}
    res = client.post("/api/videos", data=data, content_type="multipart/form-data")
    assert res.status_code == 415


def test_missing_file(client):
    assert client.post("/api/videos").status_code == 400


def test_unknown_job(client):
    assert client.get("/api/jobs/yok").status_code == 404


def test_report_view_and_download(client):
    view = client.get("/rapor")
    assert view.status_code == 200 and view.mimetype == "application/pdf"
    assert "attachment" not in view.headers.get("Content-Disposition", "")
    dl = client.get("/rapor/indir")
    assert dl.status_code == 200 and "attachment" in dl.headers["Content-Disposition"]


def test_old_info_page_removed(client):
    assert client.get("/yontem").status_code == 404


def test_examples_empty_without_manifest(client, tmp_path, monkeypatch):
    monkeypatch.setattr("backend.config.EXAMPLES_DIR", tmp_path / "yok")
    assert client.get("/api/examples").get_json() == []


def test_examples_listed_and_served(client, tmp_path, monkeypatch):
    ex = tmp_path / "ex"
    ex.mkdir()
    (ex / "manifest.json").write_text(
        '[{"id":"a","title":"A","video":"a.mp4","poster":"a.jpg","result":"a.json"}]', encoding="utf-8")
    (ex / "a.json").write_text('{"frames": []}', encoding="utf-8")
    monkeypatch.setattr("backend.config.EXAMPLES_DIR", ex)
    items = client.get("/api/examples").get_json()
    assert items[0]["result_url"] == "/examples/a.json"
    assert client.get(items[0]["result_url"]).get_json() == {"frames": []}
    assert client.get("/examples/../backend/app.py").status_code == 404


def test_health_reports_upload_limit(client):
    info = client.get("/api/health").get_json()
    assert info["max_upload_mb"] > 0 and info["report"] is True


def test_image_upload_returns_result_immediately(client, tmp_path):
    data = {"image": (io.BytesIO(b"fake"), "tarla.jpg")}
    res = client.post("/api/images", data=data, content_type="multipart/form-data")
    assert res.status_code == 200
    body = res.get_json()
    assert body["kind"] == "image" and body["summary"]["weed_count"] == 1
    assert not list(tmp_path.glob("*.jpg"))          # geçici dosya silinmiş olmalı


def test_image_heic_rejected_with_hint(client):
    data = {"image": (io.BytesIO(b"x"), "IMG_0001.HEIC")}
    res = client.post("/api/images", data=data, content_type="multipart/form-data")
    assert res.status_code == 415 and "En Uyumlu" in res.get_json()["error"]


def test_image_missing_file(client):
    assert client.post("/api/images").status_code == 400

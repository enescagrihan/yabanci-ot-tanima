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


def test_method_page_and_documents(client):
    assert client.get("/yontem").status_code == 200
    doc = client.get("/docs/literatur_taramasi.md")
    assert doc.status_code == 200 and "Kaynakça" in doc.get_data(as_text=True)
    assert client.get("/assets/nasil_taniyor.svg").status_code == 200
    assert client.get("/static/vendor/marked.esm.js").status_code == 200

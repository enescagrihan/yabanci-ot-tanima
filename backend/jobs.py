"""Arka plan iş (job) yönetimi.

Neden gerekli? 1 dakikalık bir videoyu işlemek CPU'da dakikalar sürebilir.
Bunu HTTP isteğinin içinde yaparsak tarayıcı/proxy zaman aşımına düşer.
Çözüm: isteği hemen 202 Accepted ile döndür, işi arka planda yap, frontend
durumu belli aralıklarla sorsun (polling).

MVP için bellek içi (in-memory) bir sözlük + tek işçili ThreadPoolExecutor
yeterli. Üretimde bunun yerini Celery/RQ + Redis alır.
"""
from __future__ import annotations

import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from .detector import BaseDetector

log = logging.getLogger(__name__)


@dataclass
class Job:
    id: str
    video_path: Path
    status: str = "queued"  # queued -> processing -> done | error
    progress: float = 0.0
    error: str | None = None
    result: dict | None = field(default=None, repr=False)

    def public(self) -> dict:
        return {"id": self.id, "status": self.status, "progress": round(self.progress, 3),
                "error": self.error}


class JobManager:
    def __init__(self, detector: BaseDetector):
        self.detector = detector
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        # Tek işçi: model tek, CPU/GPU tek. Paralel çalıştırmak hızlandırmaz,
        # sadece bellek tüketir ve modeli thread-safe olmayan şekilde kullanır.
        self._executor = ThreadPoolExecutor(max_workers=1)

    def submit(self, video_path: Path) -> Job:
        job = Job(id=uuid.uuid4().hex, video_path=video_path)
        with self._lock:
            self._jobs[job.id] = job
        self._executor.submit(self._run, job)
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def _run(self, job: Job) -> None:
        job.status = "processing"

        def on_progress(p: float) -> None:
            job.progress = p

        try:
            job.result = self.detector.process_video(job.video_path, on_progress)
            job.progress = 1.0
            job.status = "done"
        except Exception as exc:  # işi düşür ama sunucuyu düşürme
            log.exception("Job %s başarısız", job.id)
            job.status = "error"
            job.error = str(exc)
        finally:
            job.video_path.unlink(missing_ok=True)  # disk dolmasın

import enum
import logging
import queue
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

logger = logging.getLogger("app.jobs")


class JobStatus(enum.StrEnum):
    queued = "queued"
    running = "running"
    done = "done"
    failed = "failed"


@dataclass
class Job:
    kind: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    status: JobStatus = JobStatus.queued
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: dict | None = None
    error: str | None = None


class JobQueue:
    def __init__(self):
        self._queue: queue.Queue = queue.Queue()
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, name="job-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._thread and self._thread.is_alive():
            self._queue.put(None)
            self._thread.join(timeout=10)
        self._thread = None

    def submit(self, kind: str, func: Callable[..., dict], *args) -> Job:
        job = Job(kind=kind)
        with self._lock:
            self._jobs[job.id] = job
        self._queue.put((job, func, args))
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                break
            job, func, args = item
            job.status = JobStatus.running
            job.started_at = datetime.now(UTC)
            try:
                job.result = func(*args)
                job.status = JobStatus.done
            except Exception as exc:
                logger.exception("Job %s failed", job.id)
                job.error = str(exc) or type(exc).__name__
                job.status = JobStatus.failed
            finally:
                job.finished_at = datetime.now(UTC)


job_queue = JobQueue()


def get_job_queue() -> JobQueue:
    return job_queue

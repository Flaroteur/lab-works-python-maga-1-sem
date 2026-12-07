"""Репозиторий задач в памяти (InMemoryJobRepository, этап Б ЛР 3).

Задачи и отчёты хранятся отдельно в словарях; все операции защищены
``threading.Lock``. Только стандартная библиотека.
"""

from __future__ import annotations

import threading
import time
from dataclasses import replace

from lab1_intake.models import AnalysisReport

from .errors import NotFoundError
from .models import AnalysisJob, JobStatus
from .repository import JobRepository


class InMemoryJobRepository(JobRepository):
    """Репозиторий задач в оперативной памяти.

    ``dict`` для задач, ``dict`` для отчётов, ``dict`` для ключей
    идемпотентности; ``threading.Lock`` гарантирует безопасность доступа из
    нескольких потоков.
    """

    def __init__(self) -> None:
        self._jobs: dict[str, AnalysisJob] = {}
        self._reports: dict[str, AnalysisReport] = {}
        self._keys: dict[str, str] = {}  # idempotency_key -> job_id
        self._lock = threading.Lock()

    def add(self, job: AnalysisJob, idempotency_key: str | None = None) -> None:
        with self._lock:
            self._jobs[job.job_id] = job
            if idempotency_key is not None:
                self._keys[idempotency_key] = job.job_id

    def get(self, job_id: str) -> AnalysisJob | None:
        with self._lock:
            return self._jobs.get(job_id)

    def update_status(
        self,
        job_id: str,
        status: JobStatus,
        started_at: float | None = None,
        finished_at: float | None = None,
        error: str | None = None,
    ) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise NotFoundError(f"задача {job_id} не найдена")
            self._jobs[job_id] = replace(
                job,
                status=status,
                started_at=job.started_at if started_at is None else started_at,
                finished_at=job.finished_at if finished_at is None else finished_at,
                error=job.error if error is None else error,
            )

    def save_report(self, job_id: str, report: AnalysisReport) -> None:
        with self._lock:
            if job_id not in self._jobs:
                raise NotFoundError(f"задача {job_id} не найдена")
            self._reports[job_id] = report
            self._jobs[job_id] = replace(
                self._jobs[job_id],
                status=JobStatus.succeeded,
                finished_at=time.time(),
            )

    def list_all(self) -> list[AnalysisJob]:
        with self._lock:
            return list(self._jobs.values())

    def find_by_idempotency_key(self, key: str) -> AnalysisJob | None:
        with self._lock:
            job_id = self._keys.get(key)
            if job_id is None:
                return None
            return self._jobs.get(job_id)

    def get_report(self, job_id: str) -> AnalysisReport | None:
        with self._lock:
            return self._reports.get(job_id)

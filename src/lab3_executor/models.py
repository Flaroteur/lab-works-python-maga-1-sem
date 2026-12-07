"""Модель задачи исполнения (заглушка, логика реализуется в Фазе 3)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class JobStatus(Enum):
    pending = "pending"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"
    timeout = "timeout"


@dataclass(frozen=True)
class AnalysisJob:
    job_id: str = ""
    submission_id: str = ""
    submission_hash: str = ""
    analyzer_id: str = ""
    config_hash: str = ""
    status: JobStatus = JobStatus.pending
    attempt_no: int = 0
    created_at: float | None = None
    started_at: float | None = None
    finished_at: float | None = None
    error: str | None = None


@dataclass(frozen=True)
class JobResult:
    job_id: str = ""
    status: JobStatus = JobStatus.pending
    report: object | None = None
    error: str | None = None

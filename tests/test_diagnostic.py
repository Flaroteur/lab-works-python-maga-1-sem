"""Тесты диагностического отчёта ЛР 4 (шаг 6.8).

Только стандартная библиотека + pytest. Данные — синтетические.
"""

from __future__ import annotations

import pytest

from lab3_executor.models import JobStatus
from lab4_release.diagnostic import diagnostic_report
from lab4_release.models import JobAttempt


def _make_attempt(
    attempt_id: str,
    job_id: str = "job-1",
    attempt_no: int = 1,
    status: JobStatus = JobStatus.running,
    finished_at: float | None = None,
    duration_ms: int = 0,
    error_code: str | None = None,
    correlation_id: str = "corr-1",
    analyzer_version: str = "0.4.0",
) -> JobAttempt:
    return JobAttempt(
        attempt_id=attempt_id,
        job_id=job_id,
        attempt_no=attempt_no,
        status=status,
        started_at=1705312800.0,
        finished_at=finished_at,
        duration_ms=duration_ms,
        error_code=error_code,
        analyzer_version=analyzer_version,
        correlation_id=correlation_id,
    )


def test_summary_keys(lab4_attempt_repo):
    """Сводка содержит ключи by_status, total_duration_ms, total_retries."""
    repo = lab4_attempt_repo
    repo.add_attempt(
        _make_attempt("a-1", status=JobStatus.succeeded, finished_at=1.0, duration_ms=10)
    )

    report = diagnostic_report(repo)

    assert "by_status" in report
    assert "total_duration_ms" in report
    assert "total_retries" in report
    assert "total_jobs" in report
    assert "problems" in report


def test_counts(lab4_attempt_repo):
    """Конкретные числа на смешанном наборе попыток (running/failed/succeeded, retry attempt_no=2)."""
    repo = lab4_attempt_repo
    repo.add_attempt(
        _make_attempt("a-1", job_id="job-1", attempt_no=1, status=JobStatus.running, duration_ms=0)
    )
    repo.add_attempt(
        _make_attempt(
            "a-2",
            job_id="job-1",
            attempt_no=2,
            status=JobStatus.failed,
            finished_at=2.0,
            duration_ms=50,
            error_code="TRANSIENT",
        )
    )
    repo.add_attempt(
        _make_attempt(
            "a-3",
            job_id="job-2",
            attempt_no=1,
            status=JobStatus.succeeded,
            finished_at=3.0,
            duration_ms=30,
        )
    )

    report = diagnostic_report(repo)

    assert report["by_status"] == {"running": 1, "failed": 1, "succeeded": 1}
    assert report["total_duration_ms"] == 80
    assert report["total_jobs"] == 2
    assert report["total_retries"] == 1  # 3 попытки, 2 уникальных job_id
    assert report["problems"] == [
        {
            "job_id": "job-1",
            "correlation_id": "corr-1",
            "error_code": "TRANSIENT",
            "attempt_no": 2,
        }
    ]


def test_empty_repo(lab4_attempt_repo):
    """Пустой репозиторий → нули и пустые контейнеры, без ошибок."""
    repo = lab4_attempt_repo

    report = diagnostic_report(repo)

    assert report["by_status"] == {}
    assert report["total_duration_ms"] == 0
    assert report["total_retries"] == 0
    assert report["total_jobs"] == 0
    assert report["problems"] == []

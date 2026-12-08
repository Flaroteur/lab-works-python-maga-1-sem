"""Тесты точек остановки ЛР 4 (шаг 6.4).

Только стандартная библиотека + pytest. Данные — синтетические.
"""

from __future__ import annotations

import pytest

from lab3_executor.models import JobStatus
from lab4_release.crash_points import crash_after_compute, crash_after_save
from lab4_release.errors import RecoveryError
from lab4_release.models import JobAttempt


def _make_attempt(
    job_id: str = "job-1", attempt_no: int = 1, attempt_id: str = "attempt-1"
) -> JobAttempt:
    return JobAttempt(
        attempt_id=attempt_id,
        job_id=job_id,
        attempt_no=attempt_no,
        status=JobStatus.running,
        started_at=1705312800.0,
        finished_at=None,
        duration_ms=0,
        error_code=None,
        analyzer_version="0.4.0",
        correlation_id="corr-1",
    )


def test_crash_after_compute(lab4_attempt_repo):
    """Точка 1: после вычисления, до сохранения — RecoveryError с кодом crash_after_compute;
    попытка running без finished_at лежит в репозитории до вызова и остаётся неизменной после исключения."""
    repo = lab4_attempt_repo
    attempt = _make_attempt()
    repo.add_attempt(attempt)
    before = repo.list_attempts()

    with pytest.raises(RecoveryError) as excinfo:
        crash_after_compute(job_id=attempt.job_id, attempt_no=attempt.attempt_no)

    assert excinfo.value.code == "crash_after_compute"
    after = repo.list_attempts()
    assert after == before
    assert after[0].status == JobStatus.running
    assert after[0].finished_at is None


def test_crash_after_save(lab4_attempt_repo):
    """Точка 2: после сохранения, до подтверждения статуса succeeded — RecoveryError с кодом crash_after_save;
    попытка running без finished_at осталась в репозитории и не изменилась."""
    repo = lab4_attempt_repo
    attempt = _make_attempt()
    repo.add_attempt(attempt)
    before = repo.list_attempts()

    with pytest.raises(RecoveryError) as excinfo:
        crash_after_save(job_id=attempt.job_id, attempt_no=attempt.attempt_no)

    assert excinfo.value.code == "crash_after_save"
    after = repo.list_attempts()
    assert after == before
    assert after[0].status == JobStatus.running
    assert after[0].finished_at is None

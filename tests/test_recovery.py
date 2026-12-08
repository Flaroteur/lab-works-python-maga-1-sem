"""Тесты восстановления после перезапуска ЛР 4 (шаг 6.5).

Только стандартная библиотека + pytest. Данные — синтетические.
"""

from __future__ import annotations

import pytest

from lab3_executor.models import JobStatus
from lab4_release.errors import RecoveryError
from lab4_release.models import JobAttempt
from lab4_release.recovery import recover_unfinished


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


def test_recover_unfinished(lab4_attempt_repo):
    """Одна unfinished и одна finished попытка: возвращается только unfinished,
    оригинал не изменён, добавлена новая pending-попытка с attempt_no+1."""
    repo = lab4_attempt_repo
    unfinished = _make_attempt("a-1", attempt_no=1)
    finished = _make_attempt(
        "a-2", attempt_no=1, status=JobStatus.succeeded, finished_at=1705312900.0
    )
    repo.add_attempt(unfinished)
    repo.add_attempt(finished)

    recovered = recover_unfinished(repo, policy="retry")

    assert len(recovered) == 1
    assert recovered[0] == unfinished
    # оригинал не изменён (история неизменяема)
    assert repo.list_attempts()[0] == unfinished
    assert repo.list_attempts()[0].finished_at is None
    # добавлена новая запись
    attempts = repo.list_attempts()
    assert len(attempts) == 3
    new_attempt = attempts[2]
    assert new_attempt.attempt_id != unfinished.attempt_id
    assert new_attempt.job_id == unfinished.job_id
    assert new_attempt.attempt_no == unfinished.attempt_no + 1
    assert new_attempt.status == JobStatus.pending
    assert new_attempt.started_at is None
    assert new_attempt.finished_at is None
    assert new_attempt.duration_ms == 0
    assert new_attempt.error_code is None
    assert new_attempt.correlation_id == unfinished.correlation_id
    assert new_attempt.analyzer_version == unfinished.analyzer_version


def test_recover_unfinished_policy_fail(lab4_attempt_repo):
    """policy=fail: новая попытка failed с error_code=recovery_failed,
    finished_at=time.time(), duration_ms сохранён из оригинала."""
    repo = lab4_attempt_repo
    unfinished = _make_attempt("a-1", attempt_no=1, duration_ms=123)
    repo.add_attempt(unfinished)

    recover_unfinished(repo, policy="fail")

    attempts = repo.list_attempts()
    assert len(attempts) == 2
    new_attempt = attempts[1]
    assert new_attempt.attempt_no == unfinished.attempt_no + 1
    assert new_attempt.status == JobStatus.failed
    assert new_attempt.finished_at is not None
    assert new_attempt.error_code == "recovery_failed"
    assert new_attempt.duration_ms == unfinished.duration_ms
    assert new_attempt.job_id == unfinished.job_id


def test_recover_unfinished_invalid_policy(lab4_attempt_repo):
    """Неизвестная политика → RecoveryError с кодом invalid_policy."""
    repo = lab4_attempt_repo
    repo.add_attempt(_make_attempt("a-1"))

    with pytest.raises(RecoveryError) as excinfo:
        recover_unfinished(repo, policy="unknown")
    assert excinfo.value.code == "invalid_policy"


def test_recover_unfinished_empty(lab4_attempt_repo):
    """Нет unfinished попыток → пустой список, ничего не добавляется."""
    repo = lab4_attempt_repo
    done = _make_attempt(
        "a-1", status=JobStatus.succeeded, finished_at=1705312900.0
    )
    repo.add_attempt(done)

    recovered = recover_unfinished(repo, policy="retry")

    assert recovered == []
    assert repo.list_attempts() == [done]

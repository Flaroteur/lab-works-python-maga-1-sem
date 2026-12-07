"""Тесты проверки ключа идемпотентности (шаг 7.4).

Проверяются оба бэкенда репозитория: in-memory и SQLite.
"""

from __future__ import annotations

import pytest

from lab3_executor.errors import IdempotencyConflictError
from lab3_executor.models import AnalysisJob, JobStatus
from lab3_executor.repository_memory import InMemoryJobRepository
from lab3_executor.repository_sqlite import SqliteJobRepository
from lab3_executor.idempotency import check_idempotency


def _job(job_id: str, submission_hash: str) -> AnalysisJob:
    return AnalysisJob(
        job_id=job_id,
        submission_id="sub-1",
        submission_hash=submission_hash,
        analyzer_id="length",
        config_hash="cfg-1",
        status=JobStatus.pending,
        attempt_no=0,
        created_at=1.0,
    )


@pytest.fixture(
    params=[
        pytest.param(lambda _db: InMemoryJobRepository(), id="memory"),
        pytest.param(
            lambda temp_sqlite_db: SqliteJobRepository(temp_sqlite_db), id="sqlite"
        ),
    ]
)
def repo(request, temp_sqlite_db):
    return request.param(temp_sqlite_db)


def test_free_key_returns_none(repo):
    assert check_idempotency("k-1", "h-1", "length", "cfg-1", repo) is None


def test_same_key_same_load_returns_same_job_id(repo):
    job = _job("job-1", "h-1")
    repo.add(job, idempotency_key="k-1")
    found = check_idempotency("k-1", "h-1", "length", "cfg-1", repo)
    assert found == "job-1"


def test_same_key_different_submission_hash_conflict(repo):
    repo.add(_job("job-1", "h-1"), idempotency_key="k-1")
    with pytest.raises(IdempotencyConflictError) as exc:
        check_idempotency("k-1", "h-2", "length", "cfg-1", repo)
    assert exc.value.code == "idempotency_conflict"

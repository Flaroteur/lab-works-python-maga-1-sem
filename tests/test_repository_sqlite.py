"""Тесты SqliteJobRepository (шаг 7.3).

Фикстура ``temp_sqlite_db`` из ``conftest.py`` — временный файл ``.db``.
"""

from __future__ import annotations

import sqlite3
import time

import pytest

from lab1_intake.models import AnalysisReport, Evidence
from lab3_executor.errors import NotFoundError
from lab3_executor.models import AnalysisJob, JobStatus
from lab3_executor.repository_sqlite import SqliteJobRepository


def _job(
    job_id: str = "job-1",
    submission_hash: str = "hash-a",
    status: JobStatus = JobStatus.pending,
) -> AnalysisJob:
    return AnalysisJob(
        job_id=job_id,
        submission_id="sub-1",
        submission_hash=submission_hash,
        analyzer_id="length",
        config_hash="cfg-1",
        status=status,
        attempt_no=0,
        created_at=time.time(),
    )


def _report() -> AnalysisReport:
    return AnalysisReport(
        analyzer_id="length",
        analyzer_version="1.0",
        score=0.5,
        rubric_feedback="ok",
        similarity=None,
        evidence=[Evidence(field="text", start=0, end=5)],
    )


def test_add_and_get(temp_sqlite_db):
    repo = SqliteJobRepository(temp_sqlite_db)
    job = _job()
    repo.add(job)
    assert repo.get(job.job_id) == job
    assert repo.get("missing") is None


def test_update_status(temp_sqlite_db):
    repo = SqliteJobRepository(temp_sqlite_db)
    repo.add(_job())
    started = time.time()
    repo.update_status("job-1", JobStatus.running, started_at=started)
    job = repo.get("job-1")
    assert job.status == JobStatus.running
    assert job.started_at == started
    finished = time.time()
    repo.update_status("job-1", JobStatus.succeeded, finished_at=finished)
    job = repo.get("job-1")
    assert job.status == JobStatus.succeeded
    assert job.finished_at == finished


def test_update_status_unknown_raises(temp_sqlite_db):
    repo = SqliteJobRepository(temp_sqlite_db)
    with pytest.raises(NotFoundError):
        repo.update_status("nope", JobStatus.failed)


def test_save_report_marks_succeeded(temp_sqlite_db):
    repo = SqliteJobRepository(temp_sqlite_db)
    repo.add(_job())
    repo.update_status("job-1", JobStatus.running, started_at=time.time())
    repo.save_report("job-1", _report())
    job = repo.get("job-1")
    assert job.status == JobStatus.succeeded
    assert job.finished_at is not None


def test_list_all(temp_sqlite_db):
    repo = SqliteJobRepository(temp_sqlite_db)
    repo.add(_job("job-1", "hash-a"))
    repo.add(_job("job-2", "hash-b"))
    assert {job.job_id for job in repo.list_all()} == {"job-1", "job-2"}


def test_new_instance_sees_previous_data(temp_sqlite_db):
    repo = SqliteJobRepository(temp_sqlite_db)
    repo.add(_job())
    repo.update_status("job-1", JobStatus.running, started_at=time.time())
    repo.save_report("job-1", _report())

    again = SqliteJobRepository(temp_sqlite_db)
    assert again.get("job-1").status == JobStatus.succeeded
    assert again.get("job-1").finished_at is not None
    assert len(again.list_all()) == 1


def test_rollback_on_save_error(temp_sqlite_db):
    """Ошибка внутри транзакции сохранения откатывает статус: не стал
    succeeded без отчёта; соединение остаётся рабочим."""
    repo = SqliteJobRepository(temp_sqlite_db)
    repo.add(_job())
    repo.update_status("job-1", JobStatus.running, started_at=time.time())

    bad_report = AnalysisReport(
        analyzer_id="length",
        analyzer_version="1.0",
        score=None,
        rubric_feedback=object(),  # type: ignore[arg-type] — несериализуемое
        similarity=None,
        evidence=[],
    )
    # ошибка внутри транзакции (неподдерживаемый тип параметра) → ROLLBACK
    with pytest.raises(sqlite3.ProgrammingError):
        repo.save_report("job-1", bad_report)

    job = repo.get("job-1")
    assert job.status == JobStatus.running
    assert job.finished_at is None

    # тот же экземпляр продолжает работать после отката
    repo.update_status("job-1", JobStatus.succeeded, finished_at=time.time())
    assert repo.get("job-1").status == JobStatus.succeeded


def test_idempotency_key_unique(temp_sqlite_db):
    repo = SqliteJobRepository(temp_sqlite_db)
    repo.add(_job(), idempotency_key="k-1")
    with pytest.raises(sqlite3.IntegrityError):
        repo.add(_job(job_id="job-2"), idempotency_key="k-1")

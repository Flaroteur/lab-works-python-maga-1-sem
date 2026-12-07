"""Контрактные тесты репозитория задач (шаг 7.7 плана ЛР 3).

Один набор тестов для ``InMemoryJobRepository`` и ``SqliteJobRepository`` —
оба реализуют ``JobRepository`` из ``repository.py``. Параметризация по
бэкендам (memory + sqlite); для SQLite используется фикстура
``temp_sqlite_db`` из ``conftest.py``.

Только стандартная библиотека + pytest; тестовые фикстуры синтетические.
"""

from __future__ import annotations

import time

import pytest

from lab1_intake.models import AnalysisReport, Evidence
from lab3_executor.errors import NotFoundError
from lab3_executor.models import AnalysisJob, JobStatus
from lab3_executor.repository_memory import InMemoryJobRepository
from lab3_executor.repository_sqlite import SqliteJobRepository


def _job(
    job_id: str = "job-1",
    submission_hash: str = "hash-a",
    status: JobStatus = JobStatus.pending,
) -> AnalysisJob:
    """Синтетическая задача (не мутируется репозиторием)."""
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
    """Синтетический отчёт анализатора."""
    return AnalysisReport(
        analyzer_id="length",
        analyzer_version="1.0",
        score=0.5,
        rubric_feedback="ok",
        similarity=None,
        evidence=[Evidence(field="text", start=0, end=5)],
    )


@pytest.fixture(params=["memory", "sqlite"])
def repository(request, temp_sqlite_db):
    """Репозиторий по параметру: in-memory или SQLite (временный ``.db``)."""
    if request.param == "memory":
        repo = InMemoryJobRepository()
    else:
        repo = SqliteJobRepository(temp_sqlite_db)
    yield repo
    if request.param == "sqlite":
        repo.close()


def _stored_report(repo, job_id: str):
    """Прочитать сохранённый отчёт из внутреннего хранилища репозитория.

    Публичного геттера отчёта в ``JobRepository`` нет; доступ нужен только
    для проверки факта сохранения (отчёт не None).

    shortcut: нет публичного геттера отчёта в интерфейсе, поэтому читается
    внутреннее хранилище; достаточно для проверки факта сохранения.
    """
    if isinstance(repo, InMemoryJobRepository):
        return repo._reports.get(job_id)
    row = repo._conn.execute(
        "SELECT 1 FROM reports WHERE job_id = ?", (job_id,)
    ).fetchone()
    return row


def test_add_and_get(repository):
    """Добавление job и получение по job_id — все поля совпадают."""
    job = _job()
    repository.add(job)
    got = repository.get(job.job_id)
    assert got == job
    assert got.submission_id == job.submission_id
    assert got.submission_hash == job.submission_hash
    assert got.analyzer_id == job.analyzer_id
    assert got.config_hash == job.config_hash
    assert got.status == JobStatus.pending
    assert repository.get("missing") is None


def test_list_all(repository):
    """Добавление нескольких job — list_all возвращает все."""
    repository.add(_job("job-1", "hash-a"))
    repository.add(_job("job-2", "hash-b"))
    repository.add(_job("job-3", "hash-c"))
    assert {job.job_id for job in repository.list_all()} == {
        "job-1",
        "job-2",
        "job-3",
    }


def test_update_status(repository):
    """Переход pending -> running -> succeeded/failed с отслеживанием времени."""
    repository.add(_job())
    started = time.time()
    repository.update_status("job-1", JobStatus.running, started_at=started)
    job = repository.get("job-1")
    assert job.status == JobStatus.running
    assert job.started_at == started

    finished = time.time()
    repository.update_status("job-1", JobStatus.succeeded, finished_at=finished)
    job = repository.get("job-1")
    assert job.status == JobStatus.succeeded
    assert job.finished_at == finished
    assert job.started_at == started  # ранее заданное не затерто
    assert job.error is None

    # альтернативная ветка: pending -> failed
    repository.add(_job("job-fail", status=JobStatus.pending))
    repository.update_status("job-fail", JobStatus.failed, error=" boom")
    fail_job = repository.get("job-fail")
    assert fail_job.status == JobStatus.failed
    assert fail_job.error == " boom"


def test_save_report(repository):
    """Сохранение AnalysisReport — задача становится succeeded, отчёт доступен."""
    repository.add(_job())
    repository.update_status("job-1", JobStatus.running, started_at=time.time())
    report = _report()
    repository.save_report("job-1", report)
    job = repository.get("job-1")
    assert job.status == JobStatus.succeeded
    assert job.finished_at is not None
    assert _stored_report(repository, "job-1") is not None


def test_atomic_write_succeeded_with_report(repository):
    """После save_report задача в статусе succeeded и отчёт не None (атомарность)."""
    repository.add(_job())
    repository.save_report("job-1", _report())
    job = repository.get("job-1")
    assert job.status == JobStatus.succeeded
    assert job.finished_at is not None
    assert _stored_report(repository, "job-1") is not None


def test_not_found(repository):
    """Операции над несуществующим job -> NotFoundError (get -> None)."""
    assert repository.get("missing") is None
    with pytest.raises(NotFoundError):
        repository.update_status("missing", JobStatus.failed)
    with pytest.raises(NotFoundError):
        repository.save_report("missing", _report())

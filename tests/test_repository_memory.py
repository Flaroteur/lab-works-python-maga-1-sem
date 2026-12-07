"""Тесты InMemoryJobRepository (шаг 7.2).

Только стандартная библиотека; фикстуры — синтетические.
"""

from __future__ import annotations

import threading
import time

import pytest

from lab1_intake.models import AnalysisReport, Evidence
from lab3_executor.errors import NotFoundError
from lab3_executor.models import AnalysisJob, JobStatus
from lab3_executor.repository_memory import InMemoryJobRepository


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


def test_add_and_get():
    repo = InMemoryJobRepository()
    job = _job()
    repo.add(job)
    assert repo.get(job.job_id) is job
    assert repo.get("missing") is None


def test_list_all():
    repo = InMemoryJobRepository()
    repo.add(_job("job-1"))
    repo.add(_job("job-2"))
    assert {job.job_id for job in repo.list_all()} == {"job-1", "job-2"}


def test_update_status():
    repo = InMemoryJobRepository()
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
    assert job.error is None


def test_update_status_unknown_raises():
    repo = InMemoryJobRepository()
    with pytest.raises(NotFoundError):
        repo.update_status("nope", JobStatus.failed)


def test_save_report_marks_succeeded():
    repo = InMemoryJobRepository()
    repo.add(_job())
    repo.update_status("job-1", JobStatus.running, started_at=time.time())
    repo.save_report("job-1", _report())
    job = repo.get("job-1")
    assert job.status == JobStatus.succeeded
    assert job.finished_at is not None


def test_save_report_unknown_raises():
    repo = InMemoryJobRepository()
    with pytest.raises(NotFoundError):
        repo.save_report("nope", _report())


def test_concurrent_adds():
    repo = InMemoryJobRepository()
    errors: list[BaseException] = []

    def worker(index: int) -> None:
        try:
            repo.add(_job(f"job-{index}"))
        except BaseException as exc:  # noqa: BLE001 — собираем ошибки потоков
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(50)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not errors, errors
    assert len(repo.list_all()) == 50

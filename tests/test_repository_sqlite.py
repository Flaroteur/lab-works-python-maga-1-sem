"""Тесты SqliteJobRepository (шаг 7.3).

Фикстура ``temp_sqlite_db`` из ``conftest.py`` — временный файл ``.db``.
"""

from __future__ import annotations

import sqlite3
import time
from contextlib import closing

import pytest

from lab1_intake.models import AnalysisReport, Evidence
from lab3_executor.errors import IdempotencyConflictError, NotFoundError
from lab3_executor.models import AnalysisJob, JobStatus
from lab3_executor.repository_sqlite import SqliteJobRepository
from lab4_release.models import JobAttempt, TeacherDecision
from lab4_release.repository_sqlite import SqliteReleaseRepository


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


# ==== Тесты ЛР 4 (шаг 7.1) ====


def _job4(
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


def _report4() -> AnalysisReport:
    return AnalysisReport(
        analyzer_id="length",
        analyzer_version="1.0",
        score=0.5,
        rubric_feedback="ok",
        similarity=None,
        evidence=[Evidence(field="text", start=0, end=5)],
    )


def test_single_canonical_report(lab4_sqlite_repo):
    """Повторный save_report с тем же ключом идемпотентности возвращает False;
    в таблице reports остаётся одна строка."""
    repo = lab4_sqlite_repo
    repo.add(_job4(), idempotency_key="k-1")
    repo.update_status("job-1", JobStatus.running, started_at=time.time())

    assert repo.save_report("job-1", _report4(), idempotency_key="k-1") is True
    assert repo.save_report("job-1", _report4(), idempotency_key="k-1") is False

    with closing(sqlite3.connect(repo._db_path)) as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM reports WHERE job_id = ?", ("job-1",)
        ).fetchone()[0]
    assert count == 1

    job = repo.get("job-1")
    assert job.status == JobStatus.succeeded
    assert job.finished_at is not None


def test_idempotency_conflict(lab4_sqlite_repo):
    """Тот же ключ идемпотентности с другой нагрузкой -> IdempotencyConflictError."""
    repo = lab4_sqlite_repo
    repo.add(_job4(submission_hash="hash-a"), idempotency_key="k-1")
    with pytest.raises(IdempotencyConflictError):
        repo.add(
            _job4(job_id="job-2", submission_hash="hash-b"), idempotency_key="k-1"
        )


def test_attempts_roundtrip(lab4_sqlite_repo):
    """Запись и чтение JobAttempt: все значения совпадают."""
    repo = lab4_sqlite_repo
    attempt = JobAttempt(
        attempt_id="a-1",
        job_id="job-1",
        attempt_no=1,
        status=JobStatus.running,
        started_at=1705312800.0,
        finished_at=None,
        duration_ms=0,
        error_code=None,
        analyzer_version="0.4.0",
        correlation_id="corr-1",
    )
    repo.add_attempt(attempt)

    attempts = repo.list_attempts()
    assert len(attempts) == 1
    got = attempts[0]
    assert got.attempt_id == "a-1"
    assert got.job_id == "job-1"
    assert got.attempt_no == 1
    assert got.status == JobStatus.running
    assert got.started_at == 1705312800.0
    assert got.finished_at is None
    assert got.duration_ms == 0
    assert got.error_code is None
    assert got.analyzer_version == "0.4.0"
    assert got.correlation_id == "corr-1"

    updated = JobAttempt(
        attempt_id="a-1",
        job_id="job-1",
        attempt_no=1,
        status=JobStatus.succeeded,
        started_at=1705312800.0,
        finished_at=1705312801.0,
        duration_ms=1000,
        error_code=None,
        analyzer_version="0.4.0",
        correlation_id="corr-1",
    )
    repo.update_attempt(updated)
    assert repo.list_attempts() == [updated]


def test_report_roundtrip(lab4_sqlite_repo):
    """Все поля AnalysisReport (в т.ч. analyzer_version, score, similarity, evidence)
    сохраняются и восстанавливаются."""
    repo = lab4_sqlite_repo
    repo.add(_job4())

    report = AnalysisReport(
        analyzer_id="length",
        analyzer_version="2.0",
        score=0.75,
        rubric_feedback="хорошо",
        similarity=0.9,
        evidence=[Evidence(field="code", start=1, end=3), Evidence(field="text", start=5, end=9)],
    )
    assert repo.save_report("job-1", report) is True
    got = repo.get_report("job-1")
    assert got == report
    assert got.analyzer_version == "2.0"
    assert got.score == 0.75
    assert got.similarity == 0.9
    assert got.evidence == [
        Evidence(field="code", start=1, end=3),
        Evidence(field="text", start=5, end=9),
    ]


def test_teacher_decisions_history(lab4_sqlite_repo):
    """Два разных решения на один report_id сохраняются как история (нет UNIQUE на report_id)."""
    repo = lab4_sqlite_repo
    d1 = TeacherDecision(
        decision_id="d-1",
        report_id="report-1",
        teacher_id="t-1",
        outcome="no_issue",
        rationale="всё ок",
        created_at=1705312800.0,
    )
    d2 = TeacherDecision(
        decision_id="d-2",
        report_id="report-1",
        teacher_id="t-2",
        outcome="policy_violation",
        rationale="использован ИИ без ссылки",
        created_at=1705312801.0,
    )
    repo.add_decision(d1)
    repo.add_decision(d2)

    decisions = repo.list_decisions("report-1")
    assert len(decisions) == 2
    assert {d.decision_id for d in decisions} == {d1.decision_id, d2.decision_id}
    assert {d.outcome for d in decisions} == {"no_issue", "policy_violation"}
    assert {d.teacher_id for d in decisions} == {"t-1", "t-2"}


def test_reopen(lab4_temp_db):
    """Новый экземпляр репозитория на том же файле видит все данные."""
    first = SqliteReleaseRepository(lab4_temp_db)
    first.add(_job4())
    first.update_status("job-1", JobStatus.running, started_at=1.0)
    first.save_report("job-1", _report4())
    first.add_attempt(
        JobAttempt(
            attempt_id="a-1",
            job_id="job-1",
            attempt_no=1,
            status=JobStatus.succeeded,
            started_at=1.0,
            finished_at=2.0,
            duration_ms=1000,
            error_code=None,
            analyzer_version="0.4.0",
            correlation_id="corr-1",
        )
    )
    first.add_decision(
        TeacherDecision(
            decision_id="d-1",
            report_id="report-1",
            teacher_id="t-1",
            outcome="no_issue",
            rationale="ok",
            created_at=3.0,
        )
    )

    again = SqliteReleaseRepository(lab4_temp_db)
    assert again.get("job-1").status == JobStatus.succeeded
    assert again.get_report("job-1") == _report4()
    assert again.list_attempts() == [
        JobAttempt(
            attempt_id="a-1",
            job_id="job-1",
            attempt_no=1,
            status=JobStatus.succeeded,
            started_at=1.0,
            finished_at=2.0,
            duration_ms=1000,
            error_code=None,
            analyzer_version="0.4.0",
            correlation_id="corr-1",
        )
    ]
    assert len(again.list_decisions("report-1")) == 1


def test_rollback_on_error(lab4_sqlite_repo):
    """Ошибка сохранения несериализуемого отчёта откатывает транзакцию:
    состояние jobs не изменилось, соединение остаётся рабочим."""
    repo = lab4_sqlite_repo
    repo.add(_job4())
    repo.update_status("job-1", JobStatus.running, started_at=time.time())

    class _BadReport:
        """Несериализуемый объект вместо AnalysisReport."""

    with pytest.raises(TypeError):
        repo.save_report("job-1", _BadReport())  # type: ignore[arg-type]

    job = repo.get("job-1")
    assert job.status == JobStatus.running
    assert job.finished_at is None
    assert repo.get_report("job-1") is None

    repo.update_status("job-1", JobStatus.succeeded, finished_at=time.time())
    assert repo.get("job-1").status == JobStatus.succeeded

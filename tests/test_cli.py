"""Тесты CLI исполнения ЛР 3: submit, analyze, status, report.

Вызовы функций CLI и Executor производятся прямо в процессе (без subprocess),
фикстуры — синтетические. Используются ``Executor`` и ``InMemoryJobRepository``
прямо, а не через дочерний процесс.
"""

from __future__ import annotations

import json
import uuid

import pytest

from lab1_intake.models import AnalysisReport, Evidence
from lab1_intake.registry import register
from lab3_executor.cli import _build_parser, cmd_analyze, cmd_report, cmd_status, cmd_submit
from lab3_executor.executor import Executor
from lab3_executor.models import JobStatus
from lab3_executor.repository_memory import InMemoryJobRepository
from lab3_executor.repository_sqlite import SqliteJobRepository

SUBMISSION_RECORD = {
    "submission_id": "s-cli-1",
    "student_id": "student-1",
    "assignment_id": "lr1",
    "timestamp": "2026-01-15T10:00:00+03:00",
    "text": "alpha\n\nbeta",
    "code": "x = 1\n\nprint(x)",
    "ai_declaration": {"used": False, "description": None},
}


class _StubAnalyzer:
    """Синтетический анализатор-заглушка, возвращающий непустой отчёт."""

    analyzer_id = "cli-stub"
    analyzer_version = "1.0.0"

    def analyze(self, submission, context):
        return AnalysisReport(
            analyzer_id=self.analyzer_id,
            analyzer_version=self.analyzer_version,
            score=None,
            rubric_feedback="stub report",
            similarity=None,
            evidence=[Evidence(field="text", start=1, end=2)],
        )


register("cli-stub", lambda: _StubAnalyzer())


def _write_jsonl(tmp_path, records):
    path = tmp_path / "submissions.jsonl"
    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )
    return path


def _submit_args(tmp_path, idempotency_key=None):
    if idempotency_key is None:
        idempotency_key = str(uuid.uuid4())
    path = _write_jsonl(tmp_path, [SUBMISSION_RECORD])
    return _build_parser().parse_args(
        [
            "submit",
            str(path),
            "--analyzer-id",
            "cli-stub",
            "--config-hash",
            "cfg-cli-1",
            "--idempotency-key",
            idempotency_key,
            "--concurrency-limit",
            "3",
            "--queue-limit",
            "10",
            "--timeout",
            "5.0",
        ]
    )


def test_submit_returns_job_id_and_status(tmp_path, capsys: pytest.CaptureFixture[str]):
    executor = Executor(concurrency_limit=3, queue_limit=10, timeout=5.0)
    repo = InMemoryJobRepository()
    args = _submit_args(tmp_path)
    code = cmd_submit(args, executor, repo)
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {"jobs"}
    assert len(data["jobs"]) == 1
    job = data["jobs"][0]
    assert isinstance(job["job_id"], str) and job["job_id"]
    assert job["status"] == JobStatus.pending.value
    # репозиторий тоже получил поставленную задачу
    assert repo.get(job["job_id"]) is not None


def test_status_after_submit(tmp_path, capsys: pytest.CaptureFixture[str]):
    executor = Executor(concurrency_limit=3, queue_limit=10, timeout=5.0)
    args = _submit_args(tmp_path)
    assert cmd_submit(args, executor) == 0
    job_id = json.loads(capsys.readouterr().out)["jobs"][0]["job_id"]
    status_args = _build_parser().parse_args(["status", job_id])
    assert cmd_status(status_args, executor) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["job_id"] == job_id
    assert data["status"] == JobStatus.pending.value


def test_report_after_analyze(tmp_path, capsys: pytest.CaptureFixture[str]):
    executor = Executor(concurrency_limit=3, queue_limit=10, timeout=5.0)
    args = _submit_args(tmp_path)
    assert cmd_submit(args, executor) == 0
    job_id = json.loads(capsys.readouterr().out)["jobs"][0]["job_id"]
    analyze_args = _build_parser().parse_args(
        ["analyze", "--concurrency-limit", "3", "--queue-limit", "10", "--timeout", "5.0"]
    )
    with executor:
        assert cmd_analyze(analyze_args, executor) == 0
        results = json.loads(capsys.readouterr().out)
    assert len(results) == 1
    assert results[0]["status"] == JobStatus.succeeded.value
    report_args = _build_parser().parse_args(["report", job_id])
    assert cmd_report(report_args, executor) == 0
    report = json.loads(capsys.readouterr().out)
    assert report is not None
    assert report["analyzer_id"] == "cli-stub"
    assert report["rubric_feedback"] == "stub report"


def test_report_on_missing_job_is_json_error(capsys: pytest.CaptureFixture[str]):
    executor = Executor(concurrency_limit=3, queue_limit=10, timeout=5.0)
    report_args = _build_parser().parse_args(["report", "does-not-exist"])
    code = cmd_report(report_args, executor)
    assert code == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err
    data = json.loads(err)
    assert data["code"] == "not_found"
    assert "message" in data


def test_status_after_restart(tmp_path, temp_sqlite_db, capsys: pytest.CaptureFixture[str]):
    """Сценарий 10 §9: новый экземпляр Executor на том же .db видит
    succeeded + отчёт, сохранённые предыдущим экземпляром."""
    repo1 = SqliteJobRepository(temp_sqlite_db)
    ex1 = Executor(concurrency_limit=3, queue_limit=10, timeout=5.0, repository=repo1)
    args = _submit_args(tmp_path)
    assert cmd_submit(args, ex1) == 0
    job_id = json.loads(capsys.readouterr().out)["jobs"][0]["job_id"]
    analyze_args = _build_parser().parse_args(
        ["analyze", "--concurrency-limit", "3", "--queue-limit", "10", "--timeout", "5.0"]
    )
    with ex1:
        assert cmd_analyze(analyze_args, ex1) == 0

    # «новый процесс»: другой Executor + другой репозиторий на том же .db
    repo2 = SqliteJobRepository(temp_sqlite_db)
    ex2 = Executor(concurrency_limit=3, queue_limit=10, timeout=5.0, repository=repo2)
    assert ex2.status(job_id) == JobStatus.succeeded
    result = ex2.report(job_id)
    assert result is not None
    assert result.report is not None
    assert result.report.analyzer_id == "cli-stub"


# ==== Тесты ЛР 4 (шаг 7.2) ====

import inspect
import time

from lab3_executor.models import AnalysisJob
from lab4_release.cli import main
from lab4_release.models import JobAttempt


def _lr4_record(submission_id="s-lr4", **overrides):
    record = {
        "submission_id": submission_id,
        "student_id": "student-1",
        "assignment_id": "lr1",
        "timestamp": "2026-01-15T10:00:00+03:00",
        "text": "alpha\n\nbeta",
        "code": "x = 1\n\nprint(x)",
        "ai_declaration": {"used": False, "description": None},
    }
    record.update(overrides)
    return record


def _write_lr4_jsonl(tmp_path, records, name="submissions.jsonl"):
    path = tmp_path / name
    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )
    return path


def test_submit(tmp_path, lab4_temp_db, capsys: pytest.CaptureFixture[str]):
    path = _write_lr4_jsonl(tmp_path, [_lr4_record("s1"), _lr4_record("s2")])
    code = main(
        [
            "submit",
            str(path),
            "--db",
            str(lab4_temp_db),
            "--analyzer-id",
            "length",
            "--config-hash",
            "cfg",
            "--idempotency-key",
            "demo",
        ]
    )
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {"jobs"}
    assert len(data["jobs"]) == 2
    assert {job["job_id"] for job in data["jobs"]} == {"s1", "s2"}
    assert all(job["status"] == JobStatus.pending.value for job in data["jobs"])


def test_analyze_and_report(tmp_path, lab4_temp_db, capsys: pytest.CaptureFixture[str]):
    path = _write_lr4_jsonl(tmp_path, [_lr4_record("s1")])
    assert (
        main(
            [
                "submit",
                str(path),
                "--db",
                str(lab4_temp_db),
                "--analyzer-id",
                "length",
                "--config-hash",
                "cfg",
                "--idempotency-key",
                "demo",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        main(
            [
                "analyze",
                str(path),
                "--db",
                str(lab4_temp_db),
                "--analyzer-id",
                "length",
            ]
        )
        == 0
    )
    summary = json.loads(capsys.readouterr().out)
    assert summary["by_status"]["succeeded"] == 1
    assert summary["total_retries"] == 0
    assert main(["report", "s1", "--db", str(lab4_temp_db)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["analyzer_id"] == "length"
    assert report["rubric_feedback"]
    assert main(["status", "s1", "--db", str(lab4_temp_db)]) == 0
    status = json.loads(capsys.readouterr().out)
    assert status["status"] == JobStatus.succeeded.value


def test_teacher_decision_rationale_required(
    tmp_path, lab4_temp_db, capsys: pytest.CaptureFixture[str]
):
    path = _write_lr4_jsonl(tmp_path, [_lr4_record("s1")])
    assert (
        main(
            [
                "submit",
                str(path),
                "--db",
                str(lab4_temp_db),
                "--analyzer-id",
                "length",
                "--config-hash",
                "cfg",
                "--idempotency-key",
                "demo",
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "analyze",
                str(path),
                "--db",
                str(lab4_temp_db),
                "--analyzer-id",
                "length",
            ]
        )
        == 0
    )
    capsys.readouterr()
    # policy_violation без --rationale -> ValueError -> JSON-ошибка, exit 1
    code = main(
        [
            "teacher-decision",
            "--report-id",
            "s1",
            "--teacher-id",
            "t-1",
            "--outcome",
            "policy_violation",
            "--db",
            str(lab4_temp_db),
        ]
    )
    assert code == 1
    err = json.loads(capsys.readouterr().err)
    assert err["code"] == "error"
    assert "message" in err and "rationale" in err["message"]


def test_teacher_decision_history(
    tmp_path, lab4_temp_db, capsys: pytest.CaptureFixture[str], lab4_sqlite_repo
):
    assert (
        main(
            [
                "teacher-decision",
                "--report-id",
                "r-1",
                "--teacher-id",
                "t-1",
                "--outcome",
                "no_issue",
                "--rationale",
                "ok",
                "--db",
                str(lab4_temp_db),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "teacher-decision",
                "--report-id",
                "r-1",
                "--teacher-id",
                "t-2",
                "--outcome",
                "needs_clarification",
                "--rationale",
                "неясно",
                "--db",
                str(lab4_temp_db),
            ]
        )
        == 0
    )
    decisions = lab4_sqlite_repo.list_decisions("r-1")
    assert len(decisions) == 2
    assert {d.outcome for d in decisions} == {"no_issue", "needs_clarification"}


def test_resume(
    tmp_path, lab4_temp_db, capsys: pytest.CaptureFixture[str], lab4_sqlite_repo
):
    job = AnalysisJob(
        job_id="job-resume",
        submission_id="s1",
        submission_hash="hash-a",
        analyzer_id="length",
        config_hash="cfg",
        status=JobStatus.running,
        attempt_no=1,
        created_at=time.time(),
    )
    lab4_sqlite_repo.add(job)
    attempt = JobAttempt(
        attempt_id="att-1",
        job_id="job-resume",
        attempt_no=1,
        status=JobStatus.running,
        started_at=time.time(),
        finished_at=None,
        duration_ms=0,
        error_code=None,
        analyzer_version=None,
        correlation_id="corr-1",
    )
    lab4_sqlite_repo.add_attempt(attempt)
    code = main(["resume", "--policy", "retry", "--db", str(lab4_temp_db)])
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data["recovered"]) == 1
    assert data["recovered"][0]["job_id"] == "job-resume"
    attempts = lab4_sqlite_repo.list_attempts()
    retries = [a for a in attempts if a.attempt_id != "att-1"]
    assert len(retries) == 1
    assert retries[0].status == JobStatus.pending
    assert retries[0].attempt_no == 2


def test_backup_restore_cli(
    tmp_path, lab4_temp_db, capsys: pytest.CaptureFixture[str], lab4_sqlite_repo
):
    path = _write_lr4_jsonl(tmp_path, [_lr4_record("s1")])
    assert (
        main(
            [
                "submit",
                str(path),
                "--db",
                str(lab4_temp_db),
                "--analyzer-id",
                "length",
                "--config-hash",
                "cfg",
                "--idempotency-key",
                "demo",
            ]
        )
        == 0
    )
    backup_path = tmp_path / "release.bak.db"
    assert main(["backup", "--backup-path", str(backup_path), "--db", str(lab4_temp_db)]) == 0
    assert backup_path.is_file()
    lab4_temp_db.unlink()
    assert main(["restore", "--backup-path", str(backup_path), "--db", str(lab4_temp_db)]) == 0
    assert lab4_sqlite_repo.get("s1") is not None
    assert lab4_sqlite_repo.get("s1").status == JobStatus.pending


def test_analyzer_no_teacher_decision(
    tmp_path, lab4_temp_db, capsys: pytest.CaptureFixture[str], lab4_sqlite_repo
):
    from lab4_release import cli as cli_module

    path = _write_lr4_jsonl(tmp_path, [_lr4_record("s1")])
    assert (
        main(
            [
                "submit",
                str(path),
                "--db",
                str(lab4_temp_db),
                "--analyzer-id",
                "length",
                "--config-hash",
                "cfg",
                "--idempotency-key",
                "demo",
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "analyze",
                str(path),
                "--db",
                str(lab4_temp_db),
                "--analyzer-id",
                "length",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert lab4_sqlite_repo.list_decisions("s1") == []
    assert lab4_sqlite_repo.list_decisions("any") == []
    assert "create_decision" not in inspect.getsource(cli_module.cmd_analyze)

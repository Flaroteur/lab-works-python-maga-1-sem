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

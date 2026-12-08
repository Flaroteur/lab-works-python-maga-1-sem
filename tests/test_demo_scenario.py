"""Сквозной демо-сценарий ЛР 4: студент → анализ → решение преподавателя → отчёт.

Проверяется цепочка через ``cli.main`` прямо в процессе (без subprocess):
submit -> analyze -> teacher-decision -> report, плюс граничные случаи
решения преподавателя. БД — временная (фикстура ``lab4_temp_db``),
сдачи — текст фикстуры ``tests/fixtures/valid.jsonl`` (код из сдач не запускается).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab4_release.cli import main
from lab4_release.repository_sqlite import SqliteReleaseRepository

_FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "valid.jsonl"


def _write_fixture(tmp_path, name: str = "submissions.jsonl") -> Path:
    """Скопировать текст фикстуры valid.jsonl во временный JSONL-файл."""
    path = tmp_path / name
    path.write_text(_FIXTURE_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    return path


def _cli(args: list[str], db_path: str) -> int:
    return main([*args, "--db", db_path])


def test_demo_scenario(tmp_path, lab4_temp_db, capsys: pytest.CaptureFixture[str]):
    path = _write_fixture(tmp_path)
    db = str(lab4_temp_db)

    # 1. submit -> exit 0, JSON содержит jobs
    assert (
        _cli(
            [
                "submit",
                str(path),
                "--analyzer-id",
                "length",
                "--config-hash",
                "cfg",
                "--idempotency-key",
                "demo",
            ],
            db,
        )
        == 0
    )
    jobs = json.loads(capsys.readouterr().out)["jobs"]
    assert len(jobs) >= 1
    job_id = jobs[0]["job_id"]

    # 2. analyze -> exit 0, stdout JSON с by_status
    assert _cli(["analyze", str(path), "--analyzer-id", "length"], db) == 0
    summary = json.loads(capsys.readouterr().out)
    assert "by_status" in summary

    # 3. teacher-decision -> exit 0, JSON решения
    assert (
        _cli(
            [
                "teacher-decision",
                "--report-id",
                job_id,
                "--teacher-id",
                "t-1",
                "--outcome",
                "needs_clarification",
                "--rationale",
                "нужно уточнить",
            ],
            db,
        )
        == 0
    )
    decision = json.loads(capsys.readouterr().out)
    assert decision["report_id"] == job_id
    assert decision["outcome"] == "needs_clarification"

    # 4. report -> exit 0, analyzer_id == "length"
    assert _cli(["report", job_id], db) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["analyzer_id"] == "length"

    # 5. ровно одно решение на отчёт
    repo = SqliteReleaseRepository(db)
    decisions = repo.list_decisions(job_id)
    assert len(decisions) == 1


def test_demo_policy_violation_requires_rationale(
    tmp_path, lab4_temp_db, capsys: pytest.CaptureFixture[str]
):
    path = _write_fixture(tmp_path)
    db = str(lab4_temp_db)
    assert (
        _cli(
            [
                "submit",
                str(path),
                "--analyzer-id",
                "length",
                "--config-hash",
                "cfg",
                "--idempotency-key",
                "demo",
            ],
            db,
        )
        == 0
    )
    capsys.readouterr()
    assert _cli(["analyze", str(path), "--analyzer-id", "length"], db) == 0
    capsys.readouterr()
    # policy_violation без --rationale -> ValueError -> JSON-ошибка, exit 1
    code = _cli(
        [
            "teacher-decision",
            "--report-id",
            "s1",
            "--teacher-id",
            "t-1",
            "--outcome",
            "policy_violation",
        ],
        db,
    )
    assert code == 1
    err = json.loads(capsys.readouterr().err)
    assert err["code"] == "error"
    assert "message" in err


def test_demo_two_decisions_are_history(
    tmp_path, lab4_temp_db, capsys: pytest.CaptureFixture[str]
):
    path = _write_fixture(tmp_path)
    db = str(lab4_temp_db)
    assert (
        _cli(
            [
                "submit",
                str(path),
                "--analyzer-id",
                "length",
                "--config-hash",
                "cfg",
                "--idempotency-key",
                "demo",
            ],
            db,
        )
        == 0
    )
    capsys.readouterr()
    assert _cli(["analyze", str(path), "--analyzer-id", "length"], db) == 0
    capsys.readouterr()
    assert (
        _cli(
            [
                "teacher-decision",
                "--report-id",
                "s1",
                "--teacher-id",
                "t-1",
                "--outcome",
                "no_issue",
                "--rationale",
                "всё верно",
            ],
            db,
        )
        == 0
    )
    capsys.readouterr()
    assert (
        _cli(
            [
                "teacher-decision",
                "--report-id",
                "s1",
                "--teacher-id",
                "t-2",
                "--outcome",
                "needs_clarification",
                "--rationale",
                "нужно уточнить",
            ],
            db,
        )
        == 0
    )
    capsys.readouterr()
    repo = SqliteReleaseRepository(db)
    decisions = repo.list_decisions("s1")
    assert len(decisions) == 2
    assert {d.outcome for d in decisions} == {"no_issue", "needs_clarification"}

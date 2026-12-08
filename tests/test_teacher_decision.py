"""Тесты создания решений преподавателя (этап Б, шаг 7.4).

Только преподаватель (CLI/ручной разбор) создаёт TeacherDecision.
Анализатор не имеет права вызывать create_decision.
"""

from __future__ import annotations

import pytest

from lab4_release.models import TeacherDecision
from lab4_release.repository_sqlite import SqliteReleaseRepository
from lab4_release.teacher_decision import create_decision


def _repo(tmp_path):
    return SqliteReleaseRepository(tmp_path / "decisions.db")


def test_rationale_required(tmp_path):
    """policy_violation с пустым rationale -> ValueError (валидация в модели)."""
    repo = _repo(tmp_path)
    with pytest.raises(ValueError, match="rationale"):
        create_decision(repo, "report-1", "teacher-1", "policy_violation", "")


def test_decision_history(tmp_path):
    """Два разных решения на один report_id сохраняются как история."""
    repo = _repo(tmp_path)
    d1 = create_decision(repo, "report-1", "teacher-1", "no_issue", "всё соответствует")
    d2 = create_decision(
        repo, "report-1", "teacher-2", "needs_clarification", "уточнить источник"
    )

    history = repo.list_decisions("report-1")
    assert len(history) == 2
    assert {d.decision_id for d in history} == {d1.decision_id, d2.decision_id}
    assert {d.outcome for d in history} == {"no_issue", "needs_clarification"}
    assert {d.teacher_id for d in history} == {"teacher-1", "teacher-2"}


def test_invalid_outcome(tmp_path):
    """Недопустимый outcome -> ValueError, решение не сохраняется."""
    repo = _repo(tmp_path)
    with pytest.raises(ValueError, match="недопустимый outcome"):
        create_decision(repo, "report-1", "teacher-1", "unknown_outcome", "rationale")
    assert repo.list_decisions("report-1") == []


def test_no_issue_without_rationale_ok(tmp_path):
    """no_issue допускает пустой rationale."""
    repo = _repo(tmp_path)
    decision = create_decision(repo, "report-1", "teacher-1", "no_issue", "")
    assert decision.outcome == "no_issue"
    assert decision.rationale == ""
    assert repo.list_decisions("report-1") == [decision]

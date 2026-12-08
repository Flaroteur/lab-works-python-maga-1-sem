"""Тесты модели AnalysisJob (сценарий 15 §9 PLAN-LR3.md).

Только стандартная библиотека + pytest. Данные — синтетические.
"""

from __future__ import annotations

import dataclasses
import pytest

from lab3_executor.models import AnalysisJob, JobStatus


def test_job_frozen():
    """AnalysisJob неизменяем: попытка перезаписи любого поля (status)
    выбрасывает dataclasses.FrozenInstanceError."""
    job = AnalysisJob(
        job_id="job-test-1",
        submission_id="sub-test-1",
        submission_hash="hash-test-1",
        analyzer_id="length",
        config_hash="cfg-test-1",
        status=JobStatus.pending,
        attempt_no=0,
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        job.status = JobStatus.running


# ==== Тесты ЛР 4 (шаг 6.1) ====

from lab4_release.models import ExecutionSummary, JobAttempt, TeacherDecision
from lab3_executor.models import JobStatus


def test_job_attempt_frozen():
    """JobAttempt неизменяем: запись любого поля выбрасывает FrozenInstanceError."""
    attempt = JobAttempt(
        attempt_id="a1",
        job_id="job-1",
        attempt_no=1,
        status=JobStatus.running,
        started_at=1705312800.0,
        finished_at=None,
        duration_ms=42,
        error_code=None,
        analyzer_version="0.4.0",
        correlation_id="corr-1",
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        attempt.duration_ms = 100


def test_teacher_decision_invalid_outcome():
    """Недопустимый outcome вызывает ValueError."""
    with pytest.raises(ValueError):
        TeacherDecision(
            decision_id="d1",
            report_id="r1",
            teacher_id="t1",
            outcome="unknown_outcome",
            rationale="some reason",
            created_at=1705312800.0,
        )


def test_teacher_decision_policy_violation_requires_rationale():
    """policy_violation с пустым rationale (после strip) вызывает ValueError."""
    with pytest.raises(ValueError):
        TeacherDecision(
            decision_id="d1",
            report_id="r1",
            teacher_id="t1",
            outcome="policy_violation",
            rationale="   ",
            created_at=1705312800.0,
        )


def test_teacher_decision_valid():
    """Валидное решение создаётся и хранит все поля."""
    decision = TeacherDecision(
        decision_id="d1",
        report_id="r1",
        teacher_id="t1",
        outcome="policy_violation",
        rationale="использован чужой код без указания источника",
        created_at=1705312800.0,
    )
    assert decision.decision_id == "d1"
    assert decision.report_id == "r1"
    assert decision.teacher_id == "t1"
    assert decision.outcome == "policy_violation"
    assert decision.rationale == "использован чужой код без указания источника"


def test_execution_summary_frozen_and_by_status():
    """ExecutionSummary неизменяем и хранит сводку по статусам."""
    summary = ExecutionSummary(
        total_jobs=3,
        by_status={"succeeded": 2, "failed": 1},
        total_duration_ms=150,
        total_retries=4,
    )
    assert summary.total_jobs == 3
    assert summary.by_status == {"succeeded": 2, "failed": 1}
    assert summary.total_duration_ms == 150
    assert summary.total_retries == 4
    with pytest.raises(dataclasses.FrozenInstanceError):
        summary.total_jobs = 5

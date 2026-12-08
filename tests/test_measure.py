"""Тесты замеров (ЛР 3, шаг 7.6).

Только стандартная библиотека; тестовый анализатор — встроенная заглушка,
регистрируемая в lab1_intake.registry.
"""

from __future__ import annotations

from lab1_intake.registry import register
from lab3_executor.measure import run_measurements
from lab3_executor.models import AnalysisJob, JobStatus

_RESULT_KEYS = {
    "sequential_wall_time",
    "sequential_throughput",
    "sequential_errors",
    "concurrent_wall_time",
    "concurrent_throughput",
    "concurrent_errors",
    "speedup",
}


class _OkAnalyzer:
    """Синтетический анализатор, возвращающий непустой отчёт."""

    def analyze(self, submission, context):
        return {"status": "ok"}


def _jobs(count: int = 22) -> list[AnalysisJob]:
    return [
        AnalysisJob(
            job_id=f"measure-job-{i}",
            submission_id=f"sub-{i}",
            submission_hash="",
            analyzer_id="measure-ok",
            config_hash="cfg",
            status=JobStatus.pending,
            attempt_no=0,
        )
        for i in range(count)
    ]


def test_measure_runs():
    """Замеры отрабатывают без ошибок, возвращают словарь с ожидаемыми ключами."""
    register("measure-ok", lambda: _OkAnalyzer())
    jobs = _jobs(22)
    result = run_measurements(
        jobs,
        analyzer_id="measure-ok",
        config_hash="cfg",
        concurrency_limit=4,
        queue_limit=100,
        timeout=10.0,
    )
    assert set(result) == _RESULT_KEYS, set(result)
    assert result["sequential_wall_time"] > 0
    assert result["sequential_throughput"] > 0
    assert result["concurrent_wall_time"] > 0
    assert result["concurrent_throughput"] > 0
    assert result["sequential_errors"] == 0
    assert result["concurrent_errors"] == 0


# ==== Тесты ЛР 4 (шаг 7.5) ====

from datetime import datetime, timezone

from lab1_intake.models import AiDeclaration, Submission
from lab4_release.measure import compare_modes, measure_run, synthetic_submissions


def test_synthetic_submissions_deterministic():
    """Синтетические сдачи детерминированы: одинаковый count даёт одинаковый список."""
    first = synthetic_submissions(24)
    second = synthetic_submissions(24)
    assert len(first) == 24
    assert [(s.submission_id, s.student_id) for s in first] == [
        (s.submission_id, s.student_id) for s in second
    ]
    assert all(s.ai_declaration == AiDeclaration(used=False, description=None) for s in first)
    assert all(
        s.timestamp == datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc) for s in first
    )
    assert {s.submission_id for s in first} == {f"s-{i:03d}" for i in range(1, 25)}
    assert all(s.assignment_id == "lr4" for s in first)


def test_measure_compare_modes():
    """compare_modes на 24 сдачах: оба режима, ключи замеров, ошибок нет."""
    submissions = synthetic_submissions(24)
    result = compare_modes(submissions, analyzer_id="length", workers=3)
    assert set(result) == {"sequential", "concurrent"}
    for mode_result in result.values():
        assert set(mode_result) == {
            "mode",
            "total",
            "succeeded",
            "errors",
            "wall_ms",
            "throughput_per_s",
        }
        assert mode_result["total"] == 24
        assert mode_result["errors"] == 0
        assert mode_result["succeeded"] == 24
        assert mode_result["wall_ms"] >= 0
        assert mode_result["throughput_per_s"] >= 0
    assert result["sequential"]["mode"] == "sequential"
    assert result["concurrent"]["mode"] == "concurrent"


def test_measure_collects_errors():
    """Неизвестный analyzer_id собирает ошибки, не прерывая замер."""
    submissions = synthetic_submissions(6)
    result = measure_run(submissions, analyzer_id="unknown-analyzer", mode="sequential")
    assert result["total"] == 6
    assert result["errors"] == 6
    assert result["succeeded"] == 0
    assert result["wall_ms"] >= 0
    assert result["throughput_per_s"] >= 0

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

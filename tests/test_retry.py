"""Тесты модуля повторов ЛР 4 (шаг 6.3).

Только стандартная библиотека + pytest. Данные — синтетические.
"""

from __future__ import annotations

from typing import Callable, TypeVar

import pytest

from lab3_executor.models import JobStatus
from lab4_release.errors import PermanentError, TransientError
from lab4_release.models import JobAttempt
from lab4_release.retry import retry_call

T = TypeVar("T")


def test_permanent_not_retried(permanent_error):
    """PermanentError не повторяется: 1 вызов, исключение сразу."""
    calls = 0

    def _func() -> T:
        nonlocal calls
        calls += 1
        raise permanent_error("PERMANENT", "bad input")

    with pytest.raises(PermanentError) as excinfo:
        retry_call(_func, max_attempts=5)
    assert calls == 1
    assert excinfo.value.code == "PERMANENT"


def test_transient_retried(transient_error, retry_config):
    """TransientError повторяется: результат возвращается на последней попытке."""
    state = {"attempts": 0}

    def _func() -> T:
        state["attempts"] += 1
        if state["attempts"] < 3:
            raise transient_error("TRANSIENT", "temporary failure")
        return "success"

    cfg = retry_config(max_attempts=3)
    result = retry_call(_func, **cfg)
    assert result == "success"
    assert state["attempts"] == 3


def test_attempts_exhausted(transient_error, retry_config):
    """Исчерпание попыток: ровно max_attempts вызовов, исключение выброшено."""
    calls = 0

    def _func() -> T:
        nonlocal calls
        calls += 1
        raise transient_error("TRANSIENT", "temporary failure")

    cfg = retry_config(max_attempts=3)
    with pytest.raises(TransientError):
        retry_call(_func, **cfg)
    assert calls == 3
    # Вызывающая сторона может зафиксировать неудачу после исчерпания попыток:
    JobAttempt(
        attempt_id="a1",
        job_id="job-1",
        attempt_no=cfg["max_attempts"],
        status=JobStatus.failed,
        started_at=None,
        finished_at=None,
        duration_ms=0,
        error_code="TRANSIENT",
        analyzer_version="0.4.0",
        correlation_id="corr-1",
    )


def test_non_retryable_exception_not_retried(transient_error, retry_config):
    """Исключение вне retryable_exceptions не повторяется."""
    calls = 0

    def _func() -> T:
        nonlocal calls
        calls += 1
        raise ValueError("not retryable")

    cfg = retry_config(max_attempts=3)
    with pytest.raises(ValueError):
        retry_call(_func, **cfg)
    assert calls == 1


def test_jitter_deterministic(monkeypatch, retry_config):
    """Одинаковый jitter_seed даёт одинаковую последовательность задержек (без реального sleep)."""
    sleeps: list[float] = []

    def _fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr("time.sleep", _fake_sleep)

    def _func() -> T:
        raise TransientError("TRANSIENT", "temporary failure")

    cfg = retry_config(max_attempts=3, backoff_base=0.1, jitter_seed=7)

    try:
        retry_call(_func, **cfg)
    except TransientError:
        pass
    first_run = list(sleeps)
    sleeps.clear()

    try:
        retry_call(_func, **cfg)
    except TransientError:
        pass
    second_run = list(sleeps)

    assert first_run == second_run
    assert len(first_run) == 2  # задержка только между попытками
    assert all(delay > 0 for delay in first_run)


def test_backoff_exponential(monkeypatch, retry_config):
    """Задержки растут экспоненциально: base, 2*base, 4*base (с життером)."""
    sleeps: list[float] = []

    def _fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr("time.sleep", _fake_sleep)

    def _func() -> T:
        raise TransientError("TRANSIENT", "temporary failure")

    cfg = retry_config(max_attempts=4, backoff_base=1.0, jitter_seed=0)
    try:
        retry_call(_func, **cfg)
    except TransientError:
        pass
    assert len(sleeps) == 3
    assert sleeps[0] >= 1.0 and sleeps[0] < 2.0
    assert sleeps[1] >= 2.0 and sleeps[1] < 3.0
    assert sleeps[2] >= 4.0 and sleeps[2] < 5.0
    assert sleeps[1] > sleeps[0] and sleeps[2] > sleeps[1]

"""Тесты исполнителя задач (ЛР 3, шаг 6.5).

Только стандартная библиотека; события/барьеры вместо случайных sleep;
тестовые фикстуры — встроенные анализаторы-заглушки, регистрируемые в
реестре lab1_intake.registry.
"""

from __future__ import annotations

import threading
import time

from lab1_intake.registry import register
from lab3_executor import Executor
from lab3_executor.models import JobStatus


def _submission(index: int) -> dict:
    return {
        "submission_id": f"sub-{index}",
        "student_id": "student-1",
        "assignment_id": "lr1",
        "text": f"text {index}\nmore",
        "code": f"x = {index}\nprint(x)",
        "ai_declaration": {"used": False, "description": None},
    }


class _OkAnalyzer:
    """Синтетический анализатор, возвращающий непустой отчёт."""

    def analyze(self, submission, context):
        return {"status": "ok", "analyzer_id": "ex-ok"}


class _FailAnalyzer:
    """Синтетический анализатор, бросающий исключение сразу."""

    def analyze(self, submission, context):
        raise RuntimeError("адаптер упал по команде")


class _SlowAnalyzer:
    """Анализатор с управляемой задержкой через threading.Event (без sleep)."""

    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()
        self.calls = 0

    def analyze(self, submission, context):
        self.calls += 1
        self.started.set()
        self.release.wait()
        return {"status": "ok"}


class _LimitAnalyzer:
    """Анализатор для проверки лимита одновременного выполнения."""

    def __init__(self, limit: int = 3) -> None:
        self.limit = limit
        self.started = threading.Event()
        self.release = threading.Event()
        self.lock = threading.Lock()
        self.running = 0
        self.max_running = 0
        self.calls = 0
        self.full = threading.Event()

    def analyze(self, submission, context):
        with self.lock:
            self.calls += 1
            self.running += 1
            self.max_running = max(self.max_running, self.running)
            if self.running >= self.limit and not self.full.is_set():
                self.full.set()
        self.started.set()
        self.release.wait()
        with self.lock:
            self.running -= 1
        return {"status": "ok"}


def _execute_in_thread(ex: Executor) -> threading.Thread:
    def target() -> None:
        with ex:
            ex.execute()

    thread = threading.Thread(target=target)
    thread.start()
    return thread


def test_concurrency_limit_3():
    """20 задач при concurrency_limit=3 — не более 3 в running одновременно."""
    analyzer = _LimitAnalyzer(limit=3)
    register("ex-conc", lambda: analyzer)
    ex = Executor(concurrency_limit=3, queue_limit=100, timeout=10)
    jobs = [
        ex.submit(_submission(i), "ex-conc", "cfg", f"k-{i}") for i in range(20)
    ]
    thread = _execute_in_thread(ex)
    assert analyzer.started.wait(timeout=10), "ни одна задача не начала выполняться"
    assert analyzer.full.wait(timeout=10), "три слота не были заняты одновременно"
    assert analyzer.max_running <= 3, analyzer.max_running
    analyzer.release.set()
    thread.join(timeout=20)
    assert not thread.is_alive()
    for job in jobs:
        assert ex.status(job.job_id) == JobStatus.succeeded
        result = ex.report(job.job_id)
        assert result is not None
        assert result.status == JobStatus.succeeded
        assert result.report is not None


def test_cancel_before_start():
    """Отмена до старта — статус cancelled, анализ не выполняется."""
    analyzer = _SlowAnalyzer()
    register("ex-before", lambda: analyzer)
    ex = Executor(concurrency_limit=2, queue_limit=10, timeout=10)
    job = ex.submit(_submission(1), "ex-before", "cfg", "k-before")
    assert ex.cancel(job.job_id) is True
    assert ex.status(job.job_id) == JobStatus.cancelled
    assert analyzer.calls == 0
    with ex:
        ex.execute()
    assert ex.status(job.job_id) == JobStatus.cancelled
    assert analyzer.calls == 0


def test_cancel_during_run():
    """Отмена во время выполнения — статус cancelled, CancelledError обработан."""
    analyzer = _SlowAnalyzer()
    register("ex-during", lambda: analyzer)
    ex = Executor(concurrency_limit=2, queue_limit=10, timeout=10)
    job = ex.submit(_submission(1), "ex-during", "cfg", "k-during")
    thread = _execute_in_thread(ex)
    assert analyzer.started.wait(timeout=10), "задача не начала выполняться"
    assert ex.cancel(job.job_id) is True
    analyzer.release.set()
    thread.join(timeout=20)
    assert not thread.is_alive()
    assert ex.status(job.job_id) == JobStatus.cancelled


def test_timeout():
    """Тайм-аут — статус timeout после превышения лимита."""
    analyzer = _SlowAnalyzer()  # release никогда не устанавливается
    register("ex-timeout", lambda: analyzer)
    ex = Executor(concurrency_limit=2, queue_limit=10, timeout=0.5)
    job = ex.submit(_submission(1), "ex-timeout", "cfg", "k-timeout")
    with ex:
        ex.execute()
        analyzer.release.set()  # освободить заблокированный поток перед выходом
    assert ex.status(job.job_id) == JobStatus.timeout
    result = ex.report(job.job_id)
    assert result is not None
    assert result.status == JobStatus.timeout


def test_adapter_error():
    """Ошибка адаптера — статус failed, остальные задачи продолжаются (collect-errors)."""
    fail_analyzer = _FailAnalyzer()
    ok_analyzer = _OkAnalyzer()
    register("ex-fail", lambda: fail_analyzer)
    register("ex-ok", lambda: ok_analyzer)
    ex = Executor(concurrency_limit=3, queue_limit=100, timeout=10)
    jobs = [
        ex.submit(_submission(i), "ex-fail" if i == 7 else "ex-ok", "cfg", f"k-err-{i}")
        for i in range(20)
    ]
    with ex:
        results = ex.execute()
    assert len(results) == 20
    failed = [result for result in results if result.status == JobStatus.failed]
    assert len(failed) == 1
    assert failed[0].job_id == jobs[7].job_id
    for i, job in enumerate(jobs):
        if i == 7:
            continue
        assert ex.status(job.job_id) == JobStatus.succeeded


def test_succeeded_has_report():
    """succeeded → report не None."""
    register("ex-report", lambda: _OkAnalyzer())
    ex = Executor(concurrency_limit=2, queue_limit=10, timeout=10)
    job = ex.submit(_submission(1), "ex-report", "cfg", "k-report")
    with ex:
        ex.execute()
    assert ex.status(job.job_id) == JobStatus.succeeded
    result = ex.report(job.job_id)
    assert result is not None
    assert result.report is not None

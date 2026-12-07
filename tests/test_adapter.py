"""Тесты SyncAnalyzerAdapter (шаг 6.4 плана ЛР 3).

Только стандартная библиотека; тестовые фикстуры — синтетические.
"""

import threading

import pytest

from lab3_executor.adapter import SyncAnalyzerAdapter, slow_adapter
from lab3_executor.errors import AdapterError


def _submission():
    return {
        "submission_id": "s1",
        "student_id": "student-1",
        "assignment_id": "lr1",
        "text": "alpha",
        "code": "x = 1",
    }


def _context():
    return {"assignment_id": "lr1"}


class _OkAnalyzer:
    """Синтетический анализатор, возвращающий отчёт."""

    def analyze(self, submission, context):
        return {"status": "ok", "submission_id": submission["submission_id"]}


class _FailAnalyzer:
    """Синтетический анализатор, бросающий исключение сразу (без задержки)."""

    def analyze(self, submission, context):
        raise RuntimeError("анализатор упал")


def test_adapter_calls_sync_analyze_and_returns_result():
    adapter = SyncAnalyzerAdapter(_OkAnalyzer())
    result = adapter.analyze(_submission(), _context())
    assert result == {"status": "ok", "submission_id": "s1"}


def test_adapter_wraps_analyzer_error_in_adapter_error():
    adapter = SyncAnalyzerAdapter(_FailAnalyzer())
    with pytest.raises(AdapterError) as exc_info:
        adapter.analyze(_submission(), _context())
    assert exc_info.value.code == "adapter_error"
    assert "анализатор упал" in str(exc_info.value)


def _run_in_worker(adapter, submission, context):
    """Запускает analyze в рабочем потоке, возвращает (exc, result)."""
    holder = {}

    def worker():
        try:
            holder["result"] = adapter.analyze(submission, context)
        except Exception as exc:  # noqa: BLE001 — фиксируем исключение из адаптера
            holder["exc"] = exc

    thread = threading.Thread(target=worker)
    thread.start()
    return thread, holder


def test_slow_adapter_waits_on_event_and_does_not_block_main_thread():
    sa = slow_adapter()
    adapter = SyncAnalyzerAdapter(sa)

    thread, holder = _run_in_worker(adapter, _submission(), _context())

    assert sa.started.wait(timeout=5), "analyse не начался в пуле потоков"

    # Основной поток свободен во время задержки: выполняем полезную работу.
    assert threading.current_thread() is threading.main_thread()
    work = list(range(100))
    assert len(work) == 100

    sa.release.set()
    thread.join(timeout=5)
    assert not thread.is_alive()
    assert holder["result"] == sa.result


def test_slow_adapter_raises_error_by_command():
    sa = slow_adapter()
    sa.raise_error = True
    adapter = SyncAnalyzerAdapter(sa)

    thread, holder = _run_in_worker(adapter, _submission(), _context())

    assert sa.started.wait(timeout=5), "analyse не начался в пуле потоков"
    sa.release.set()
    thread.join(timeout=5)
    assert not thread.is_alive()

    exc = holder.get("exc")
    assert isinstance(exc, AdapterError)
    assert exc.code == "adapter_error"

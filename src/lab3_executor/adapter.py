"""Адаптер синхронного analyze из ЛР 1/2 к модели исполнения ЛР 3 (этап А).

Обёртка вызывает ``analyzer.analyze(submission, context)`` в ``ThreadPoolExecutor``,
чтобы не блокировать вызывающий поток, и оборачивает любое исключение анализатора
в ``AdapterError`` (код ``adapter_error``).

Только стандартная библиотека.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from .errors import AdapterError


class SyncAnalyzerAdapter:
    """Оборачивает синхронный анализатор в вызов через пул потоков.

    ``analyzer`` — любой объект с методом ``analyze(submission, context)``,
    например анализатор из реестра ЛР 1/2, полученный через ``create()``.
    """

    def __init__(self, analyzer) -> None:
        self._analyzer = analyzer

    def analyze(self, submission, context):
        """Вызывает ``analyzer.analyze(submission, context)`` в ``ThreadPoolExecutor``.

        Возвращает отчёт анализатора. Любое исключение анализатора оборачивается
        в ``AdapterError`` с кодом ``adapter_error``.
        """
        with ThreadPoolExecutor() as pool:
            future = pool.submit(self._analyzer.analyze, submission, context)
            try:
                return future.result()
            except AdapterError:
                raise
            except Exception as exc:  # noqa: BLE001 — оборачиваем любую ошибку анализатора
                raise AdapterError(str(exc) or "анализ завершился с ошибкой") from exc


class SlowAnalyzer:
    """Тестовый analizы-анализатор с управляемой задержкой через ``threading.Event``.

    Не использует случайный ``sleep``. ``analyze`` блокируется до установки
    события ``release``, затем возвращает ``result`` или бросает ``error``
    по команде.
    """

    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()
        self.raise_error = False
        self.error = RuntimeError("ошибка адаптера по команде")
        self.result = {"status": "ok"}
        self.calls = 0

    def analyze(self, submission, context):
        self.calls += 1
        self.started.set()
        self.release.wait()
        if self.raise_error:
            raise self.error
        return self.result


def slow_adapter() -> SlowAnalyzer:
    """Фабрика тестового адаптера с управляемой задержкой через ``threading.Event``."""
    return SlowAnalyzer()

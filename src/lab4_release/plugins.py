"""Плагин-интерфейс и ошибающийся плагин с изоляцией отказов (DG-10).

Контракт плагина: analyze(submission, context) -> AnalysisReport.
Ошибка одного плагина собирается (collect-errors) и не ломает обработку остальных сдач.
"""

from __future__ import annotations

from typing import Callable, Protocol, Sequence, runtime_checkable

from lab1_intake.models import AnalysisContext, AnalysisReport, Submission
from lab4_release.errors import PermanentError, TransientError


@runtime_checkable
class PluginProtocol(Protocol):
    """Интерфейс плагина-анализатора: analyze(submission, context) -> AnalysisReport."""

    def analyze(self, submission: Submission, context: AnalysisContext) -> AnalysisReport: ...


class FailingPlugin:
    """Тестовый плагин: бросает исключение для сдач из fail_on, иначе — валидный отчёт.

    error — исключение по умолчанию для всех падающих сдач;
    error_factory (опц.) — функция submission_id -> исключение, если разные сдачи падают по-разному.
    """

    def __init__(
        self,
        fail_on: frozenset[str],
        error: PermanentError | TransientError | None = None,
        *,
        error_factory: Callable[[str], BaseException] | None = None,
    ) -> None:
        if error is None and error_factory is None:
            raise ValueError("укажите error или error_factory")
        self._fail_on = fail_on
        self._error = error
        self._error_factory = error_factory

    def analyze(self, submission: Submission, context: AnalysisContext) -> AnalysisReport:
        if submission.submission_id in self._fail_on:
            if self._error_factory is not None:
                raise self._error_factory(submission.submission_id)
            raise self._error  # type: ignore[union-attr]
        return AnalysisReport(
            analyzer_id="failing",
            analyzer_version="0.4.0",
            score=0.0,
            rubric_feedback="",
            similarity=None,
            evidence=[],
        )


def analyze_all(
    submissions: Sequence[Submission],
    context: AnalysisContext,
    plugin: PluginProtocol,
) -> tuple[list[AnalysisReport], list[Exception]]:
    """Collect-errors: обрабатывает все сдачи, не прерываясь на ошибке плагина.

    Возвращает (успешные отчёты, пойманные исключения).
    """
    reports: list[AnalysisReport] = []
    errors: list[Exception] = []
    for submission in submissions:
        try:
            reports.append(plugin.analyze(submission, context))
        except Exception as exc:
            errors.append(exc)
    return reports, errors

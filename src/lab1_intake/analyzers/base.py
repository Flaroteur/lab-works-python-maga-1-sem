"""Протокол анализатора для этапа Б (структурная типизация)."""

from typing import Protocol, runtime_checkable

from ..models import AnalysisContext, AnalysisReport, Submission


@runtime_checkable
class Analyzer(Protocol):
    analyzer_id: str
    analyzer_version: str

    def analyze(self, submission: Submission, context: AnalysisContext) -> AnalysisReport: ...

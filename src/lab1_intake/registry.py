"""Реестр фабрик анализаторов этапа Б."""

from typing import Callable

from .analyzers.base import Analyzer
from .analyzers.length import LengthAnalyzer
from .analyzers.template import TemplateAnalyzer
from .errors import AnalyzerError

REGISTRY: dict[str, Callable[[], Analyzer]] = {
    "length": LengthAnalyzer,
    "template": TemplateAnalyzer,
}


def register(analyzer_id: str, factory: Callable[[], Analyzer]) -> None:
    REGISTRY[analyzer_id] = factory


def create(analyzer_id: str) -> Analyzer:
    factory = REGISTRY.get(analyzer_id)
    if factory is None:
        raise AnalyzerError(analyzer_id=analyzer_id, message=f"unknown analyzer: {analyzer_id}")
    return factory()

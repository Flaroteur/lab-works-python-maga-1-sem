"""Неизменяемые доменные модели этапа Б: сходство пар и корпуса."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class CorpusEntry:
    """Одна сдача в учебном корпусе."""

    submission_id: str
    student_id: str
    assignment_id: str
    family_id: str
    text: str
    code: str
    origin: str
    timestamp: datetime


@dataclass(frozen=True)
class PairComparison:
    """Результат сравнения пары сдач одного задания."""

    submission_id_a: str
    submission_id_b: str
    assignment_id: str
    derivation_relation: bool
    template_only: bool
    score: float | None
    evidence: list["Evidence"]
    template_info: dict[str, object] | None
    method: str


@dataclass(frozen=True)
class SimilarityResult:
    """Результат работы метода сходства."""

    analyzer_id: str
    analyzer_version: str
    score: float | None
    similarity: float | None
    rubric_feedback: str
    evidence: list["Evidence"]


@dataclass(frozen=True)
class Evidence:
    """Диапазон исходных строк, 1-based, inclusive."""

    field: str  # "text" | "code"
    start: int
    end: int

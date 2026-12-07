"""Неизменяемые доменные модели приёма сдач и контракта анализа."""

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .sources import SourceProtocol


@dataclass(frozen=True)
class AiDeclaration:
    used: bool
    description: str | None


@dataclass(frozen=True)
class Submission:
    submission_id: str
    student_id: str
    assignment_id: str
    timestamp: datetime
    text: str
    code: str
    ai_declaration: AiDeclaration


@dataclass(frozen=True)
class Assignment:
    assignment_id: str
    allowed_template: tuple[str, ...]
    requirements: tuple[str, ...] = ()


@dataclass(frozen=True)
class Evidence:
    field: str
    start: int
    end: int


@dataclass(frozen=True)
class AnalysisReport:
    analyzer_id: str
    analyzer_version: str
    score: float | None
    rubric_feedback: str
    similarity: float | None
    evidence: list[Evidence]


@dataclass(frozen=True)
class AnalysisContext:
    assignment: Assignment
    source: "SourceProtocol"

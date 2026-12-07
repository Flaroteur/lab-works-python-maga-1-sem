"""Неизменяемые доменные модели приёма сдач."""

from dataclasses import dataclass
from datetime import datetime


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

"""Модели попытки исполнения, решения преподавателя и сводки по статусам (Фаза 3, шаг 6.1).

Только стандартная библиотека. Доменные модели неизменяемы (frozen dataclass);
JobStatus переиспользуется из lab3_executor.models, не дублируется.
"""

from __future__ import annotations

from dataclasses import dataclass

from lab3_executor.models import JobStatus

_VALID_OUTCOMES = frozenset({"no_issue", "needs_clarification", "policy_violation"})


@dataclass(frozen=True)
class JobAttempt:
    """История одной попытки выполнения задания.

    Хранит статус, временные метки, длительность, код ошибки, версию анализатора
    и сквозной correlation_id связи с обработкой сдачи.
    """

    attempt_id: str
    job_id: str
    attempt_no: int
    status: JobStatus
    started_at: float | None
    finished_at: float | None
    duration_ms: int
    error_code: str | None
    analyzer_version: str | None
    correlation_id: str


@dataclass(frozen=True)
class TeacherDecision:
    """Решение преподавателя по отчёту анализатора.

    outcome обязан быть одним из no_issue / needs_clarification / policy_violation.
    При policy_violation rationale должен быть непустым (после strip).
    """

    decision_id: str
    report_id: str
    teacher_id: str
    outcome: str
    rationale: str
    created_at: float

    def __post_init__(self) -> None:
        if self.outcome not in _VALID_OUTCOMES:
            raise ValueError(
                f"недопустимый outcome: {self.outcome!r}; "
                f"допустимы: {sorted(_VALID_OUTCOMES)}"
            )
        if self.outcome == "policy_violation" and not self.rationale.strip():
            raise ValueError("при policy_violation rationale не должен быть пустым")


@dataclass(frozen=True)
class ExecutionSummary:
    """Сводка результатов выполнения заданий по статусам."""

    total_jobs: int
    by_status: dict[str, int]
    total_duration_ms: int
    total_retries: int

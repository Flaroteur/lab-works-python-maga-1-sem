"""Создание решений преподавателя (этап Б, шаг 7.4).

Только преподаватель (через CLI/ручной разбор) создаёт TeacherDecision.
Анализатор не имеет права вызывать create_decision — в plugins.py/diagnostic.py
импорт этого модуля не добавляется.
"""

from __future__ import annotations

import time
import uuid

from lab4_release.models import TeacherDecision
from lab4_release.repository import JobRepositoryExtended


def create_decision(
    repo: JobRepositoryExtended,
    report_id: str,
    teacher_id: str,
    outcome: str,
    rationale: str,
    *,
    decision_id: str | None = None,
) -> TeacherDecision:
    """Создать решение преподавателя, сохранить в репозитории и вернуть.

    Валидация ``outcome`` и ``rationale`` выполняется в
    ``TeacherDecision.__post_init__`` (ValueError при недопустимом
    outcome или пустом rationale для policy_violation).
    """
    decision = TeacherDecision(
        decision_id=decision_id or uuid.uuid4().hex,
        report_id=report_id,
        teacher_id=teacher_id,
        outcome=outcome,
        rationale=rationale,
        created_at=time.time(),
    )
    repo.add_decision(decision)
    return decision

"""Обнаружение незавершённых попыток и политика восстановления (Фаза 3, DG-8).

История попыток неизменна: оригинал не перезаписывается, через
dataclasses.replace добавляется новая запись согласно политике.
"""

from __future__ import annotations

import dataclasses
import time

from lab3_executor.models import JobStatus
from lab4_release.errors import RecoveryError
from lab4_release.models import JobAttempt
from lab4_release.repository import JobRepositoryExtended


def recover_unfinished(
    repo: JobRepositoryExtended, policy: str = "retry"
) -> list[JobAttempt]:
    """Найти попытки со статусом running без finished_at и применить политику.

    Возвращает список найденных незавершённых попыток (до применения политики).
    Оригинальные попытки не изменяются; новые записи добавляются через
    repo.add_attempt.
    """
    if policy not in ("retry", "fail"):
        raise RecoveryError(
            code="invalid_policy",
            message=f"неизвестная политика восстановления: {policy!r}",
        )

    unfinished = [
        attempt
        for attempt in repo.list_attempts()
        if attempt.status == JobStatus.running and attempt.finished_at is None
    ]

    for attempt in unfinished:
        if policy == "retry":
            replacement = dataclasses.replace(
                attempt,
                attempt_id=f"{attempt.attempt_id}-retry{attempt.attempt_no + 1}",
                attempt_no=attempt.attempt_no + 1,
                status=JobStatus.pending,
                started_at=None,
                finished_at=None,
                duration_ms=0,
                error_code=None,
            )
        else:  # policy == "fail"
            replacement = dataclasses.replace(
                attempt,
                attempt_id=f"{attempt.attempt_id}-retry{attempt.attempt_no + 1}",
                attempt_no=attempt.attempt_no + 1,
                status=JobStatus.failed,
                finished_at=time.time(),
                error_code="recovery_failed",
            )
        repo.add_attempt(replacement)

    return unfinished

"""Диагностический отчёт: статусы, время обработки, число повторов.

Только стандартная библиотека. Не трогает историю попыток — только читает.
"""

from __future__ import annotations

from typing import Any

from lab3_executor.models import JobStatus
from lab4_release.repository import JobRepositoryExtended


def diagnostic_report(repo: JobRepositoryExtended) -> dict[str, object]:
    """Сводка по попыткам: по статусам, суммарное время, число повторов, проблемы."""
    attempts = repo.list_attempts()

    by_status: dict[str, int] = {}
    total_duration_ms = 0
    for attempt in attempts:
        by_status[attempt.status.value] = by_status.get(attempt.status.value, 0) + 1
        total_duration_ms += attempt.duration_ms

    job_ids = {attempt.job_id for attempt in attempts}
    total_jobs = len(job_ids)
    total_retries = max(0, len(attempts) - len(job_ids))

    problems: list[dict[str, Any]] = []
    for attempt in attempts:
        if attempt.error_code is not None or attempt.status == JobStatus.failed:
            problems.append(
                {
                    "job_id": attempt.job_id,
                    "correlation_id": attempt.correlation_id,
                    "error_code": attempt.error_code,
                    "attempt_no": attempt.attempt_no,
                }
            )

    return {
        "by_status": by_status,
        "total_duration_ms": total_duration_ms,
        "total_retries": total_retries,
        "total_jobs": total_jobs,
        "problems": problems,
    }

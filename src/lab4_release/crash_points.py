"""Управляемые точки остановки: после вычисления и после сохранения (Фаза 3, DG-8).

Симуляция остановки без реального kill/os._exit: функция поднимает
RecoveryError, а discoverable состояние (попытка running без finished_at)
создаёт вызывающая сторона до вызова точки.
"""

from __future__ import annotations

from typing import NoReturn

from lab4_release.errors import RecoveryError


def crash_after_compute(job_id: str, attempt_no: int) -> NoReturn:
    """Точка 1: остановка после вычисления, до сохранения результата."""
    raise RecoveryError(
        code="crash_after_compute",
        message=(
            f"остановка после вычисления, до сохранения: "
            f"job={job_id}, попытка={attempt_no}"
        ),
    )


def crash_after_save(job_id: str, attempt_no: int) -> NoReturn:
    """Точка 2: остановка после сохранения, до подтверждения статуса succeeded."""
    raise RecoveryError(
        code="crash_after_save",
        message=(
            f"остановка после сохранения, до подтверждения succeeded: "
            f"job={job_id}, попытка={attempt_no}"
        ),
    )

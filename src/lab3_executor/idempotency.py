"""Проверка ключа идемпотентности перед созданием задачи (этап Б ЛР 3).

Только стандартная библиотека.
"""

from __future__ import annotations

from .errors import IdempotencyConflictError
from .repository import JobRepository


def check_idempotency(
    key: str,
    submission_hash: str,
    analyzer_id: str,
    config_hash: str,
    repo: JobRepository,
) -> str | None:
    """Проверить ключ идемпотентности перед созданием задачи.

    Вернуть ``job_id`` существующей задачи, если ключ уже был зарегистрирован с
    теми же ``submission_hash``/``analyzer_id``/``config_hash``, иначе
    ``None`` (ключ свободен, можно создавать задачу).

    Тот же ключ с другой нагрузкой — ``IdempotencyConflictError``.
    """
    job = repo.find_by_idempotency_key(key)
    if job is None:
        return None
    if (
        job.submission_hash,
        job.analyzer_id,
        job.config_hash,
    ) == (submission_hash, analyzer_id, config_hash):
        return job.job_id
    raise IdempotencyConflictError(
        f"ключ идемпотентности {key!r} уже используется с другой нагрузкой"
    )

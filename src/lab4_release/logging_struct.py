"""Структурированные JSON-логи без кода сдач, токенов и секретов (Фаза 3, DG-9).

В логи попадают только явно перечисленные поля; полный код сдачи, токены и
секреты никогда не записываются.
"""

from __future__ import annotations

import json


def struct_log(
    event: str,
    *,
    correlation_id: str,
    job_id: str,
    attempt_no: int,
    status: str,
    duration_ms: int,
    error_code: str | None = None,
    analyzer_version: str | None = None,
) -> str:
    """Сформировать JSON-строку события со строго заданным набором полей.

    Никаких **fields и произвольных ключей — так секреты не попадают в лог.
    None-значения включаются.
    """
    entry = {
        "event": event,
        "correlation_id": correlation_id,
        "job_id": job_id,
        "attempt_no": attempt_no,
        "status": status,
        "duration_ms": duration_ms,
        "error_code": error_code,
        "analyzer_version": analyzer_version,
    }
    return json.dumps(entry, ensure_ascii=False)

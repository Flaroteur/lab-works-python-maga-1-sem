"""Тесты структурированного логирования ЛР 4 (шаг 6.6).

Только стандартная библиотека + pytest. Данные — синтетические.
"""

from __future__ import annotations

import json

import pytest

from lab4_release.logging_struct import struct_log


def test_all_fields():
    """Результат — валидный JSON со всеми требуемыми полями и без лишних."""
    log = struct_log(
        event="compute.done",
        correlation_id="corr-1",
        job_id="job-1",
        attempt_no=2,
        status="running",
        duration_ms=42,
        error_code=None,
        analyzer_version="0.4.0",
    )
    data = json.loads(log)
    assert data == {
        "event": "compute.done",
        "correlation_id": "corr-1",
        "job_id": "job-1",
        "attempt_no": 2,
        "status": "running",
        "duration_ms": 42,
        "error_code": None,
        "analyzer_version": "0.4.0",
    }


def test_no_secrets():
    """В логе нет ключей text/code/token/submission и нет secret-значений;
    struct_log не принимает поле code (только error_code)."""
    log = struct_log(
        event="analyze.start",
        correlation_id="corr-1",
        job_id="job-1",
        attempt_no=1,
        status="pending",
        duration_ms=0,
        error_code=None,
        analyzer_version="0.4.0",
    )
    data = json.loads(log)
    forbidden_keys = {"text", "code", "token", "submission"}
    assert not (forbidden_keys & set(data.keys()))
    secret = "super-secret-token"
    assert secret not in json.dumps(data, ensure_ascii=False)

    with pytest.raises(TypeError):
        struct_log(
            event="ev",
            correlation_id="c",
            job_id="j",
            attempt_no=1,
            status="s",
            duration_ms=0,
            code="should-not-be-accepted",
        )

"""Тесты модели AnalysisJob (сценарий 15 §9 PLAN-LR3.md).

Только стандартная библиотека + pytest. Данные — синтетические.
"""

from __future__ import annotations

import dataclasses
import pytest

from lab3_executor.models import AnalysisJob, JobStatus


def test_job_frozen():
    """AnalysisJob неизменяем: попытка перезаписи любого поля (status)
    выбрасывает dataclasses.FrozenInstanceError."""
    job = AnalysisJob(
        job_id="job-test-1",
        submission_id="sub-test-1",
        submission_hash="hash-test-1",
        analyzer_id="length",
        config_hash="cfg-test-1",
        status=JobStatus.pending,
        attempt_no=0,
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        job.status = JobStatus.running

"""Замеры wall time, throughput и числа ошибок (шаг 7.5).

Последовательный и конкурентный прогон одного и того же набора
синтетических сдач через анализаторы из ``lab1_intake.registry``.
Ошибка одной сдачи не прерывает замер (collect-errors).

Только стандартная библиотека.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Sequence

from lab1_intake.errors import AnalyzerError
from lab1_intake.models import (
    AiDeclaration,
    AnalysisContext,
    AnalysisReport,
    Assignment,
    Submission,
)
from lab1_intake.registry import create

_DEFAULT_CONTEXT = AnalysisContext(
    assignment=Assignment(assignment_id="lr4", allowed_template=()),
    source=None,
)

_FIXED_TIMESTAMP = datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc)


def synthetic_submissions(count: int = 24) -> list[Submission]:
    """Сформировать ``count`` детерминированных синтетических сдач.

    Реальные данные студентов не используются: идентификаторы вида
    ``s-001``…``s-N``, фиксированная метка времени, краткий текст и код,
    декларация ``AiDeclaration(used=False, description=None)``.
    """
    declaration = AiDeclaration(used=False, description=None)
    submissions: list[Submission] = []
    for index in range(1, count + 1):
        submission_id = f"s-{index:03d}"
        submissions.append(
            Submission(
                submission_id=submission_id,
                student_id=f"student-{index}",
                assignment_id="lr4",
                timestamp=_FIXED_TIMESTAMP,
                text=f"текст сдачи {submission_id}\nвторая строка\n",
                code=f"x = {index}\nprint(x)\n",
                ai_declaration=declaration,
            )
        )
    return submissions


def _analyze_one(
    submission: Submission, analyzer_id: str, context: AnalysisContext
) -> AnalysisReport:
    """Взять анализатор из реестра и выполнить анализ одной сдачи."""
    analyzer = create(analyzer_id)
    return analyzer.analyze(submission, context)


def measure_run(
    submissions: Sequence[Submission],
    analyzer_id: str = "length",
    mode: str = "sequential",
    workers: int = 3,
    context: AnalysisContext | None = None,
) -> dict[str, object]:
    """Замерить один прогон всех сдач в заданном режиме.

    Возвращает ``{"mode", "total", "succeeded", "errors", "wall_ms",
    "throughput_per_s"}``. ``wall_ms`` измеряется через
    ``time.perf_counter()``, ``throughput_per_s = total / (wall_s или 1e-9)``.
    Ошибки анализа ``AnalyzerError`` и прочие исключения ловятся вокруг
    каждой сдачи и не прерывают замер.
    """
    if context is None:
        context = _DEFAULT_CONTEXT
    if mode not in ("sequential", "concurrent"):
        raise ValueError(f"неизвестный режим замеров: {mode!r}")

    total = len(submissions)
    succeeded = 0
    errors = 0
    start = time.perf_counter()

    if mode == "sequential":
        for submission in submissions:
            try:
                _analyze_one(submission, analyzer_id, context)
                succeeded += 1
            except AnalyzerError:
                errors += 1
            except Exception:  # noqa: BLE001 — замер не прерывается одной сдачей
                errors += 1
    else:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(_analyze_one, submission, analyzer_id, context)
                for submission in submissions
            ]
            for future in futures:
                try:
                    future.result()
                    succeeded += 1
                except AnalyzerError:
                    errors += 1
                except Exception:  # noqa: BLE001 — см. выше
                    errors += 1

    wall_s = time.perf_counter() - start
    wall_ms = wall_s * 1000.0
    throughput_per_s = total / (wall_s or 1e-9)
    return {
        "mode": mode,
        "total": total,
        "succeeded": succeeded,
        "errors": errors,
        "wall_ms": wall_ms,
        "throughput_per_s": throughput_per_s,
    }


def compare_modes(
    submissions: Sequence[Submission],
    analyzer_id: str = "length",
    workers: int = 3,
) -> dict[str, dict[str, object]]:
    """Замерить последовательный и конкурентный режим на одном наборе сдач.

    Ключи результата: ``"sequential"`` и ``"concurrent"``.
    """
    return {
        "sequential": measure_run(submissions, analyzer_id, "sequential", workers),
        "concurrent": measure_run(submissions, analyzer_id, "concurrent", workers),
    }

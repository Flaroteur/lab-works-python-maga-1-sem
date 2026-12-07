"""Замеры wall time, throughput и числа ошибок (шаг 7.6 этапа Б ЛР 3).

Запускает один и тот же набор заданий дважды через ``Executor``:
последовательно (``concurrency_limit=1``) и конкурентно
(``concurrency_limit`` из аргументов), измеряя wall time, throughput и
число ошибок каждого режима. Выполнение идёт через ``Executor`` из
``executor.py``: анализатор берётся из ``lab1_intake.registry.create``
и оборачивается в ``SyncAnalyzerAdapter`` из ``adapter.py``.

Только стандартная библиотека.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from typing import Any

from lab1_intake.errors import AnalyzerError
from lab1_intake.models import AnalysisContext, Assignment, AiDeclaration, Submission
from lab1_intake.registry import create
from lab1_intake.sources import InMemorySource

from .adapter import SyncAnalyzerAdapter
from .executor import Executor
from .models import AnalysisJob, JobStatus

_RESULT_KEYS = (
    "sequential_wall_time",
    "sequential_throughput",
    "sequential_errors",
    "concurrent_wall_time",
    "concurrent_throughput",
    "concurrent_errors",
    "speedup",
)


def _submission_from_job(job: AnalysisJob) -> dict[str, Any]:
    """Синтетическая сдача из полей задания.

    ``AnalysisJob`` хранит только идентификаторы и хеши, поэтому для
    воспроизведения задания собираем минимальный словарь сдачи.
    """
    return {
        "submission_id": job.submission_id,
        "student_id": "measure-student",
        "assignment_id": "measure",
        "text": f"измерение задания {job.job_id}",
        "code": "x = 1\n",
        "ai_declaration": {"used": False, "description": None},
    }


def _context_for(submission: dict[str, Any]) -> AnalysisContext:
    """Контекст анализа для синтетической сдачи."""
    source = InMemorySource(
        [
            Submission(
                submission_id=submission["submission_id"],
                student_id=submission["student_id"],
                assignment_id=submission["assignment_id"],
                timestamp=datetime.now(),
                text=submission["text"],
                code=submission["code"],
                ai_declaration=AiDeclaration(
                    used=submission["ai_declaration"]["used"],
                    description=submission["ai_declaration"]["description"],
                ),
            )
        ]
    )
    return AnalysisContext(
        assignment=Assignment(assignment_id="measure", allowed_template=(), requirements=()),
        source=source,
    )


def _run_batch(
    jobs: list[AnalysisJob],
    analyzer_id: str,
    config_hash: str,
    concurrency_limit: int,
    queue_limit: int,
    timeout: float,
) -> tuple[float, int]:
    """Один прогон всех заданий: ``(wall_time, число ошибок)``."""
    start = time.perf_counter()
    with Executor(
        concurrency_limit=concurrency_limit, queue_limit=queue_limit, timeout=timeout
    ) as ex:
        for job in jobs:
            ex.submit(
                _submission_from_job(job),
                analyzer_id=analyzer_id,
                config_hash=config_hash,
                idempotency_key=job.job_id,
            )
        results = ex.execute()
    wall_time = time.perf_counter() - start
    errors = sum(1 for result in results if result.status == JobStatus.failed)
    return wall_time, errors


def run_measurements(
    jobs: list[AnalysisJob],
    analyzer_id: str,
    config_hash: str,
    concurrency_limit: int,
    queue_limit: int,
    timeout: float,
) -> dict:
    """Замеры для последовательного и конкурентного режима на одном наборе заданий.

    Возвращает словарь с ключами: ``sequential_wall_time``,
    ``sequential_throughput``, ``sequential_errors``,
    ``concurrent_wall_time``, ``concurrent_throughput``,
    ``concurrent_errors``, ``speedup``.
    """
    # Проверяем анализатор заранее: неизвестный id бросает AnalyzerError,
    # который ``main()`` переведёт в JSON-ошибку без traceback.
    analyzer = create(analyzer_id)
    adapter = SyncAnalyzerAdapter(analyzer)
    if jobs:
        # Прогрев адаптера вне замеров: холодный старт пула потоков и
        # реестра не должен попасть в wall time.
        try:
            submission = _submission_from_job(jobs[0])
            adapter.analyze(submission, _context_for(submission))
        except Exception:  # noqa: BLE001 — прогрев опционален, замеры не отменяются
            pass

    sequential_wall, sequential_errors = _run_batch(
        jobs,
        analyzer_id,
        config_hash,
        concurrency_limit=1,
        queue_limit=queue_limit,
        timeout=timeout,
    )
    concurrent_wall, concurrent_errors = _run_batch(
        jobs,
        analyzer_id,
        config_hash,
        concurrency_limit=concurrency_limit,
        queue_limit=queue_limit,
        timeout=timeout,
    )

    jobs_count = len(jobs)
    sequential_throughput = jobs_count / sequential_wall if sequential_wall > 0 else 0.0
    concurrent_throughput = jobs_count / concurrent_wall if concurrent_wall > 0 else 0.0
    speedup = sequential_wall / concurrent_wall if concurrent_wall > 0 else 0.0

    return {
        "sequential_wall_time": sequential_wall,
        "sequential_throughput": sequential_throughput,
        "sequential_errors": sequential_errors,
        "concurrent_wall_time": concurrent_wall,
        "concurrent_throughput": concurrent_throughput,
        "concurrent_errors": concurrent_errors,
        "speedup": speedup,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lab3_executor.measure",
        description="Замеры wall time / throughput / ошибок для последовательного и конкурентного режима.",
    )
    parser.add_argument(
        "--analyzer-id", required=True, help="идентификатор анализатора из реестра ЛР 1"
    )
    parser.add_argument("--config-hash", default="cfg", help="хеш конфигурации анализа")
    parser.add_argument(
        "--jobs", type=int, default=20, help="число синтетических заданий (20+)"
    )
    parser.add_argument(
        "--concurrency-limit",
        type=int,
        default=4,
        help="лимит параллельности конкурентного режима",
    )
    parser.add_argument("--queue-limit", type=int, default=100, help="лимит очереди")
    parser.add_argument("--timeout", type=float, default=10.0, help="тайм-аут на задание, секунды")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    jobs = [
        AnalysisJob(
            job_id=f"measure-{i}",
            submission_id=f"sub-{i}",
            submission_hash="",
            analyzer_id=args.analyzer_id,
            config_hash=args.config_hash,
            status=JobStatus.pending,
            attempt_no=0,
        )
        for i in range(max(args.jobs, 1))
    ]
    try:
        result = run_measurements(
            jobs,
            analyzer_id=args.analyzer_id,
            config_hash=args.config_hash,
            concurrency_limit=args.concurrency_limit,
            queue_limit=args.queue_limit,
            timeout=args.timeout,
        )
    except AnalyzerError as exc:
        print(
            json.dumps({"code": exc.code, "message": exc.message}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 1
    except Exception as exc:  # noqa: BLE001 — CLI не должна печатать traceback
        print(
            json.dumps({"code": "error", "message": str(exc) or type(exc).__name__}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

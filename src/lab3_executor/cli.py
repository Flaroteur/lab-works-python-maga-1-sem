"""CLI интерфейс исполнения: submit, analyze, status, report (этап Б ЛР 3).

Только стандартная библиотека (`argparse`, `json`, `sys`).
Чтение сдач — через ``lab1_intake.sources.JsonlSource`` (каждая строка JSONL — сдача).
Исполнение — через ``Executor`` в контекстном менеджере.
Ошибки выводятся как JSON с полями ``code``/``message``, без traceback.
"""

from __future__ import annotations

import argparse
import json
import sys
from argparse import Namespace
from dataclasses import asdict
from typing import Sequence

from lab1_intake.sources import JsonlSource

from .errors import ExecutorError
from .executor import Executor
from .models import JobStatus
from .repository_memory import InMemoryJobRepository
from .repository_sqlite import SqliteJobRepository


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lab3_executor",
        description="Конкурентный анализ сдач из JSONL (submit/analyze/status/report)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def _limits(parser: argparse.ArgumentParser) -> None:
        parser.add_argument("--concurrency-limit", type=int, default=3)
        parser.add_argument("--queue-limit", type=int, default=10)
        parser.add_argument("--timeout", type=float, default=5.0)

    p_submit = sub.add_parser(
        "submit", help="поставить сдачи из JSONL-файла в очередь на анализ"
    )
    p_submit.add_argument("path", help="путь к JSONL-файлу со сдачами")
    p_submit.add_argument(
        "--db",
        default=".lab3_jobs.db",
        help="путь к файлу SQLite-хранилища задач (по умолчанию .lab3_jobs.db)",
    )
    p_submit.add_argument(
        "--analyzer-id", required=True, help="идентификатор анализатора из реестра ЛР 1"
    )
    p_submit.add_argument("--config-hash", required=True, help="хеш конфигурации анализа")
    p_submit.add_argument(
        "--idempotency-key", required=True, help="ключ идемпотентности постановки"
    )
    _limits(p_submit)

    p_analyze = sub.add_parser(
        "analyze", help="выполнить поставленные задачи и вывести итоговые статусы"
    )
    p_analyze.add_argument(
        "--db",
        default=".lab3_jobs.db",
        help="путь к файлу SQLite-хранилища задач (по умолчанию .lab3_jobs.db)",
    )
    _limits(p_analyze)

    p_status = sub.add_parser("status", help="вывести статус задачи по job_id")
    p_status.add_argument(
        "--db",
        default=".lab3_jobs.db",
        help="путь к файлу SQLite-хранилища задач (по умолчанию .lab3_jobs.db)",
    )
    p_status.add_argument("job_id")

    p_report = sub.add_parser(
        "report", help="вывести отчёт задачи по job_id или ошибку not_found"
    )
    p_report.add_argument(
        "--db",
        default=".lab3_jobs.db",
        help="путь к файлу SQLite-хранилища задач (по умолчанию .lab3_jobs.db)",
    )
    p_report.add_argument("job_id")

    return parser


def _error(code: str, message: str) -> None:
    """Напечатать ошибку как JSON и не печатать traceback."""
    print(
        json.dumps({"code": code, "message": message}, ensure_ascii=False),
        file=sys.stderr,
    )


def _job_dict(job) -> dict[str, str]:
    return {"job_id": job.job_id, "status": job.status.value}


def _result_dict(result) -> dict[str, str]:
    return {"job_id": result.job_id, "status": result.status.value}


def cmd_submit(
    args: Namespace,
    executor: Executor,
    repo: InMemoryJobRepository | None = None,
) -> int:
    jobs: list[dict[str, str]] = []
    with JsonlSource(args.path) as source:
        for submission in source.iter_submissions():
            job = executor.submit(
                submission,
                analyzer_id=args.analyzer_id,
                config_hash=args.config_hash,
                idempotency_key=args.idempotency_key,
            )
            if repo is not None:
                repo.add(job)
            jobs.append(_job_dict(job))
    print(json.dumps({"jobs": jobs}, ensure_ascii=False))
    return 0


def cmd_analyze(args: Namespace, executor: Executor) -> int:
    results = executor.execute()
    print(json.dumps([_result_dict(result) for result in results], ensure_ascii=False))
    return 0


def cmd_status(args: Namespace, executor: Executor) -> int:
    status = executor.status(args.job_id)
    if status is None:
        _error("not_found", f"задача {args.job_id} не найдена")
        return 1
    print(
        json.dumps({"job_id": args.job_id, "status": status.value}, ensure_ascii=False)
    )
    return 0


def cmd_report(args: Namespace, executor: Executor) -> int:
    result = executor.report(args.job_id)
    if result is None or result.report is None:
        _error("not_found", f"отчёт для задачи {args.job_id} не найден")
        return 1
    print(json.dumps(asdict(result.report), ensure_ascii=False))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    concurrency_limit = getattr(args, "concurrency_limit", 3)
    queue_limit = getattr(args, "queue_limit", 10)
    timeout = getattr(args, "timeout", 5.0)
    db_path = getattr(args, "db", ".lab3_jobs.db")
    repo = SqliteJobRepository(db_path)
    try:
        with Executor(
            concurrency_limit=concurrency_limit,
            queue_limit=queue_limit,
            timeout=timeout,
            repository=repo,
        ) as executor:
            if args.command == "submit":
                return cmd_submit(args, executor)
            if args.command == "analyze":
                return cmd_analyze(args, executor)
            if args.command == "status":
                return cmd_status(args, executor)
            if args.command == "report":
                return cmd_report(args, executor)
    except ExecutorError as exc:
        _error(exc.code, exc.message)
        return 1
    except Exception as exc:  # noqa: BLE001 — CLI не должна печатать traceback
        _error("error", str(exc) or type(exc).__name__)
        return 1
    finally:
        repo.close()
    _error("error", f"неизвестная команда {args.command!r}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

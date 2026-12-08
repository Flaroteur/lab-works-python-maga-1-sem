"""CLI ЛР 4: submit, analyze, status, report, teacher-decision, backup, restore, resume.

Только стандартная библиотека (`argparse`, `json`, `sys`, `time`, `uuid`,
`dataclasses`). Ошибки выводятся как JSON с полями ``code``/``message`` в stderr,
без traceback.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
import uuid
from argparse import Namespace
from dataclasses import asdict
from typing import Sequence

from lab1_intake.hashing import hash_submission
from lab1_intake.models import AnalysisContext, Assignment
from lab1_intake.repository import InMemoryRepository
from lab1_intake.service import IntakeService
from lab1_intake.sources import JsonlSource
from lab3_executor.errors import ExecutorError
from lab3_executor.models import AnalysisJob, JobStatus
from lab4_release.backup_restore import backup, restore
from lab4_release.diagnostic import diagnostic_report
from lab4_release.errors import RecoveryError
from lab4_release.logging_struct import struct_log
from lab4_release.models import JobAttempt
from lab4_release.recovery import recover_unfinished
from lab4_release.repository_sqlite import SqliteReleaseRepository
from lab4_release.teacher_decision import create_decision

_DEFAULT_DB = ".lab4_release.db"
_ANALYZE_IDEMPOTENCY_PREFIX = "analyze:"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lab4_release",
        description="CLI надёжного релиза: submit/analyze/status/report/teacher-decision/backup/restore/resume",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def _db(parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "--db",
            default=_DEFAULT_DB,
            help=f"путь к файлу SQLite-хранилища (по умолчанию {_DEFAULT_DB!r})",
        )

    p_submit = sub.add_parser(
        "submit", help="поставить сдачи из JSONL-файла в очередь на анализ"
    )
    p_submit.add_argument("path", help="путь к JSONL-файлу со сдачами")
    p_submit.add_argument(
        "--analyzer-id", required=True, help="идентификатор анализатора из реестра ЛР 1"
    )
    p_submit.add_argument(
        "--config-hash", required=True, help="хеш конфигурации анализа"
    )
    p_submit.add_argument(
        "--idempotency-key",
        required=True,
        help="базовый ключ идемпотентности постановки",
    )
    _db(p_submit)

    p_analyze = sub.add_parser(
        "analyze", help="проанализировать сдачи из JSONL и сохранить отчёты"
    )
    p_analyze.add_argument("path", help="путь к JSONL-файлу со сдачами")
    p_analyze.add_argument(
        "--analyzer-id", required=True, help="идентификатор анализатора из реестра ЛР 1"
    )
    _db(p_analyze)

    p_status = sub.add_parser("status", help="вывести статус задания по job_id")
    p_status.add_argument("job_id")
    _db(p_status)

    p_report = sub.add_parser(
        "report", help="вывести отчёт задания по job_id или ошибку not_found"
    )
    p_report.add_argument("job_id")
    _db(p_report)

    p_decision = sub.add_parser(
        "teacher-decision", help="сохранить решение преподавателя по отчёту"
    )
    p_decision.add_argument("--report-id", required=True)
    p_decision.add_argument("--teacher-id", required=True)
    p_decision.add_argument(
        "--outcome",
        required=True,
        help="no_issue | needs_clarification | policy_violation",
    )
    p_decision.add_argument(
        "--rationale",
        default="",
        help="обоснование (обязательно при policy_violation)",
    )
    _db(p_decision)

    p_backup = sub.add_parser("backup", help="скопировать файл SQLite-хранилища")
    p_backup.add_argument("--backup-path", required=True)
    _db(p_backup)

    p_restore = sub.add_parser(
        "restore", help="восстановить файл SQLite-хранилища из копии"
    )
    p_restore.add_argument("--backup-path", required=True)
    _db(p_restore)

    p_resume = sub.add_parser(
        "resume", help="восстановить незавершённые попытки по политике"
    )
    p_resume.add_argument("--policy", required=True, help="retry | fail")
    _db(p_resume)

    return parser


def _error(code: str, message: str) -> None:
    """Напечатать ошибку как JSON в stderr и не печатать traceback."""
    print(
        json.dumps({"code": code, "message": message}, ensure_ascii=False),
        file=sys.stderr,
    )


def _job_dict(job: AnalysisJob) -> dict:
    data = asdict(job)
    data["status"] = job.status.value
    return data


def _attempt_dict(attempt: JobAttempt) -> dict:
    data = asdict(attempt)
    data["status"] = attempt.status.value
    return data


def cmd_submit(args: Namespace, repo: SqliteReleaseRepository) -> int:
    jobs: list[dict[str, str]] = []
    with JsonlSource(args.path) as source:
        for submission in source.iter_submissions():
            job = AnalysisJob(
                job_id=submission.submission_id,
                submission_id=submission.submission_id,
                submission_hash=hash_submission(submission),
                analyzer_id=args.analyzer_id,
                config_hash=args.config_hash,
                status=JobStatus.pending,
                attempt_no=0,
                created_at=time.time(),
            )
            repo.add(
                job,
                idempotency_key=f"{args.idempotency_key}:{submission.submission_id}",
            )
            stored = repo.get(submission.submission_id)
            jobs.append(
                {
                    "job_id": stored.job_id if stored is not None else job.job_id,
                    "status": (
                        stored.status.value if stored is not None else job.status.value
                    ),
                }
            )
    print(json.dumps({"jobs": jobs}, ensure_ascii=False))
    return 0


def cmd_analyze(args: Namespace, repo: SqliteReleaseRepository) -> int:
    with JsonlSource(args.path) as source:
        submissions = list(source.iter_submissions())
    context = AnalysisContext(
        assignment=Assignment(assignment_id="default", allowed_template=()),
        source=None,
    )
    service = IntakeService(InMemoryRepository())
    results = service.analyze(submissions, context, args.analyzer_id)
    for submission, result in zip(submissions, results):
        job_id = submission.submission_id
        job = repo.get(job_id)
        if job is None:
            job = AnalysisJob(
                job_id=job_id,
                submission_id=submission.submission_id,
                submission_hash=hash_submission(submission),
                analyzer_id=args.analyzer_id,
                config_hash="",
                status=JobStatus.pending,
                attempt_no=0,
                created_at=time.time(),
            )
            repo.add(job, idempotency_key=f"{_ANALYZE_IDEMPOTENCY_PREFIX}{job_id}")
        existing = [a for a in repo.list_attempts() if a.job_id == job_id]
        attempt_no = len(existing) + 1
        correlation_id = uuid.uuid4().hex
        started_at = time.time()
        attempt = JobAttempt(
            attempt_id=uuid.uuid4().hex,
            job_id=job_id,
            attempt_no=attempt_no,
            status=JobStatus.running,
            started_at=started_at,
            finished_at=None,
            duration_ms=0,
            error_code=None,
            analyzer_version=None,
            correlation_id=correlation_id,
        )
        repo.add_attempt(attempt)
        repo.update_status(job_id, JobStatus.running, started_at=started_at)
        print(
            struct_log(
                "attempt_started",
                correlation_id=correlation_id,
                job_id=job_id,
                attempt_no=attempt_no,
                status="running",
                duration_ms=0,
                error_code=None,
                analyzer_version=None,
            ),
            file=sys.stderr,
        )
        if result.report is not None:
            finished_at = time.time()
            duration_ms = int((finished_at - started_at) * 1000)
            attempt = dataclasses.replace(
                attempt,
                status=JobStatus.succeeded,
                finished_at=finished_at,
                duration_ms=duration_ms,
                analyzer_version=result.report.analyzer_version,
            )
            repo.update_attempt(attempt)
            repo.update_status(job_id, JobStatus.succeeded, finished_at=finished_at)
            repo.save_report(job_id, result.report)
            print(
                struct_log(
                    "attempt_finished",
                    correlation_id=correlation_id,
                    job_id=job_id,
                    attempt_no=attempt_no,
                    status="succeeded",
                    duration_ms=duration_ms,
                    error_code=None,
                    analyzer_version=result.report.analyzer_version,
                ),
                file=sys.stderr,
            )
        else:
            finished_at = time.time()
            duration_ms = int((finished_at - started_at) * 1000)
            error_code = (
                result.error.code if result.error is not None else "ANALYZER_ERROR"
            )
            attempt = dataclasses.replace(
                attempt,
                status=JobStatus.failed,
                finished_at=finished_at,
                duration_ms=duration_ms,
                error_code=error_code,
            )
            repo.update_attempt(attempt)
            repo.update_status(job_id, JobStatus.failed, finished_at=finished_at, error=error_code)
            print(
                struct_log(
                    "attempt_finished",
                    correlation_id=correlation_id,
                    job_id=job_id,
                    attempt_no=attempt_no,
                    status="failed",
                    duration_ms=duration_ms,
                    error_code=error_code,
                    analyzer_version=None,
                ),
                file=sys.stderr,
            )
    summary = diagnostic_report(repo)
    print(
        json.dumps(
            {"by_status": summary["by_status"], "total_retries": summary["total_retries"]},
            ensure_ascii=False,
        )
    )
    return 0


def cmd_status(args: Namespace, repo: SqliteReleaseRepository) -> int:
    job = repo.get(args.job_id)
    if job is None:
        _error("not_found", f"задание {args.job_id} не найдено")
        return 1
    print(json.dumps(_job_dict(job), ensure_ascii=False))
    return 0


def cmd_report(args: Namespace, repo: SqliteReleaseRepository) -> int:
    report = repo.get_report(args.job_id)
    if report is None:
        _error("not_found", f"отчёт для задания {args.job_id} не найден")
        return 1
    print(json.dumps(asdict(report), ensure_ascii=False))
    return 0


def cmd_teacher_decision(
    args: Namespace, repo: SqliteReleaseRepository
) -> int:
    decision = create_decision(
        repo, args.report_id, args.teacher_id, args.outcome, args.rationale
    )
    print(json.dumps(asdict(decision), ensure_ascii=False))
    return 0


def cmd_backup(args: Namespace, repo: SqliteReleaseRepository) -> int:
    backup(args.db, args.backup_path)
    print(json.dumps({"backup": args.backup_path}, ensure_ascii=False))
    return 0


def cmd_restore(args: Namespace, repo: SqliteReleaseRepository) -> int:
    restore(args.backup_path, args.db)
    print(json.dumps({"restore": args.db}, ensure_ascii=False))
    return 0


def cmd_resume(args: Namespace, repo: SqliteReleaseRepository) -> int:
    recovered = recover_unfinished(repo, policy=args.policy)
    print(
        json.dumps(
            {"recovered": [_attempt_dict(a) for a in recovered]},
            ensure_ascii=False,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if argv and argv[0] == "cli":
        argv = argv[1:]
    parser = _build_parser()
    args = parser.parse_args(argv)
    db_path = getattr(args, "db", _DEFAULT_DB)
    repo = SqliteReleaseRepository(db_path)
    try:
        if args.command == "submit":
            return cmd_submit(args, repo)
        if args.command == "analyze":
            return cmd_analyze(args, repo)
        if args.command == "status":
            return cmd_status(args, repo)
        if args.command == "report":
            return cmd_report(args, repo)
        if args.command == "teacher-decision":
            return cmd_teacher_decision(args, repo)
        if args.command == "backup":
            return cmd_backup(args, repo)
        if args.command == "restore":
            return cmd_restore(args, repo)
        if args.command == "resume":
            return cmd_resume(args, repo)
    except ExecutorError as exc:
        _error(exc.code, exc.message)
        return 1
    except RecoveryError as exc:
        _error(exc.code, exc.message)
        return 1
    except ValueError as exc:
        _error("error", str(exc) or type(exc).__name__)
        return 1
    except FileNotFoundError as exc:
        _error("not_found", str(exc) or type(exc).__name__)
        return 1
    except Exception as exc:  # noqa: BLE001 — CLI не должна печатать traceback
        _error("error", str(exc) or type(exc).__name__)
        return 1
    _error("error", f"неизвестная команда {args.command!r}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

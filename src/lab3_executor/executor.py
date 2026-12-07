"""Исполнитель задач: submit, execute, cancel, status, report.

Этап А ЛР 3. Конкурентное выполнение в пуле потоков с ограничением
параллельности (семафор очереди), ограниченной очередью, тайм-аутом на
задачу и сбором ошибок (collect-errors: один провал не отменяет остальные).
Только стандартная библиотека.
"""

from __future__ import annotations

import threading
import time
import uuid
from concurrent.futures import (
    CancelledError as FutureCancelledError,
    ThreadPoolExecutor,
    TimeoutError as _FutureTimeoutError,
)
from dataclasses import replace
from datetime import datetime

from lab1_intake.hashing import hash_submission
from lab1_intake.models import AnalysisContext, Assignment, AiDeclaration, Submission
from lab1_intake.registry import create
from lab1_intake.sources import InMemorySource

from .adapter import SyncAnalyzerAdapter
from .errors import IdempotencyConflictError
from .models import AnalysisJob, JobResult, JobStatus
from .queue import BoundedJobQueue
from .repository import JobRepository

_TERMINAL_STATUSES = frozenset(
    {JobStatus.succeeded, JobStatus.failed, JobStatus.cancelled, JobStatus.timeout}
)

_TRANSITIONS = {
    JobStatus.pending: frozenset({JobStatus.running, JobStatus.cancelled}),
    JobStatus.running: _TERMINAL_STATUSES,
}


class Executor:
    """Исполняет поставленные задачи в пуле потоков с лимитами."""

    def __init__(
        self,
        concurrency_limit: int,
        queue_limit: int,
        timeout: float,
        repository: JobRepository | None = None,
    ) -> None:
        self._queue = BoundedJobQueue(
            concurrency_limit=concurrency_limit, queue_limit=queue_limit
        )
        self._timeout = timeout
        self._jobs: dict[str, AnalysisJob] = {}
        self._results: dict[str, JobResult] = {}
        self._futures: dict[str, object] = {}
        self._submissions: dict[str, object] = {}
        self._cancelled: set[str] = set()
        self._idempotency: dict[str, tuple[str, str, str, str]] = {}
        self._repository = repository
        self._lock = threading.Lock()
        self._pool: ThreadPoolExecutor | None = None

    # контекстный менеджер --------------------------------------------------
    def __enter__(self) -> "Executor":
        self._pool = ThreadPoolExecutor(max_workers=self._queue.concurrency_limit)
        return self

    def __exit__(self, *exc: object) -> bool:
        if self._pool is not None:
            self._pool.shutdown(wait=True, cancel_futures=True)
            self._pool = None
        return False

    def _ensure_pool(self) -> ThreadPoolExecutor:
        if self._pool is None:
            self._pool = ThreadPoolExecutor(max_workers=self._queue.concurrency_limit)
        return self._pool

    # отправка --------------------------------------------------------------
    def submit(
        self,
        submission: object,
        analyzer_id: str,
        config_hash: str,
        idempotency_key: str,
    ) -> AnalysisJob:
        sub = self._to_submission(submission)
        submission_hash = hash_submission(sub)
        submission_id = sub.submission_id

        # Идемпотентность между процессами: репозиторий уже может содержать
        # задачу с таким ключом (сохранённую предыдущим процессом). Если нашли
        # — возвращаем существующую задачу, не создавая дубль. Если репозитория
        # нет (этап А, только in-memory), проверка идёт по _idempotency ниже.
        if self._repository is not None:
            existing = self._repository.find_by_idempotency_key(idempotency_key)
            if existing is not None:
                if (
                    existing.submission_hash,
                    existing.analyzer_id,
                    existing.config_hash,
                ) == (submission_hash, analyzer_id, config_hash):
                    return existing
                raise IdempotencyConflictError(
                    f"ключ идемпотентности {idempotency_key!r} с другой нагрузкой"
                )

        with self._lock:
            if idempotency_key in self._idempotency:
                stored_hash, stored_analyzer, stored_config, job_id = self._idempotency[
                    idempotency_key
                ]
                if (stored_hash, stored_analyzer, stored_config) == (
                    submission_hash,
                    analyzer_id,
                    config_hash,
                ):
                    return self._jobs[job_id]
                raise IdempotencyConflictError(
                    f"ключ идемпотентности {idempotency_key!r} с другой нагрузкой"
                )
            job_id = str(uuid.uuid4())
            job = AnalysisJob(
                job_id=job_id,
                submission_id=submission_id,
                submission_hash=submission_hash,
                analyzer_id=analyzer_id,
                config_hash=config_hash,
                status=JobStatus.pending,
                attempt_no=0,
                created_at=time.time(),
            )
        # put может бросить QueueFullError — тогда задача не регистрируется.
        self._queue.put(job)
        with self._lock:
            self._jobs[job_id] = job
            self._submissions[job_id] = sub
            self._idempotency[idempotency_key] = (
                submission_hash,
                analyzer_id,
                config_hash,
                job_id,
            )
        if self._repository is not None:
            self._repository.add(job, idempotency_key)
        return job

    def _to_submission(self, submission: object) -> Submission:
        if isinstance(submission, Submission):
            return submission
        if isinstance(submission, dict):
            ai_declaration = submission.get("ai_declaration")
            if isinstance(ai_declaration, dict):
                ai_declaration = AiDeclaration(**ai_declaration)
            elif ai_declaration is None:
                ai_declaration = AiDeclaration(used=False, description=None)
            return Submission(
                submission_id=str(submission.get("submission_id", "")),
                student_id=str(submission.get("student_id", "")),
                assignment_id=str(submission.get("assignment_id", "")),
                timestamp=datetime.now(),
                text=str(submission.get("text", "")),
                code=str(submission.get("code", "")),
                ai_declaration=ai_declaration,
            )
        raise TypeError(
            "submission должен быть dict или lab1_intake.models.Submission"
        )

    # выполнение ------------------------------------------------------------
    def execute(self) -> list[JobResult]:
        results: list[JobResult] = []
        futures: dict = {}
        while True:
            try:
                job = self._queue.get()
            except IndexError:
                break
            job_id = job.job_id
            with self._lock:
                if self._jobs[job_id].status in _TERMINAL_STATUSES:
                    # отменено до старта: не запускаем, фиксируем результат
                    self._results[job_id] = JobResult(
                        job_id=job_id,
                        status=JobStatus.cancelled,
                        report=None,
                        error=None,
                    )
                    continue
            future = self._ensure_pool().submit(self._run_one, job)
            with self._lock:
                self._futures[job_id] = future
            futures[future] = job

        # Каждой задаче даётся свой тайм-аут: итерируем все фьючерсы и
        # ждём результат не дольше self._timeout. Один провал не отменяет
        # остальные (collect-errors).
        for future, job in futures.items():
            job_id = job.job_id
            try:
                report = future.result(timeout=self._timeout)
            except FutureCancelledError:
                self._set_status(job_id, JobStatus.cancelled)
                result = JobResult(
                    job_id=job_id,
                    status=JobStatus.cancelled,
                    report=None,
                    error=None,
                )
            except _FutureTimeoutError:
                self._set_status(job_id, JobStatus.timeout)
                result = JobResult(
                    job_id=job_id,
                    status=JobStatus.timeout,
                    report=None,
                    error=None,
                )
            except Exception as exc:  # noqa: BLE001 — collect-errors
                error = str(exc) or type(exc).__name__
                self._set_status(job_id, JobStatus.failed, error=error)
                result = JobResult(
                    job_id=job_id,
                    status=JobStatus.failed,
                    report=None,
                    error=error,
                )
            else:
                self._set_status(job_id, JobStatus.succeeded)
                if self._repository is not None:
                    self._repository.save_report(job_id, report)
                result = JobResult(
                    job_id=job_id,
                    status=JobStatus.succeeded,
                    report=report,
                    error=None,
                )
            self._results[job_id] = result
            results.append(result)
        return results

    def _run_one(self, job: AnalysisJob) -> object:
        job_id = job.job_id
        self._queue.acquire()
        try:
            with self._lock:
                if self._jobs[job_id].status in _TERMINAL_STATUSES:
                    raise FutureCancelledError(f"задача {job_id} отменена до запуска")
            self._set_status(job_id, JobStatus.running)
            if job_id in self._cancelled:
                raise FutureCancelledError(f"задача {job_id} отменена")
            sub = self._submissions[job_id]
            analyzer = create(job.analyzer_id)
            adapter = SyncAnalyzerAdapter(analyzer)
            context = self._build_context(sub)
            report = adapter.analyze(sub, context, timeout=self._timeout)
            if job_id in self._cancelled:
                raise FutureCancelledError(f"задача {job_id} отменена после анализа")
            return report
        finally:
            self._queue.task_done()

    def _build_context(self, submission: Submission) -> AnalysisContext:
        assignment = Assignment(
            assignment_id=submission.assignment_id,
            allowed_template=(),
            requirements=(),
        )
        source = InMemorySource([submission])
        return AnalysisContext(assignment=assignment, source=source)

    # отмена и статус -------------------------------------------------------
    def cancel(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return False
            if job.status in _TERMINAL_STATUSES:
                return False
            self._cancelled.add(job_id)
            if job.status is JobStatus.pending:
                self._set_status_locked(job_id, JobStatus.cancelled)
        future = self._futures.get(job_id)
        if future is not None:
            future.cancel()
        return True

    def status(self, job_id: str) -> JobStatus | None:
        if self._repository is not None:
            job = self._repository.get(job_id)
            return job.status if job is not None else None
        with self._lock:
            job = self._jobs.get(job_id)
            return job.status if job is not None else None

    def report(self, job_id: str) -> JobResult | None:
        if self._repository is not None:
            saved_report = self._repository.get_report(job_id)
            if saved_report is None:
                return None
            job = self._repository.get(job_id)
            status = job.status if job is not None else JobStatus.succeeded
            return JobResult(
                job_id=job_id,
                status=status,
                report=saved_report,
                error=None,
            )
        with self._lock:
            return self._results.get(job_id)

    # внутренние helpers -----------------------------------------------------
    def _set_status(
        self, job_id: str, new_status: JobStatus, error: str | None = None
    ) -> None:
        with self._lock:
            self._set_status_locked(job_id, new_status, error)

    def _set_status_locked(
        self, job_id: str, new_status: JobStatus, error: str | None = None
    ) -> None:
        job = self._jobs[job_id]
        old = job.status
        if old == new_status:
            return
        allowed = _TRANSITIONS.get(old, frozenset())
        if new_status not in allowed:
            raise ValueError(
                f"недопустимый переход статуса {old.value} -> {new_status.value}"
            )
        data: dict[str, object] = {"status": new_status}
        if new_status is JobStatus.running:
            data["started_at"] = time.time()
        elif new_status in _TERMINAL_STATUSES:
            data["finished_at"] = time.time()
        if error is not None:
            data["error"] = error
        self._jobs[job_id] = replace(job, **data)
        if self._repository is not None:
            self._repository.update_status(
                job_id,
                new_status,
                started_at=data.get("started_at"),
                finished_at=data.get("finished_at"),
                error=data.get("error"),
            )

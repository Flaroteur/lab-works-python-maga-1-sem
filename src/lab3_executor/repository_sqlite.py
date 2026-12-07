"""Репозиторий задач на SQLite (SqliteJobRepository, этап Б ЛР 3).

Таблицы ``jobs`` и ``reports`` в одном файле ``.db``; ``idempotency_key`` с
уникальным ограничением в таблице ``jobs``. Запись ``succeeded`` + отчёт —
одна транзакция ``BEGIN ... COMMIT``, при ошибке — ``ROLLBACK``. Новый
экземпляр на том же ``.db`` видит данные предыдущего (persistence).

Только стандартная библиотека (`sqlite3`, `threading`, `json`).
"""

from __future__ import annotations

import sqlite3
import threading
import time
from dataclasses import asdict
from json import dumps, loads

from lab1_intake.models import AnalysisReport, Evidence

from .errors import NotFoundError
from .models import AnalysisJob, JobStatus
from .repository import JobRepository

_CREATE_JOBS = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    submission_id TEXT NOT NULL,
    submission_hash TEXT NOT NULL,
    analyzer_id TEXT NOT NULL,
    config_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    attempt_no INTEGER NOT NULL,
    created_at REAL,
    started_at REAL,
    finished_at REAL,
    error TEXT,
    idempotency_key TEXT UNIQUE
)
"""

_CREATE_REPORTS = """
CREATE TABLE IF NOT EXISTS reports (
    job_id TEXT PRIMARY KEY,
    analyzer_id TEXT NOT NULL,
    analyzer_version TEXT NOT NULL,
    score REAL,
    rubric_feedback TEXT NOT NULL,
    similarity REAL,
    evidence TEXT NOT NULL
)
"""

_JOB_COLUMNS = (
    "job_id, submission_id, submission_hash, analyzer_id, config_hash, status, "
    "attempt_no, created_at, started_at, finished_at, error"
)


class SqliteJobRepository(JobRepository):
    """Репозиторий задач в файле SQLite.

    ``check_same_thread=False`` вместе с ``threading.Lock`` допускает доступ из
    разных потоков. Каждый экземпляр открывает своё соединение к одному файлу,
    поэтому новый экземпляр на том же ``.db`` видит данные предыдущего.
    """

    def __init__(self, db_path: str) -> None:
        self._db_path = str(db_path)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.isolation_level = None  # транзакции управляем явно
        self._conn.executescript(_CREATE_JOBS + ";" + _CREATE_REPORTS)

    def close(self) -> None:
        """Закрыть соединение с базой данных."""
        with self._lock:
            self._conn.close()

    def add(self, job: AnalysisJob, idempotency_key: str | None = None) -> None:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                self._conn.execute(
                    f"INSERT INTO jobs ({_JOB_COLUMNS}, idempotency_key) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        job.job_id,
                        job.submission_id,
                        job.submission_hash,
                        job.analyzer_id,
                        job.config_hash,
                        job.status.value,
                        job.attempt_no,
                        job.created_at,
                        job.started_at,
                        job.finished_at,
                        job.error,
                        idempotency_key,
                    ),
                )
                self._conn.execute("COMMIT")
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise

    def get(self, job_id: str) -> AnalysisJob | None:
        with self._lock:
            row = self._conn.execute(
                f"SELECT {_JOB_COLUMNS} FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
        return self._row_to_job(row) if row is not None else None

    def update_status(
        self,
        job_id: str,
        status: JobStatus,
        started_at: float | None = None,
        finished_at: float | None = None,
        error: str | None = None,
    ) -> None:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                cur = self._conn.execute(
                    "UPDATE jobs SET status = ?, started_at = COALESCE(?, started_at), "
                    "finished_at = COALESCE(?, finished_at), error = ? WHERE job_id = ?",
                    (status.value, started_at, finished_at, error, job_id),
                )
                if cur.rowcount == 0:
                    raise NotFoundError(f"задача {job_id} не найдена")
                self._conn.execute("COMMIT")
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise

    def save_report(self, job_id: str, report: AnalysisReport) -> None:
        if not isinstance(report, AnalysisReport):
            raise ValueError("report должен быть AnalysisReport")
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                if self._conn.execute(
                    "SELECT 1 FROM jobs WHERE job_id = ?", (job_id,)
                ).fetchone() is None:
                    raise NotFoundError(f"задача {job_id} не найдена")
                self._conn.execute(
                    """INSERT INTO reports
                       (job_id, analyzer_id, analyzer_version, score,
                        rubric_feedback, similarity, evidence)
                       VALUES (?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(job_id) DO UPDATE SET
                         analyzer_id = excluded.analyzer_id,
                         analyzer_version = excluded.analyzer_version,
                         score = excluded.score,
                         rubric_feedback = excluded.rubric_feedback,
                         similarity = excluded.similarity,
                         evidence = excluded.evidence""",
                    (
                        job_id,
                        report.analyzer_id,
                        report.analyzer_version,
                        report.score,
                        report.rubric_feedback,
                        report.similarity,
                        dumps([asdict(evidence) for evidence in report.evidence], ensure_ascii=False),
                    ),
                )
                # succeeded + отчёт пишутся в одной транзакции
                self._conn.execute(
                    "UPDATE jobs SET status = ?, finished_at = ? WHERE job_id = ?",
                    (JobStatus.succeeded.value, time.time(), job_id),
                )
                self._conn.execute("COMMIT")
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise

    def list_all(self) -> list[AnalysisJob]:
        with self._lock:
            rows = self._conn.execute(
                f"SELECT {_JOB_COLUMNS} FROM jobs ORDER BY job_id"
            ).fetchall()
        return [self._row_to_job(row) for row in rows]

    def find_by_idempotency_key(self, key: str) -> AnalysisJob | None:
        with self._lock:
            row = self._conn.execute(
                f"SELECT {_JOB_COLUMNS} FROM jobs WHERE idempotency_key = ?", (key,)
            ).fetchone()
        return self._row_to_job(row) if row is not None else None

    def get_report(self, job_id: str) -> AnalysisReport | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT analyzer_id, analyzer_version, score, rubric_feedback, similarity, evidence "
                "FROM reports WHERE job_id = ?",
                (job_id,),
            ).fetchone()
        if row is None:
            return None
        return AnalysisReport(
            analyzer_id=row[0],
            analyzer_version=row[1],
            score=row[2],
            rubric_feedback=row[3],
            similarity=row[4],
            evidence=[Evidence(**item) for item in loads(row[5])],
        )

    # вспомогательное --------------------------------------------------------
    @staticmethod
    def _row_to_job(row: tuple) -> AnalysisJob:
        return AnalysisJob(
            job_id=row[0],
            submission_id=row[1],
            submission_hash=row[2],
            analyzer_id=row[3],
            config_hash=row[4],
            status=JobStatus(row[5]),
            attempt_no=row[6],
            created_at=row[7],
            started_at=row[8],
            finished_at=row[9],
            error=row[10],
        )

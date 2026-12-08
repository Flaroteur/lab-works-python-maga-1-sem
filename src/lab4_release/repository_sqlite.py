"""Репозиторий релиза на SQLite (этап Б, шаг 7.1).

Таблицы ``jobs``, ``attempts``, ``reports``, ``teacher_decisions`` в одном
файле ``.db``. ``idempotency_key`` — с уникальным ограничением; запись
канонического отчёта защищена флагом ``canonical_report_written`` и выполняется
атомарно в одной транзакции (при ошибке — rollback). Для одного job не более
одного канонического отчёта; два TeacherDecision на один report_id хранятся
как история (нет UNIQUE на report_id).

Каждое соединение открывается через ``contextlib.closing`` и гарантированно
закрывается; ``row_factory = sqlite3.Row``. Глобальных соединений нет.

Только стандартная библиотека (`sqlite3`, `json`, `dataclasses`, `contextlib`,
`pathlib`, `time`).
"""

from __future__ import annotations

import sqlite3
import time
from contextlib import closing
from dataclasses import asdict
from json import dumps, loads
from pathlib import Path

from lab1_intake.models import AnalysisReport, Evidence
from lab3_executor.errors import IdempotencyConflictError, NotFoundError
from lab3_executor.models import AnalysisJob, JobStatus
from lab4_release.models import JobAttempt, TeacherDecision
from lab4_release.repository import JobRepositoryExtended

_CREATE_TABLES = """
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
    idempotency_key TEXT UNIQUE,
    canonical_report_written INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS attempts (
    attempt_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    attempt_no INTEGER NOT NULL,
    status TEXT NOT NULL,
    started_at REAL,
    finished_at REAL,
    duration_ms INTEGER,
    error_code TEXT,
    analyzer_version TEXT,
    correlation_id TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reports (
    job_id TEXT PRIMARY KEY,
    report_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS teacher_decisions (
    decision_id TEXT PRIMARY KEY,
    report_id TEXT NOT NULL,
    teacher_id TEXT NOT NULL,
    outcome TEXT NOT NULL,
    rationale TEXT NOT NULL,
    created_at REAL NOT NULL
);
"""

_JOB_COLUMNS = (
    "job_id, submission_id, submission_hash, analyzer_id, config_hash, status, "
    "attempt_no, created_at, started_at, finished_at, error"
)


class SqliteReleaseRepository(JobRepositoryExtended):
    """SQLite-реализация расширенного репозитория задач релиза."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = str(db_path)
        with closing(self._connect()) as conn, conn:
            conn.executescript(_CREATE_TABLES)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # --- JobRepositoryExtended -------------------------------------------

    def add_attempt(self, attempt: JobAttempt) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """INSERT INTO attempts
                   (attempt_id, job_id, attempt_no, status, started_at,
                    finished_at, duration_ms, error_code, analyzer_version, correlation_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    attempt.attempt_id,
                    attempt.job_id,
                    attempt.attempt_no,
                    attempt.status.value,
                    attempt.started_at,
                    attempt.finished_at,
                    attempt.duration_ms,
                    attempt.error_code,
                    attempt.analyzer_version,
                    attempt.correlation_id,
                ),
            )

    def list_attempts(self) -> list[JobAttempt]:
        with closing(self._connect()) as conn, conn:
            rows = conn.execute("SELECT * FROM attempts ORDER BY attempt_id").fetchall()
        return [self._row_to_attempt(row) for row in rows]

    def update_attempt(self, attempt: JobAttempt) -> None:
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                """UPDATE attempts
                   SET job_id = ?, attempt_no = ?, status = ?, started_at = ?,
                       finished_at = ?, duration_ms = ?, error_code = ?,
                       analyzer_version = ?, correlation_id = ?
                   WHERE attempt_id = ?""",
                (
                    attempt.job_id,
                    attempt.attempt_no,
                    attempt.status.value,
                    attempt.started_at,
                    attempt.finished_at,
                    attempt.duration_ms,
                    attempt.error_code,
                    attempt.analyzer_version,
                    attempt.correlation_id,
                    attempt.attempt_id,
                ),
            )
            if cur.rowcount == 0:
                raise KeyError(f"попытка {attempt.attempt_id} не найдена")

    # --- расширенный контракт (шаг 7.1) ----------------------------------

    def add(self, job: AnalysisJob, idempotency_key: str | None = None) -> None:
        with closing(self._connect()) as conn, conn:
            if idempotency_key is not None:
                row = conn.execute(
                    "SELECT submission_hash, analyzer_id, config_hash FROM jobs "
                    "WHERE idempotency_key = ?",
                    (idempotency_key,),
                ).fetchone()
                if row is not None:
                    if (
                        row["submission_hash"],
                        row["analyzer_id"],
                        row["config_hash"],
                    ) == (job.submission_hash, job.analyzer_id, job.config_hash):
                        return  # уже существует с той же нагрузкой — идемпотентно
                    raise IdempotencyConflictError(
                        f"ключ идемпотентности {idempotency_key!r} уже используется с другой нагрузкой"
                    )
            conn.execute(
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

    def get(self, job_id: str) -> AnalysisJob | None:
        with closing(self._connect()) as conn, conn:
            row = conn.execute(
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
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                "UPDATE jobs SET status = ?, started_at = COALESCE(?, started_at), "
                "finished_at = COALESCE(?, finished_at), error = ? WHERE job_id = ?",
                (status.value, started_at, finished_at, error, job_id),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"задача {job_id} не найдена")

    def save_report(
        self, job_id: str, report: AnalysisReport, idempotency_key: str | None = None
    ) -> bool:
        """Сохранить канонический отчёт и перевести задачу в ``succeeded``.

        Вернуть ``False``, если отчёт уже записан
        (canonical_report_written == 1), не вставляя дубль. При любой ошибке
        внутри транзакции — rollback, состояние jobs не меняется.
        """
        with closing(self._connect()) as conn, conn:
            row = conn.execute(
                "SELECT canonical_report_written FROM jobs WHERE job_id = ?",
                (job_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"задача {job_id} не найдена")
            if row["canonical_report_written"] == 1:
                return False
            report_json = dumps(asdict(report), ensure_ascii=False)
            conn.execute(
                "INSERT INTO reports (job_id, report_json) VALUES (?, ?)",
                (job_id, report_json),
            )
            conn.execute(
                "UPDATE jobs SET status = ?, finished_at = ?, canonical_report_written = 1 "
                "WHERE job_id = ?",
                (JobStatus.succeeded.value, time.time(), job_id),
            )
            return True

    def list_all(self) -> list[AnalysisJob]:
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(
                f"SELECT {_JOB_COLUMNS} FROM jobs ORDER BY job_id"
            ).fetchall()
        return [self._row_to_job(row) for row in rows]

    def find_by_idempotency_key(self, key: str) -> AnalysisJob | None:
        with closing(self._connect()) as conn, conn:
            row = conn.execute(
                f"SELECT {_JOB_COLUMNS} FROM jobs WHERE idempotency_key = ?", (key,)
            ).fetchone()
        return self._row_to_job(row) if row is not None else None

    def get_report(self, job_id: str) -> AnalysisReport | None:
        with closing(self._connect()) as conn, conn:
            row = conn.execute(
                "SELECT report_json FROM reports WHERE job_id = ?", (job_id,)
            ).fetchone()
        if row is None:
            return None
        data = loads(row["report_json"])
        return AnalysisReport(
            analyzer_id=data["analyzer_id"],
            analyzer_version=data["analyzer_version"],
            score=data["score"],
            rubric_feedback=data["rubric_feedback"],
            similarity=data["similarity"],
            evidence=[Evidence(**item) for item in data["evidence"]],
        )

    def add_decision(self, decision: TeacherDecision) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """INSERT INTO teacher_decisions
                   (decision_id, report_id, teacher_id, outcome, rationale, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    decision.decision_id,
                    decision.report_id,
                    decision.teacher_id,
                    decision.outcome,
                    decision.rationale,
                    decision.created_at,
                ),
            )

    def list_decisions(self, report_id: str) -> list[TeacherDecision]:
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(
                "SELECT * FROM teacher_decisions WHERE report_id = ? "
                "ORDER BY created_at, decision_id",
                (report_id,),
            ).fetchall()
        return [
            TeacherDecision(
                decision_id=row["decision_id"],
                report_id=row["report_id"],
                teacher_id=row["teacher_id"],
                outcome=row["outcome"],
                rationale=row["rationale"],
                created_at=row["created_at"],
            )
            for row in rows
        ]

    # --- вспомогательное ---------------------------------------------------

    @staticmethod
    def _row_to_job(row: sqlite3.Row) -> AnalysisJob:
        return AnalysisJob(
            job_id=row["job_id"],
            submission_id=row["submission_id"],
            submission_hash=row["submission_hash"],
            analyzer_id=row["analyzer_id"],
            config_hash=row["config_hash"],
            status=JobStatus(row["status"]),
            attempt_no=row["attempt_no"],
            created_at=row["created_at"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            error=row["error"],
        )

    @staticmethod
    def _row_to_attempt(row: sqlite3.Row) -> JobAttempt:
        return JobAttempt(
            attempt_id=row["attempt_id"],
            job_id=row["job_id"],
            attempt_no=row["attempt_no"],
            status=JobStatus(row["status"]),
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            duration_ms=row["duration_ms"],
            error_code=row["error_code"],
            analyzer_version=row["analyzer_version"],
            correlation_id=row["correlation_id"],
        )

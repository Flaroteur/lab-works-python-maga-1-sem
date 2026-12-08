"""Фикстуры ЛР 1 и ЛР 2: обычные словари, без импортов из пакетов."""

import json
import threading

import pytest


def _base_record():
    return {
        "submission_id": "s1",
        "student_id": "student-1",
        "assignment_id": "lr1",
        "timestamp": "2026-01-15T10:00:00+03:00",
        "text": "alpha\n\nbeta",
        "code": "x = 1\n\nprint(x)",
        "ai_declaration": {"used": False, "description": None},
    }


@pytest.fixture
def valid_record():
    return _base_record()


@pytest.fixture
def make_record():
    def _make(**overrides):
        record = _base_record()
        record.update(overrides)
        return record

    return _make


@pytest.fixture
def assignment():
    return {
        "assignment_id": "lr1",
        "allowed_template": ["TODO: check", "pass"],
        "requirements": ["non-empty text", "template lines"],
    }


@pytest.fixture
def tmp_jsonl(tmp_path):
    path = tmp_path / "submissions.jsonl"
    path.write_text(json.dumps(_base_record(), ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _base_entry():
    return {
        "submission_id": "s1",
        "student_id": "student-1",
        "assignment_id": "lr2",
        "family_id": "f1",
        "text": "alpha\n\nbeta",
        "code": "x = 1\nprint(x)",
        "origin": "independent",
        "timestamp": "2026-01-15T10:00:00+03:00",
    }


@pytest.fixture
def valid_entry():
    return _base_entry()


@pytest.fixture
def make_entry():
    def _make(**overrides):
        entry = _base_entry()
        entry.update(overrides)
        return entry

    return _make


@pytest.fixture
def tmp_corpus_jsonl(tmp_path):
    path = tmp_path / "corpus.jsonl"
    path.write_text(json.dumps(_base_entry(), ensure_ascii=False) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def tmp_pairs_jsonl(tmp_path):
    path = tmp_path / "pairs.jsonl"
    path.write_text("{}", encoding="utf-8")
    return path


@pytest.fixture
def tuning_set():
    return [_base_entry()]


@pytest.fixture
def eval_set():
    return [_base_entry()]


# ==== Фикстуры ЛР 3 (каркас Фазы 2) ====================================

@pytest.fixture
def job_factory():
    """Фабрика синтетических AnalysisJob (импорт пакета отложён до вызова)."""

    def _make(**overrides):
        from lab3_executor.models import AnalysisJob, JobStatus

        data = {
            "job_id": "job-1",
            "submission_id": "sub-1",
            "submission_hash": "hash-a",
            "analyzer_id": "length",
            "config_hash": "cfg-1",
            "status": JobStatus.pending,
            "attempt_no": 0,
        }
        data.update(overrides)
        return AnalysisJob(**data)

    return _make


@pytest.fixture
def slow_adapter():
    """Тестовый адаптер, задерживающий analyse на событии (без случайного sleep)."""

    class _SlowAdapter:
        def __init__(self) -> None:
            self.started = threading.Event()
            self.release = threading.Event()
            self.calls = 0

        def analyze(self, submission, context):
            self.calls += 1
            self.started.set()
            self.release.wait()
            return None

    return _SlowAdapter()


@pytest.fixture
def temp_sqlite_db(tmp_path):
    """Путь к временному файлу SQLite (БД открывается при первом использовании)."""
    return tmp_path / "executor.db"


@pytest.fixture
def queue_limits():
    """Фабрика лимитов очереди: queue_limits(concurrency=3, queue=10) -> dict."""

    def _limits(concurrency: int = 3, queue: int = 10) -> dict:
        return {"concurrency": concurrency, "queue": queue}

    return _limits


# ==== Фикстуры ЛР 4 ====

@pytest.fixture
def transient_error():
    """Синтетическая transient-ошибка (импорт пакета отложён до вызова)."""

    def _make(code: str = "TRANSIENT", message: str = "temporary failure"):
        from lab4_release.errors import TransientError

        return TransientError(code, message)

    return _make


@pytest.fixture
def permanent_error():
    """Синтетическая permanent-ошибка (импорт пакета отложён до вызова)."""

    def _make(code: str = "PERMANENT", message: str = "invalid input"):
        from lab4_release.errors import PermanentError

        return PermanentError(code, message)

    return _make


@pytest.fixture
def retry_config():
    """Фабрика конфигурации повторов: retry_config(max_attempts=3) -> dict."""

    def _config(
        max_attempts: int = 3, backoff_base: float = 0.0, jitter_seed: int = 0
    ) -> dict:
        return {
            "max_attempts": max_attempts,
            "backoff_base": backoff_base,
            "jitter_seed": jitter_seed,
        }

    return _config


@pytest.fixture
def lab4_job_factory():
    """Фабрика будущих JobAttempt (импорт пакета отложён до вызова)."""

    def _make(**overrides):
        from lab4_release.models import JobAttempt
        from lab3_executor.models import JobStatus

        data = {
            "attempt_id": "attempt-1",
            "job_id": "job-1",
            "attempt_no": 1,
            "status": JobStatus.running,
            "started_at": 1705312800.0,
            "finished_at": None,
            "duration_ms": 0,
            "error_code": None,
            "analyzer_version": "0.4.0",
            "correlation_id": "corr-1",
        }
        data.update(overrides)
        return JobAttempt(**data)

    return _make


@pytest.fixture
def lab4_temp_db(tmp_path):
    """Путь к временному файлу SQLite для журнала ЛР 4."""
    return tmp_path / "release.db"


@pytest.fixture
def lab4_attempt_repo():
    """Минимальный in-memory репозиторий на списке: add_attempt, list_attempts, update_attempt."""

    def _factory():
        from lab4_release.models import JobAttempt

        class _Repo:
            def __init__(self) -> None:
                self._attempts: list[JobAttempt] = []

            def add_attempt(self, attempt: JobAttempt) -> None:
                self._attempts.append(attempt)

            def list_attempts(self) -> list[JobAttempt]:
                return list(self._attempts)

            def update_attempt(self, attempt: JobAttempt) -> None:
                for idx, existing in enumerate(self._attempts):
                    if existing.attempt_id == attempt.attempt_id:
                        self._attempts[idx] = attempt
                        return
                raise KeyError(f"попытка {attempt.attempt_id} не найдена")

        return _Repo()

    return _factory()


@pytest.fixture
def lab4_submission_factory():
    """Синтетическая Submission (импорт пакета отложён до вызова)."""

    def _make(**overrides):
        from datetime import datetime

        from lab1_intake.models import AiDeclaration, Submission

        data = {
            "submission_id": "sub-1",
            "student_id": "student-1",
            "assignment_id": "assign-1",
            "timestamp": datetime(2026, 1, 15, 10, 0, 0),
            "text": "print(1)",
            "code": "print(1)",
            "ai_declaration": AiDeclaration(used=False, description=None),
        }
        data.update(overrides)
        return Submission(**data)

    return _make


@pytest.fixture
def lab4_sqlite_repo(lab4_temp_db):
    """Репозиторий релиза на временном файле SQLite (шаг 7.1)."""
    from lab4_release.repository_sqlite import SqliteReleaseRepository

    return SqliteReleaseRepository(lab4_temp_db)

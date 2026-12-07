"""Абстрактный репозиторий задач исполнения (этап Б ЛР 3).

Только стандартная библиотека (`abc`, `typing`).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from lab1_intake.models import AnalysisReport

from .models import AnalysisJob, JobStatus


class JobRepository(ABC):
    """Интерфейс хранилища задач исполнения и их отчётов.

    Реализации: ``InMemoryJobRepository`` и ``SqliteJobRepository``.
    """

    @abstractmethod
    def add(self, job: AnalysisJob, idempotency_key: str | None = None) -> None:
        """Поставить задачу в репозиторий.

        ``idempotency_key`` — опциональный ключ идемпотентности; повтор с тем же
        ключом, но другой нагрузкой, означает конфликт.
        """
        ...

    @abstractmethod
    def get(self, job_id: str) -> AnalysisJob | None:
        """Вернуть задачу по ``job_id`` или ``None``."""
        ...

    @abstractmethod
    def update_status(
        self,
        job_id: str,
        status: JobStatus,
        started_at: float | None = None,
        finished_at: float | None = None,
        error: str | None = None,
    ) -> None:
        """Обновить статус задачи.

        Переданные ``started_at``/``finished_at``/``error`` записываются;
        ``None`` оставляет соответствующее поле без изменений.
        """
        ...

    @abstractmethod
    def save_report(self, job_id: str, report: AnalysisReport) -> None:
        """Сохранить отчёт анализатора и перевести задачу в ``succeeded``."""
        ...

    @abstractmethod
    def list_all(self) -> list[AnalysisJob]:
        """Вернуть все задачи."""
        ...

    @abstractmethod
    def find_by_idempotency_key(self, key: str) -> AnalysisJob | None:
        """Найти задачу по ключу идемпотентности или вернуть ``None``."""
        ...

    @abstractmethod
    def get_report(self, job_id: str) -> AnalysisReport | None:
        """Вернуть отчёт задачи по ``job_id`` или ``None``."""
        ...

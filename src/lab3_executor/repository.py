"""Абстрактный репозиторий задач (заглушка, логика — Фаза 3)."""

from abc import ABC, abstractmethod


class JobRepository(ABC):
    """Интерфейс репозитория задач исполнения."""

    @abstractmethod
    def add(self, job: object) -> None:
        ...

    @abstractmethod
    def get(self, job_id: str) -> object | None:
        ...

    @abstractmethod
    def update_status(self, job_id: str, status: object) -> None:
        ...

    @abstractmethod
    def save_report(self, job_id: str, report: object) -> None:
        ...

    @abstractmethod
    def list_all(self) -> list[object]:
        ...

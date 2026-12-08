"""Интерфейс расширенного репозитория заданий (Фаза 4, шаг 6.5).

JobRepositoryExtended задаёт контракт, необходимый для восстановления:
добавление попытки, список попыток и обновление попытки. Остальные методы
появятся на шаге 7.1.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from lab4_release.models import JobAttempt


class JobRepositoryExtended(ABC):
    @abstractmethod
    def add_attempt(self, attempt: JobAttempt) -> None:
        """Добавить новую запись попытки (история не перезаписывается)."""
        raise NotImplementedError

    @abstractmethod
    def list_attempts(self) -> list[JobAttempt]:
        """Вернуть копию всех попыток."""
        raise NotImplementedError

    @abstractmethod
    def update_attempt(self, attempt: JobAttempt) -> None:
        """Обновить существующую попытку по attempt_id."""
        raise NotImplementedError

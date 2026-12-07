"""Доменные ошибки исполнителя (заглушка, логика реализуется в Фазе 3)."""


class ExecutorError(Exception):
    """Базовая ошибка исполнителя с кодом и сообщением."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class QueueFullError(ExecutorError):
    """Очередь переполнена при постановке задания."""

    def __init__(self, message: str = "очередь переполнена") -> None:
        super().__init__("queue_full", message)


class TimeoutError(ExecutorError):
    """Задание превысило тайм-аут выполнения."""

    def __init__(self, message: str = "тайм-аут выполнения") -> None:
        super().__init__("timeout", message)


class CancelledError(ExecutorError):
    """Задание отменено пользователем."""

    def __init__(self, message: str = "отменено") -> None:
        super().__init__("cancelled", message)


class AdapterError(ExecutorError):
    """Ошибка адаптера анализатора."""

    def __init__(self, message: str = "ошибка адаптера") -> None:
        super().__init__("adapter_error", message)


class NotFoundError(ExecutorError):
    """Задание или отчёт не найдены."""

    def __init__(self, message: str = "не найдено") -> None:
        super().__init__("not_found", message)


class IdempotencyConflictError(ExecutorError):
    """Тот же ключ идемпотентности с другой нагрузкой."""

    def __init__(self, message: str = "конфликт идемпотентности") -> None:
        super().__init__("idempotency_conflict", message)

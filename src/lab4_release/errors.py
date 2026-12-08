"""Классификация ошибок: permanent, transient, recovery (Фаза 3, шаг 6.2, DG-6).

Все исключения хранят code и message; retryable определяет, нужно ли повторять
вызов автоматически (только transient ошибки повторяются).
"""


class PermanentError(Exception):
    """Неповторяемая ошибка (неверная схема, недопустимый код, невалидный JSON)."""

    retryable = False

    def __init__(self, code: str = "PERMANENT", message: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class TransientError(Exception):
    """Повторяемая ошибка (временная недоступность зависимости, сетевой тайм-аут)."""

    retryable = True

    def __init__(self, code: str = "TRANSIENT", message: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class RecoveryError(Exception):
    """Ошибка восстановления, не повторяется автоматически."""

    retryable = False

    def __init__(self, code: str = "RECOVERY", message: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message

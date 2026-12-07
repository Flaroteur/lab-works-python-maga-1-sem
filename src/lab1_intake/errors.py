"""Доменные ошибки приёма сдач."""


class IntakeError(Exception):
    code: str = "intake_error"

    def __init__(self, message: str, field: str | None = None) -> None:
        self.field = field
        self.message = message
        super().__init__(message)

    def __str__(self) -> str:
        return f"{self.code}@{self.field}: {self.message}"


class FormatError(IntakeError):
    code = "format_error"

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message, field)


class SchemaError(IntakeError):
    code = "schema_error"

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message, field)


class ConflictError(IntakeError):
    code = "id_conflict"

    def __init__(self, message: str) -> None:
        super().__init__(message, "submission_id")
class AnalyzerError(IntakeError):
    code = "analyzer_error"

    def __init__(self, analyzer_id: str, message: str) -> None:
        self.analyzer_id = analyzer_id
        super().__init__(message, field=analyzer_id)

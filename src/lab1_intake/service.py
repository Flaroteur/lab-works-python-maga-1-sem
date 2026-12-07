"""Сервис приёма: разбор, валидация и сохранение сдач."""

from dataclasses import dataclass
from typing import Any, Iterable, Literal

from .errors import ConflictError, IntakeError
from .models import Submission
from .parsing import parse_line
from .repository import InMemoryRepository
from .validation import validate_record


@dataclass(frozen=True)
class AcceptResult:
    status: Literal["accepted", "duplicate", "conflict", "error"]
    submission: Submission | None
    error: IntakeError | None


@dataclass(frozen=True)
class ImportReport:
    accepted: list[str]
    duplicate: list[str]
    errors: list[dict[str, Any]]


class IntakeService:
    def __init__(self, repo: InMemoryRepository) -> None:
        self.repo = repo

    def _accept_submission(self, submission: Submission) -> AcceptResult:
        result = self.repo.add(submission)
        if result.status == "conflict":
            return AcceptResult(
                status="conflict",
                submission=result.submission,
                error=ConflictError("same submission_id with different content"),
            )
        return AcceptResult(status=result.status, submission=result.submission, error=None)

    def accept_line(self, line: str, line_no: int) -> AcceptResult:
        try:
            record = parse_line(line, line_no)
            submission = validate_record(record)
        except IntakeError as exc:
            return AcceptResult(status="error", submission=None, error=exc)
        return self._accept_submission(submission)

    def accept_record(self, record: dict[str, Any]) -> AcceptResult:
        try:
            submission = validate_record(record)
        except IntakeError as exc:
            return AcceptResult(status="error", submission=None, error=exc)
        return self._accept_submission(submission)

    def accept_lines(self, lines: Iterable[str]) -> ImportReport:
        accepted: list[str] = []
        duplicate: list[str] = []
        errors: list[dict[str, Any]] = []
        for line_no, line in enumerate(lines, 1):
            result = self.accept_line(line, line_no)
            if result.status == "accepted" and result.submission is not None:
                accepted.append(result.submission.submission_id)
            elif result.status == "duplicate" and result.submission is not None:
                duplicate.append(result.submission.submission_id)
            elif result.error is not None:
                errors.append(
                    {
                        "line": line_no,
                        "code": result.error.code,
                        "field": result.error.field,
                        "message": result.error.message,
                    }
                )
        return ImportReport(accepted=accepted, duplicate=duplicate, errors=errors)

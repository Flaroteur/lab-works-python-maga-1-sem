"""In-memory репозиторий сдач с разрешением дубликатов и конфликтов."""

from dataclasses import dataclass
from typing import Literal

from .hashing import hash_submission
from .models import Submission


@dataclass(frozen=True)
class AddResult:
    status: Literal["accepted", "duplicate", "conflict"]
    submission: Submission


class InMemoryRepository:
    def __init__(self) -> None:
        self._items: dict[str, tuple[str, Submission]] = {}

    def get(self, submission_id: str) -> Submission | None:
        item = self._items.get(submission_id)
        return None if item is None else item[1]

    def count(self) -> int:
        return len(self._items)

    def add(self, submission: Submission) -> AddResult:
        digest = hash_submission(submission)
        existing = self._items.get(submission.submission_id)
        if existing is None:
            self._items[submission.submission_id] = (digest, submission)
            return AddResult(status="accepted", submission=submission)
        stored_digest, stored_submission = existing
        if stored_digest == digest:
            return AddResult(status="duplicate", submission=stored_submission)
        return AddResult(status="conflict", submission=stored_submission)

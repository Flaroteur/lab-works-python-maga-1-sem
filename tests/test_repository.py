"""Тесты in-memory репозитория сдач."""

from lab1_intake.hashing import hash_submission
from lab1_intake.models import Submission
from lab1_intake.repository import InMemoryRepository
from lab1_intake.validation import validate_record


def test_accepted(valid_record: dict) -> None:
    repo = InMemoryRepository()
    submission = validate_record(valid_record)
    result = repo.add(submission)
    assert result.status == "accepted"
    assert result.submission == submission
    assert repo.count() == 1


def test_duplicate(valid_record: dict) -> None:
    repo = InMemoryRepository()
    first = validate_record(valid_record)
    repo.add(first)
    second = validate_record(valid_record)
    result = repo.add(second)
    assert result.status == "duplicate"
    assert result.submission == first
    assert repo.count() == 1


def test_conflict(valid_record: dict) -> None:
    repo = InMemoryRepository()
    first = validate_record(valid_record)
    repo.add(first)
    changed = dict(valid_record)
    changed["code"] = "x = 2"
    second = validate_record(changed)
    result = repo.add(second)
    assert result.status == "conflict"
    assert repo.count() == 1
    assert repo.get(first.submission_id) == first


def test_same_hash_different_timestamp(valid_record: dict) -> None:
    later = dict(valid_record)
    later["timestamp"] = "2026-02-20T12:00:00+03:00"
    first = validate_record(valid_record)
    second = validate_record(later)
    assert hash_submission(first) == hash_submission(second)


def test_different_hash_changed_code(valid_record: dict) -> None:
    changed = dict(valid_record)
    changed["code"] = "x = 2"
    first = validate_record(valid_record)
    second = validate_record(changed)
    assert hash_submission(first) != hash_submission(second)

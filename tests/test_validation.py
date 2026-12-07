"""Тесты единственной точки валидации."""

from copy import deepcopy
from dataclasses import FrozenInstanceError
from datetime import datetime

import pytest

from lab1_intake.errors import SchemaError
from lab1_intake.models import Submission
from lab1_intake.validation import validate_record


def test_valid_record(valid_record: dict) -> None:
    submission = validate_record(valid_record)
    assert isinstance(submission, Submission)
    assert isinstance(submission.timestamp, datetime)
    assert submission.timestamp.tzinfo is not None
    assert submission.text == valid_record["text"]
    assert submission.code == valid_record["code"]
    assert submission.ai_declaration.used is False
    with pytest.raises(FrozenInstanceError):
        submission.text = "x"


def test_wrong_types(valid_record: dict) -> None:
    record = deepcopy(valid_record)
    record["student_id"] = 123
    with pytest.raises(SchemaError) as exc:
        validate_record(record)
    assert exc.value.code == "schema_error"
    assert exc.value.field == "student_id"


def test_empty_student(valid_record: dict) -> None:
    record = deepcopy(valid_record)
    record["student_id"] = "   "
    with pytest.raises(SchemaError) as exc:
        validate_record(record)
    assert exc.value.field == "student_id"


def test_unknown_field(valid_record: dict) -> None:
    record = deepcopy(valid_record)
    record["surprise"] = "x"
    with pytest.raises(SchemaError) as exc:
        validate_record(record)
    assert exc.value.field == "surprise"


def test_naive_timestamp(valid_record: dict) -> None:
    record = deepcopy(valid_record)
    record["timestamp"] = "2026-01-15T10:00:00"
    with pytest.raises(SchemaError) as exc:
        validate_record(record)
    assert exc.value.field == "timestamp"


def test_invalid_timestamp(valid_record: dict) -> None:
    record = deepcopy(valid_record)
    record["timestamp"] = "not-a-date"
    with pytest.raises(SchemaError) as exc:
        validate_record(record)
    assert exc.value.field == "timestamp"


def test_empty_ai_description(valid_record: dict) -> None:
    record = deepcopy(valid_record)
    record["ai_declaration"] = {"used": True, "description": "   "}
    with pytest.raises(SchemaError) as exc:
        validate_record(record)
    assert exc.value.field == "ai_declaration.description"


def test_input_unchanged(valid_record: dict) -> None:
    before = deepcopy(valid_record)
    validate_record(valid_record)
    assert valid_record == before


def test_missing_required_field(valid_record: dict) -> None:
    record = deepcopy(valid_record)
    del record["student_id"]
    with pytest.raises(SchemaError) as exc:
        validate_record(record)
    assert exc.value.field == "student_id"

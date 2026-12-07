"""Тесты разбора JSON-строки."""

import json

import pytest

from lab1_intake.errors import FormatError
from lab1_intake.parsing import parse_line


def test_valid_line(valid_record: dict) -> None:
    line = json.dumps(valid_record, ensure_ascii=False)
    parsed = parse_line(line, 1)
    assert isinstance(parsed, dict)
    assert parsed["submission_id"] == valid_record["submission_id"]


def test_bad_json() -> None:
    with pytest.raises(FormatError) as exc_info:
        parse_line("{bad", 2)
    assert "line 2" in exc_info.value.message
    assert exc_info.value.field is None

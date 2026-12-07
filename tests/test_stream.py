"""Тесты ленивого итератора JSONL (шаг 6.1 плана ЛР 2).

Проверяют, что итератор читает файл построчно, не прерывается на ошибочных
строках и накапливает ошибки в ``stream.errors``.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest

from lab1_intake.models import Submission
from lab2_similarity.stream import JsonlStream


def _record(submission_id: str = "s1") -> dict:
    return {
        "submission_id": submission_id,
        "student_id": "student-1",
        "assignment_id": "lr2",
        "timestamp": "2026-01-15T10:00:00+03:00",
        "text": "alpha\n\nbeta",
        "code": "x = 1\nprint(x)",
        "ai_declaration": {"used": False, "description": None},
    }


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )


def test_lazy_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Итератор читает файл построчно, не загружая его целиком за один вызов."""
    path = tmp_path / "lazy.jsonl"
    records = [_record(submission_id=f"s{i}") for i in range(10)]
    _write_jsonl(path, records)

    data = path.read_text(encoding="utf-8")
    handle = mock.mock_open(read_data=data).return_value
    monkeypatch.chdir(tmp_path)
    with mock.patch("builtins.open", return_value=handle):
        stream = JsonlStream(path.name)
        iterator = iter(stream)
        first = next(iterator)

    assert first.submission_id == "s0"
    assert isinstance(first, Submission)
    # прочитана только первая строка — файл не загружен в память целиком
    assert handle.readline.call_count == 1


def test_bad_line_continues(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Битая JSON-строка и строка с ошибкой схемы не ломают итератор."""
    path = tmp_path / "mixed.jsonl"
    good = _record(submission_id="s3")
    lines = [
        "{bad json",                                                  # FormatError
        json.dumps({**_record(), "student_id": ""}),                  # SchemaError
        json.dumps(good, ensure_ascii=False),
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    monkeypatch.chdir(tmp_path)
    stream = JsonlStream(path.name)
    submissions = list(stream)

    assert len(submissions) == 1
    assert submissions[0].submission_id == "s3"
    assert isinstance(submissions[0], Submission)
    assert len(stream.errors) == 2
    assert stream.errors[0]["line"] == 1
    assert stream.errors[0]["code"] == "format_error"
    assert stream.errors[1]["line"] == 2
    assert stream.errors[1]["code"] == "schema_error"

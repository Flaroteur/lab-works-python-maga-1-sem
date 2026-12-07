"""Тесты освобождения ресурса JsonlSource (шаг 7.9 плана ЛР 1).

Проверяют, что файловый дескриптор закрывается при нормальном выходе,
операторе break и исключении внутри ``with``.
"""

import itertools
import json
from pathlib import Path

import pytest

from lab1_intake.sources import JsonlSource


@pytest.fixture
def path(tmp_path: Path) -> Path:
    """Валидный JSONL-файл с одной сдачей (все поля Submission)."""
    record = {
        "submission_id": "s1",
        "student_id": "student-1",
        "assignment_id": "lr1",
        "timestamp": "2026-01-15T10:00:00+03:00",
        "text": "alpha\n\nbeta",
        "code": "x = 1\n\nprint(x)",
        "ai_declaration": {"used": False, "description": None},
    }
    file_path = tmp_path / "submissions.jsonl"
    file_path.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    return file_path


def test_close_on_normal_exit(path: Path) -> None:
    with JsonlSource(path) as src:
        handle = src._file
        list(itertools.islice(src.iter_submissions(), 1))
    assert handle.closed is True


def test_close_on_break(path: Path) -> None:
    with JsonlSource(path) as src:
        handle = src._file
        for _ in src.iter_submissions():
            break
    assert handle.closed is True


def test_close_on_exception(path: Path) -> None:
    with pytest.raises(RuntimeError):
        with JsonlSource(path) as src:
            handle = src._file
            raise RuntimeError("источник закрыт при исключении")
    assert handle.closed is True

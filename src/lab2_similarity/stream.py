"""Ленивый итератор JSONL для этапа Б: чтение -> валидация -> Submission."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

from lab1_intake.errors import FormatError, SchemaError
from lab1_intake.models import Submission
from lab1_intake.parsing import parse_line
from lab1_intake.validation import validate_record


class JsonlStream:
    """Читает JSONL построчно, не загружая весь файл в память.

    Каждая строка разбирается через :func:`lab1_intake.parsing.parse_line` и
    валидируется через :func:`lab1_intake.validation.validate_record` (ЛР 1).
    Ошибка строки собирается в ``self.errors`` и не прерывает итерацию.
    """

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        if ".." in self._path.parts or self._path.is_absolute():
            raise ValueError(f"недопустимый путь к JSONL-файлу: {path!r}")
        self.errors: list[dict[str, Any]] = []

    def __iter__(self) -> Iterator[Submission]:
        self.errors = []
        with open(self._path, encoding="utf-8") as file:
            line_no = 0
            while True:
                line = file.readline()
                if not line:
                    break
                line_no += 1
                try:
                    record = parse_line(line, line_no)
                except FormatError as exc:
                    self.errors.append(
                        {
                            "line": line_no,
                            "code": exc.code,
                            "field": exc.field,
                            "message": exc.message,
                        }
                    )
                    continue
                try:
                    submission = validate_record(record)
                except SchemaError as exc:
                    self.errors.append(
                        {
                            "line": line_no,
                            "code": exc.code,
                            "field": exc.field,
                            "message": exc.message,
                        }
                    )
                    continue
                yield submission

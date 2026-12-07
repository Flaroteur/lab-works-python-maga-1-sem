"""Источники сдач для этапа Б: InMemorySource и JsonlSource."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Iterator, Protocol, TYPE_CHECKING

if TYPE_CHECKING:
    from .models import Submission, AnalysisContext

from .errors import FormatError, SchemaError
from .parsing import parse_line
from .validation import validate_record


class SourceProtocol(Protocol):
    def iter_submissions(self) -> Iterator[Submission]: ...

    @property
    def errors(self) -> list[dict[str, Any]]: ...


class InMemorySource:
    def __init__(self, items: Iterable[Submission]) -> None:
        self._items = list(items)
        self._errors: list[dict[str, Any]] = []

    def __enter__(self) -> InMemorySource:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def iter_submissions(self) -> Iterator[Submission]:
        yield from self._items

    @property
    def errors(self) -> list[dict[str, Any]]:
        return self._errors


class JsonlSource:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._file = None
        self._errors: list[dict[str, Any]] = []

    def __enter__(self) -> JsonlSource:
        self._file = open(self._path, encoding="utf-8")
        self._errors = []
        return self

    def __exit__(self, *exc: object) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def iter_submissions(self) -> Iterator[Submission]:
        if self._file is None:
            raise RuntimeError("используйте JsonlSource с 'with'")
        for line_no, line in enumerate(self._file, 1):
            try:
                record = parse_line(line, line_no)
            except FormatError as exc:
                self._errors.append(
                    {"line": line_no, "code": exc.code, "field": exc.field, "message": exc.message}
                )
                continue
            try:
                submission = validate_record(record)
            except SchemaError as exc:
                self._errors.append(
                    {"line": line_no, "code": exc.code, "field": exc.field, "message": exc.message}
                )
                continue
            yield submission

    @property
    def errors(self) -> list[dict[str, Any]]:
        return self._errors

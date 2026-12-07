"""Разбор одной строки JSONL без изменения входной строки."""

import json
from typing import Any

from .errors import FormatError


def parse_line(line: str, line_no: int) -> dict[str, Any]:
    try:
        return json.loads(line)
    except json.JSONDecodeError as exc:
        raise FormatError(message=f"line {line_no}: {exc}") from exc

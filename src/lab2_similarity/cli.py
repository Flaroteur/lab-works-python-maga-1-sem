"""CLI этапа Б: сравнение всего учебного корпуса, JSON-отчёт."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from datetime import datetime
from typing import Any

from .comparison import compare_corpus
from .models import CorpusEntry, PairComparison


def _parse_timestamp(value: Any) -> datetime:
    if not isinstance(value, str):
        raise ValueError("timestamp must be a string")
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("timestamp must include a UTC offset")
    return dt


def _iter_entries(path: str) -> tuple[list[CorpusEntry], list[dict[str, Any]]]:
    """Лениво читает JSONL построчно (без загрузки файла целиком).

    Каждая валидная строка превращается в ``CorpusEntry``. Ошибки разбора
    строки (невалидный JSON или отсутствующее поле) собираются в ``errors``
    и не прерывают чтение остального файла.
    """
    entries: list[CorpusEntry] = []
    errors: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as file:
        line_no = 0
        for line in file:
            line_no += 1
            if line in ("\n", "\r\n", ""):
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(
                    {"line": line_no, "code": "format_error", "message": str(exc)}
                )
                continue
            try:
                entries.append(
                    CorpusEntry(
                        submission_id=str(record["submission_id"]),
                        student_id=str(record["student_id"]),
                        assignment_id=str(record["assignment_id"]),
                        family_id=str(record.get("family_id", "")),
                        text=str(record["text"]),
                        code=str(record["code"]),
                        origin=str(record.get("origin", "")),
                        timestamp=_parse_timestamp(record.get("timestamp")),
                    )
                )
            except (KeyError, TypeError, ValueError) as exc:
                errors.append(
                    {"line": line_no, "code": "schema_error", "message": str(exc)}
                )
    return entries, errors


def _pair_to_dict(pair: PairComparison) -> dict[str, Any]:
    return {
        "submission_id_a": pair.submission_id_a,
        "submission_id_b": pair.submission_id_b,
        "score": pair.score,
        "similarity": pair.score,
        "method": pair.method,
        "evidence": [asdict(evidence) for evidence in pair.evidence],
        "template_info": pair.template_info,
    }


def main(argv: list[str] | None = None) -> int:
    """Сравнить сдачи корпуса и напечатать JSON-отчёт в stdout.

    ``argv`` — аргументы командной строки без имени программы. Ожидается один
    аргумент: путь к ``corpus.jsonl``. Возвращает 0 при успехе, 1 при ошибке.
    Все ошибки выводятся как JSON, без traceback.
    """
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) != 1:
        report = {"error": "usage: python -m lab2_similarity.cli <путь_к_corpus.jsonl>"}
        print(json.dumps(report, ensure_ascii=False))
        return 1

    path = argv[0]
    try:
        entries, read_errors = _iter_entries(path)
    except FileNotFoundError:
        report = {"error": f"файл не найден: {path}"}
        print(json.dumps(report, ensure_ascii=False))
        return 1
    except OSError as exc:
        report = {"error": f"ошибка чтения файла {path}: {exc}"}
        print(json.dumps(report, ensure_ascii=False))
        return 1

    by_assignment: dict[str, list[CorpusEntry]] = {}
    for entry in entries:
        by_assignment.setdefault(entry.assignment_id, []).append(entry)

    assignments: dict[str, list[dict[str, Any]]] = {}
    for assignment_id, group in by_assignment.items():
        assignments[assignment_id] = [
            _pair_to_dict(pair) for pair in compare_corpus(group, method="token")
        ]

    report = {
        "method": "token",
        "assignments": assignments,
        "errors": read_errors,
    }
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

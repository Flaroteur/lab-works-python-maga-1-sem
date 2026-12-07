"""Край системы: чтение JSONL-файла и печать JSON-отчёта."""

import argparse
import json
from dataclasses import asdict
from typing import Sequence

from .repository import InMemoryRepository
from .service import IntakeService


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Импорт сдач из JSONL")
    parser.add_argument("path", help="путь к JSONL-файлу")
    args = parser.parse_args(argv)

    service = IntakeService(InMemoryRepository())
    with open(args.path, encoding="utf-8") as file:
        report = service.accept_lines(file)

    print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

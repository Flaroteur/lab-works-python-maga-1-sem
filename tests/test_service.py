"""Тесты сервиса приёма."""

import json
from typing import Callable

from lab1_intake.models import Submission
from lab1_intake.repository import InMemoryRepository
from lab1_intake.service import AcceptResult, ImportReport, IntakeService


def test_valid_accept(valid_record: dict) -> None:
    service = IntakeService(InMemoryRepository())
    result = service.accept_line(json.dumps(valid_record, ensure_ascii=False), 1)
    assert isinstance(result, AcceptResult)
    assert result.status == "accepted"
    assert isinstance(result.submission, Submission)
    assert service.repo.count() == 1


def test_duplicate(valid_record: dict) -> None:
    service = IntakeService(InMemoryRepository())
    line = json.dumps(valid_record, ensure_ascii=False)
    service.accept_line(line, 1)
    result = service.accept_line(line, 2)
    assert result.status == "duplicate"
    assert service.repo.count() == 1


def test_conflict(valid_record: dict) -> None:
    service = IntakeService(InMemoryRepository())
    line = json.dumps(valid_record, ensure_ascii=False)
    service.accept_line(line, 1)
    changed = dict(valid_record)
    changed["code"] = "x = 2"
    result = service.accept_line(json.dumps(changed, ensure_ascii=False), 2)
    assert result.status == "conflict"
    assert service.repo.count() == 1
    assert service.repo.get(valid_record["submission_id"]) == result.submission


def test_bad_line_continues(make_record: Callable[..., dict], valid_record: dict) -> None:
    service = IntakeService(InMemoryRepository())
    third = make_record(submission_id="s3")
    lines = [
        "{bad",
        json.dumps(valid_record, ensure_ascii=False),
        json.dumps(third, ensure_ascii=False),
    ]
    report = service.accept_lines(lines)
    assert isinstance(report, ImportReport)
    assert any(e["line"] == 1 and e["code"] == "format_error" for e in report.errors)
    assert third["submission_id"] in report.accepted

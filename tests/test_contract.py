"""Контрактные тесты этапа Б: IntakeService.analyze по источникам и анализаторам."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from lab1_intake.models import AnalysisContext, Assignment, Evidence, Submission
from lab1_intake.repository import InMemoryRepository
from lab1_intake.service import IntakeService
from lab1_intake.sources import InMemorySource, JsonlSource
from lab1_intake.validation import validate_record


@pytest.fixture
def submission(valid_record: dict[str, Any]) -> Submission:
    return validate_record(valid_record)


@pytest.fixture
def assignment_obj(assignment: dict[str, Any]) -> Assignment:
    return Assignment(
        assignment_id=assignment["assignment_id"],
        allowed_template=tuple(assignment["allowed_template"]),
        requirements=tuple(assignment.get("requirements", ())),
    )


@pytest.fixture
def service() -> IntakeService:
    return IntakeService(InMemoryRepository())


@pytest.fixture
def source(
    source_kind: str, submission: Submission, tmp_path: Path
) -> InMemorySource | JsonlSource:
    if source_kind == "in_memory":
        return InMemorySource([submission])
    if source_kind == "jsonl":
        record = {
            "submission_id": submission.submission_id,
            "student_id": submission.student_id,
            "assignment_id": submission.assignment_id,
            "timestamp": submission.timestamp.isoformat(),
            "text": submission.text,
            "code": submission.code,
            "ai_declaration": {
                "used": submission.ai_declaration.used,
                "description": submission.ai_declaration.description,
            },
        }
        path = tmp_path / "submission.jsonl"
        path.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
        return JsonlSource(path)
    pytest.fail(f"неизвестный source_kind: {source_kind!r}")


@pytest.mark.parametrize("analyzer_id", ["length", "template"])
@pytest.mark.parametrize("source_kind", ["in_memory", "jsonl"])
def test_contract_analyze(
    analyzer_id: str,
    source_kind: str,
    submission: Submission,
    assignment_obj: Assignment,
    service: IntakeService,
    source: InMemorySource | JsonlSource,
) -> None:
    # В этом наборе параметров контракт применим ко всем комбинациям,
    # поэтому явного pytest.skip не требуется.
    context = AnalysisContext(assignment=assignment_obj, source=source)
    before = copy.deepcopy(submission)
    results = service.analyze([submission], context, analyzer_id)

    assert len(results) == 1
    result = results[0]
    assert result.error is None
    report = result.report
    assert report is not None
    assert report.analyzer_id == analyzer_id
    assert isinstance(report.analyzer_version, str) and report.analyzer_version
    assert report.score is None or isinstance(report.score, float)
    assert report.similarity is None or isinstance(report.similarity, float)
    assert isinstance(report.evidence, list)
    for ev in report.evidence:
        assert isinstance(ev, Evidence)
        lines = submission.text.splitlines() if ev.field == "text" else submission.code.splitlines()
        assert 1 <= ev.start <= ev.end <= len(lines)
    assert submission == before

"""Тесты этапа Б: анализаторы и IntakeService.analyze."""
import pytest
from copy import deepcopy

from lab1_intake.analyzers.length import LengthAnalyzer
from lab1_intake.analyzers.template import TemplateAnalyzer
from lab1_intake.errors import AnalyzerError
from lab1_intake.models import AnalysisContext, Assignment, Submission
from lab1_intake.repository import InMemoryRepository
from lab1_intake.registry import create, register
from lab1_intake.service import AnalyzeResult, IntakeService
from lab1_intake.sources import InMemorySource


def _make_submission(record: dict) -> Submission:
    return Submission(**record)


def _make_context(assignment: dict) -> AnalysisContext:
    return AnalysisContext(
        assignment=Assignment(**assignment),
        source=InMemorySource(()),
    )


class StubAnalyzer:
    analyzer_id = "stub"
    analyzer_version = "1.0.0"

    def analyze(self, submission: Submission, context: AnalysisContext):
        from lab1_intake.models import AnalysisReport

        return AnalysisReport(
            analyzer_id=self.analyzer_id,
            analyzer_version=self.analyzer_version,
            score=0.5,
            rubric_feedback="stub feedback",
            similarity=0.5,
            evidence=[],
        )


class BrokenAnalyzer:
    analyzer_id = "broken"
    analyzer_version = "1.0.0"

    def analyze(self, submission: Submission, context: AnalysisContext):
        raise AnalyzerError(analyzer_id="broken", message="analyzer boom")


def test_length_analyzer_report(valid_record: dict, assignment: dict) -> None:
    submission = _make_submission(valid_record)
    report = LengthAnalyzer().analyze(submission, _make_context(assignment))
    assert report.analyzer_id == "length"
    assert report.analyzer_version == "1.0.0"
    assert report.score is None
    assert report.similarity is None
    assert "непустых строк текста" in report.rubric_feedback
    assert "непустых строк кода" in report.rubric_feedback
    evidence = [(e.field, e.start, e.end) for e in report.evidence]
    assert ("text", 1, 1) in evidence
    assert ("text", 3, 3) in evidence
    assert ("code", 1, 1) in evidence
    assert ("code", 3, 3) in evidence


def test_template_analyzer_full_match(make_record, assignment: dict) -> None:
    submission = _make_submission(make_record(text="TODO: check\npass", code=""))
    report = TemplateAnalyzer().analyze(submission, _make_context(assignment))
    assert report.analyzer_id == "template"
    assert report.analyzer_version == "1.0.0"
    assert report.similarity == 1.0
    assert report.score == 1.0
    assert "совпадение разрешено" in report.rubric_feedback
    evidence = [(e.field, e.start, e.end) for e in report.evidence]
    assert len(evidence) == 2
    assert sorted(start for _, start, _ in evidence) == [1, 2]


def test_template_analyzer_partial(make_record, assignment: dict) -> None:
    submission = _make_submission(make_record(text="TODO: check\nother", code=""))
    report = TemplateAnalyzer().analyze(submission, _make_context(assignment))
    assert report.similarity == 0.5
    assert report.score == 0.5
    assert len(report.evidence) == 1


def test_template_analyzer_empty_template(valid_record: dict) -> None:
    submission = _make_submission(valid_record)
    context = AnalysisContext(
        assignment=Assignment(assignment_id="lr1", allowed_template=()),
        source=InMemorySource(()),
    )
    report = TemplateAnalyzer().analyze(submission, context)
    assert report.similarity == 0.0
    assert report.score == 0.0
    assert report.evidence == []


def test_service_analyze_third_analyzer_via_register(
    valid_record: dict, assignment: dict
) -> None:
    register("stub", StubAnalyzer)
    submission = _make_submission(valid_record)
    service = IntakeService(InMemoryRepository())
    context = _make_context(assignment)
    results = service.analyze([submission], context, "stub")
    assert len(results) == 1
    result = results[0]
    assert isinstance(result, AnalyzeResult)
    assert result.error is None
    assert result.report is not None
    assert result.report.analyzer_id == "stub"


def test_service_analyzer_error_does_not_drop_loop(
    valid_record: dict, assignment: dict
) -> None:
    register("broken", BrokenAnalyzer)
    s1 = _make_submission(valid_record)
    s2 = _make_submission(valid_record)
    service = IntakeService(InMemoryRepository())
    context = _make_context(assignment)
    results = service.analyze([s1, s2], context, "broken")
    assert len(results) == 2
    for result in results:
        assert result.report is None
        assert result.error is not None
        assert result.error.code == "analyzer_error"


def test_create_unknown_analyzer() -> None:
    with pytest.raises(AnalyzerError) as exc:
        create("nonexistent")
    assert exc.value.code == "analyzer_error"


def test_submission_not_mutated_by_analyze(
    valid_record: dict, assignment: dict
) -> None:
    submission = _make_submission(valid_record)
    before = deepcopy(submission)
    service = IntakeService(InMemoryRepository())
    context = _make_context(assignment)
    service.analyze([submission], context, "length")
    assert submission == before

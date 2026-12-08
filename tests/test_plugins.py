"""Тесты плагинов ЛР 4 (шаг 6.7, DG-10).

Только стандартная библиотека + pytest. Данные — синтетические.
"""

from __future__ import annotations

import inspect
from datetime import datetime
from types import SimpleNamespace

import pytest

from lab1_intake.models import (
    AiDeclaration,
    AnalysisContext,
    AnalysisReport,
    Assignment,
    Submission,
)
from lab4_release.errors import PermanentError, TransientError
from lab4_release.models import TeacherDecision
from lab4_release.plugins import FailingPlugin, PluginProtocol, analyze_all


def _make_submission(submission_id: str) -> Submission:
    return Submission(
        submission_id=submission_id,
        student_id="student-1",
        assignment_id="assign-1",
        timestamp=datetime(2026, 1, 15, 10, 0, 0),
        text="print(1)",
        code="print(1)",
        ai_declaration=AiDeclaration(used=False, description=None),
    )


def _make_context() -> AnalysisContext:
    return AnalysisContext(
        assignment=Assignment(assignment_id="assign-1", allowed_template=()),
        source=SimpleNamespace(iter_submissions=lambda: iter(()), errors=[]),
    )


def test_failing_plugin_isolated(
    lab4_submission_factory,
    permanent_error,
    transient_error,
):
    """Плагин падает на одной сдаче (PermanentError) и на другой (TransientError);
    третья успешна → analyze_all возвращает 1 отчёт и 2 ошибки, исключение наружу не уходит."""
    s1 = lab4_submission_factory(submission_id="sub-1")
    s2 = lab4_submission_factory(submission_id="sub-2")
    s3 = lab4_submission_factory(submission_id="sub-3")

    plugin = FailingPlugin(
        fail_on=frozenset({"sub-1", "sub-2"}),
        error=permanent_error(code="PERM", message="permanent"),
        error_factory=lambda sid: (
            permanent_error(code="PERM", message="permanent")
            if sid == "sub-1"
            else transient_error(code="TRANSIENT", message="недоступная зависимость")
        ),
    )
    context = _make_context()

    reports, errors = analyze_all([s1, s2, s3], context, plugin)

    assert len(reports) == 1
    assert isinstance(reports[0], AnalysisReport)
    assert reports[0].analyzer_id == "failing"
    assert reports[0].score == 0.0
    assert len(errors) == 2
    assert isinstance(errors[0], PermanentError)
    assert isinstance(errors[1], TransientError)


def test_protocol_shape(lab4_submission_factory, permanent_error):
    """FailingPlugin удовлетворяет PluginProtocol: analyze вызывается с валидными аргументами."""
    plugin = FailingPlugin(
        fail_on=frozenset(),
        error=permanent_error(code="PERM", message="permanent"),
    )
    assert isinstance(plugin, PluginProtocol)

    submission = lab4_submission_factory(submission_id="sub-1")
    context = _make_context()
    report = plugin.analyze(submission, context)
    assert isinstance(report, AnalysisReport)


def test_analyzer_no_teacher_decision(lab4_submission_factory):
    """Анализатор не создаёт TeacherDecision: статически и динамически."""
    import lab4_release.plugins as plugins_module

    source = inspect.getsource(plugins_module)
    assert "TeacherDecision" not in source
    assert "create_decision" not in source

    s1 = lab4_submission_factory(submission_id="sub-1")
    s2 = lab4_submission_factory(submission_id="sub-2")
    plugin = FailingPlugin(
        fail_on=frozenset({"sub-1"}),
        error=PermanentError(code="PERM", message="x"),
    )
    context = _make_context()

    reports, errors = analyze_all([s1, s2], context, plugin)

    assert len(reports) == 1
    assert all(isinstance(r, AnalysisReport) for r in reports)
    assert not any(isinstance(r, TeacherDecision) for r in reports)
    assert not any(isinstance(e, TeacherDecision) for e in errors)

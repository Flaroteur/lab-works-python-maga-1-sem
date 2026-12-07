"""Тесты модуля comparison (шаг 6.5 плана ЛР 2).

Проверяют self_match, assignment_mismatch, unknown_method, топ-k,
исключение самопар и работ других заданий, точную копию → score 1.0.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from lab2_similarity.comparison import compare, compare_corpus
from lab2_similarity.errors import (
    AssignmentMismatchError,
    SelfMatchError,
    UnknownMethodError,
)
from lab2_similarity.models import CorpusEntry, Evidence

_TS = "2026-01-15T10:00:00+03:00"


def _entry(
    submission_id: str = "s1",
    student_id: str = "student-1",
    assignment_id: str = "lr2",
    family_id: str = "f1",
    text: str = "alpha\nbeta",
    code: str = "x = 1\nprint(x)",
    origin: str = "independent",
) -> CorpusEntry:
    return CorpusEntry(
        submission_id=submission_id,
        student_id=student_id,
        assignment_id=assignment_id,
        family_id=family_id,
        text=text,
        code=code,
        origin=origin,
        timestamp=datetime.fromisoformat(_TS),
    )


def test_self_match() -> None:
    """Одинаковая запись → SelfMatchError."""
    entry = _entry()
    with pytest.raises(SelfMatchError) as exc:
        compare(entry, entry)
    assert exc.value.code == "self_match"


def test_assignment_mismatch() -> None:
    """Разные assignment_id → AssignmentMismatchError."""
    a = _entry(submission_id="s1", assignment_id="A")
    b = _entry(submission_id="s2", assignment_id="B")
    with pytest.raises(AssignmentMismatchError) as exc:
        compare(a, b)
    assert exc.value.code == "assignment_mismatch"


def test_unknown_method() -> None:
    """method='bogus' → UnknownMethodError."""
    a = _entry(submission_id="s1")
    b = _entry(submission_id="s2")
    with pytest.raises(UnknownMethodError) as exc:
        compare(a, b, method="bogus")
    assert exc.value.code == "unknown_method"


def test_top_k_excludes_self() -> None:
    """compare_corpus не возвращает пару с самой собой (self-match отфильтрован)."""
    entries = [
        _entry(submission_id="s1"),
        _entry(submission_id="s1"),  # дубль submission_id — self-match
        _entry(submission_id="s2"),
    ]
    pairs = compare_corpus(entries, method="token")
    assert all(p.submission_id_a != p.submission_id_b for p in pairs)
    assert not any(
        p.submission_id_a == "s1" and p.submission_id_b == "s1" for p in pairs
    )


def test_top_k_single_assignment() -> None:
    """Пары compare_corpus не смешивают работы разных заданий."""
    entries = [
        _entry(submission_id="s1", assignment_id="A"),
        _entry(submission_id="s2", assignment_id="A"),
        _entry(submission_id="s3", assignment_id="B"),
        _entry(submission_id="s4", assignment_id="B"),
    ]
    pairs = compare_corpus(entries, method="token")
    assignment_of = {e.submission_id: e.assignment_id for e in entries}
    for p in pairs:
        assert assignment_of[p.submission_id_a] == p.assignment_id
        assert assignment_of[p.submission_id_b] == p.assignment_id
        assert assignment_of[p.submission_id_a] == assignment_of[p.submission_id_b]


def test_identical_copy_max_score() -> None:
    """Точная копия → score=1.0, similarity=score."""
    code = "x = 1\nprint(x + 1)"
    a = _entry(submission_id="s1", code=code)
    b = _entry(submission_id="s2", code=code)
    result = compare(a, b, method="token")
    assert result.score == 1.0
    assert result.similarity == result.score


def test_empty_code_score_none() -> None:
    """Пустой код → score=None (empty_features), не падение."""
    a = _entry(submission_id="s1", code="")
    b = _entry(submission_id="s2", code="")
    result = compare(a, b, method="token")
    assert result.score is None
    assert result.similarity is None
    assert result.evidence == []


def test_evidence_range() -> None:
    """Evidence — диапазон строк кода, 1-based inclusive."""
    code = "x = 1\nprint(x)\ny = 2"
    a = _entry(submission_id="s1", code=code)
    b = _entry(submission_id="s2", code=code)
    result = compare(a, b, method="token")
    assert result.evidence == [Evidence(field="code", start=1, end=3)]

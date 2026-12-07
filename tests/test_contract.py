"""Контрактные тесты сравнения сходства (шаг 7.6 плана ЛР 2).

Параметризация по методам ["token", "ast"] и проверка общего контракта:
типы score/similarity, диапазон evidence, неизменность CorpusEntry,
derivation_relation/template_only — происхождение пары, а не вердикт.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime

import pytest

from lab2_similarity import CorpusEntry, Evidence, compare, compare_corpus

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
    """Синтетическая сдача одного задания (не мутируется compare)."""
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


@pytest.mark.parametrize("method", ["token", "ast"])
def test_contract_result_types(method: str) -> None:
    """score/similarity — float или None; analyzer_id не пустая строка."""
    a = _entry(submission_id="s1", code="x = 1\nprint(x)")
    b = _entry(submission_id="s2", code="y = 2\nprint(y)")
    result = compare(a, b, method=method)
    assert isinstance(result.analyzer_id, str) and result.analyzer_id
    assert result.score is None or isinstance(result.score, float)
    assert result.similarity is None or isinstance(result.similarity, float)


@pytest.mark.parametrize("method", ["token", "ast"])
def test_evidence_in_range(method: str) -> None:
    """Для каждой Evidence: 1 <= start <= end <= len(code.splitlines())."""
    code_b = "y = 2\nprint(y)\nz = 3"
    a = _entry(submission_id="s1", code="x = 1\nprint(x)")
    b = _entry(submission_id="s2", code=code_b)
    result = compare(a, b, method=method)
    lines = len(code_b.splitlines())
    if lines:
        for ev in result.evidence:
            assert isinstance(ev, Evidence)
            assert 1 <= ev.start <= ev.end <= lines
    else:
        assert result.evidence == []


@pytest.mark.parametrize("method", ["token", "ast"])
def test_entry_unchanged(method: str) -> None:
    """deepcopy(entry) до и после compare — равны (вход не мутировал)."""
    a = _entry(submission_id="s1", code="x = 1\nprint(x)")
    b = _entry(submission_id="s2", code="y = 2\nprint(y)")
    before_a, before_b = deepcopy(a), deepcopy(b)
    compare(a, b, method=method)
    assert a == before_a
    assert b == before_b


@pytest.mark.parametrize("method", ["token", "ast"])
def test_derivation_template_are_origin_not_verdict(method: str) -> None:
    """derivation_relation и template_only — bool (происхождение пары), не вердикт."""
    entries = [
        _entry(submission_id="s1", assignment_id="lr2"),
        _entry(submission_id="s2", assignment_id="lr2"),
    ]
    pairs = compare_corpus(entries, method=method)
    assert len(pairs) == 1
    for p in pairs:
        assert isinstance(p.derivation_relation, bool)
        assert isinstance(p.template_only, bool)


@pytest.mark.parametrize("method", ["token", "ast"])
def test_score_none_vs_zero(method: str) -> None:
    """Пустые/недоступные признаки → score is None, не 0.0."""
    if method == "token":
        code_a = code_b = ""  # пустые n-граммы → empty_features → None
    else:
        # ast.parse("") успешен (1.0); синтаксически неверный код → None.
        code_a = code_b = "x ="
    a = _entry(submission_id="s1", code=code_a)
    b = _entry(submission_id="s2", code=code_b)
    result = compare(a, b, method=method)
    assert result.score is None
    assert result.score != 0.0
    assert result.similarity is None

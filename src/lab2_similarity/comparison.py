"""Сравнение пар сдач: выбор метода, фильтрация self-match и assignment."""

from __future__ import annotations

from .ast_compare import ast_compare
from .errors import (
    AssignmentMismatchError,
    SelfMatchError,
    SimilarityError,
    UnknownMethodError,
)
from .features import jaccard, cached_ngrams
from .models import CorpusEntry, Evidence, PairComparison, SimilarityResult

ANALYZER_ID = "lab2_similarity.comparison"
ANALYZER_VERSION = "0.2.0"

TOP_K = 10

_METHODS = {
    "token": None,  # заполнится ниже, после объявления функций
    "ast": ast_compare,
}


def token_similarity(code_a: str, code_b: str) -> float | None:
    """Jaccard по токенным 3-граммам; None при пустом объединении (empty_features).

    Использует кэшированные n-граммы по коду: повторный код не перетокенизируется.
    """
    return jaccard(cached_ngrams(code_a), cached_ngrams(code_b))


_METHODS["token"] = token_similarity


def _feedback(method: str, score: float | None, syntax: bool = False, empty: bool = False) -> str:
    if syntax:
        return "ошибка синтаксиса в коде: сходство не определено (syntax_error)"
    if empty:
        return "пустое объединение признаков: недостаточно данных (empty_features)"
    return f"сходство по методу {method}: jaccard токенных 3-грамм"


def _evidence(code: str) -> list[Evidence]:
    """Диапазон строк кода, 1-based inclusive; пусто, если кода нет."""
    lines = len(code.splitlines())
    if lines:
        return [Evidence(field="code", start=1, end=lines)]
    return []


def compare(
    a: CorpusEntry, b: CorpusEntry, method: str = "token"
) -> SimilarityResult:
    """Сравнить две сдачи одного задания выбранным методом.

    Порядок проверок: self_match → assignment_mismatch → unknown_method.
    score=None при пустом объединении (token) или SyntaxError (ast).
    """
    if a.submission_id == b.submission_id:
        raise SelfMatchError(f"self-match: submission {a.submission_id!r}")
    if a.assignment_id != b.assignment_id:
        raise AssignmentMismatchError(
            f"assignment_mismatch: {a.assignment_id!r} vs {b.assignment_id!r}"
        )
    if method not in _METHODS:
        raise UnknownMethodError(f"unknown method: {method!r}")

    score = _METHODS[method](a.code, b.code)

    return SimilarityResult(
        analyzer_id=ANALYZER_ID,
        analyzer_version=ANALYZER_VERSION,
        score=score,
        similarity=score,
        rubric_feedback=_feedback(
            method,
            score,
            syntax=(method == "ast" and score is None),
            empty=(method == "token" and score is None),
        ),
        evidence=_evidence(b.code),
    )


def compare_corpus(
    entries: list[CorpusEntry], method: str = "token"
) -> list[PairComparison]:
    """Топ-k пар одного задания: без self-match, без работ других заданий.

    Группирует по assignment_id, пары (i < j) внутри группы, отбрасывает
    пары с ошибками, сортирует по score убыванию (None в конец), топ-k.
    """
    by_assignment: dict[str, list[CorpusEntry]] = {}
    for entry in entries:
        by_assignment.setdefault(entry.assignment_id, []).append(entry)

    pairs: list[PairComparison] = []
    for group in by_assignment.values():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                try:
                    result = compare(a, b, method=method)
                except SimilarityError:
                    continue
                pairs.append(
                    PairComparison(
                        submission_id_a=a.submission_id,
                        submission_id_b=b.submission_id,
                        assignment_id=a.assignment_id,
                        derivation_relation=False,
                        template_only=False,
                        score=result.score,
                        evidence=result.evidence,
                        template_info=None,
                        method=method,
                    )
                )

    pairs.sort(key=lambda p: (p.score is None, -(p.score or 0.0)))
    return pairs[:TOP_K]

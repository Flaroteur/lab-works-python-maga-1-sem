"""Метрики классификации сходства (шаг 7.2 плана ЛР 2).

Проверяют матрицу ошибок, precision/recall/f1, долю неопределённых
и граничные случаи (пустой набор, все score=None).
"""

from __future__ import annotations

from lab2_similarity.metrics import (
    confusion_matrix,
    f1,
    precision,
    recall,
    share_undefined,
)


def test_confusion_matrix_sums() -> None:
    """Сумма ячеек матрицы равна числу пар."""
    pairs = [
        {"score": 0.9, "derivation_relation": True},
        {"score": 0.8, "derivation_relation": True},
        {"score": 0.4, "derivation_relation": False},
        {"score": 0.3, "derivation_relation": False},
        {"score": 0.6, "derivation_relation": True},
    ]
    matrix = confusion_matrix(pairs, threshold=0.5)
    assert (
        matrix["tp"] + matrix["fp"] + matrix["fn"] + matrix["tn"] == len(pairs)
    )


def test_metrics_in_range() -> None:
    """precision/recall/f1 всегда в [0, 1]."""
    pairs = [
        {"score": 0.9, "derivation_relation": True},
        {"score": 0.4, "derivation_relation": True},
        {"score": 0.7, "derivation_relation": False},
        {"score": 0.2, "derivation_relation": False},
    ]
    matrix = confusion_matrix(pairs, threshold=0.5)
    for value in (precision(matrix), recall(matrix), f1(matrix)):
        assert isinstance(value, float)
        assert 0.0 <= value <= 1.0


def test_perfect_prediction() -> None:
    """Идеальные предсказания → precision=recall=f1=1.0."""
    pairs = [
        {"score": 0.9, "derivation_relation": True},
        {"score": 0.8, "derivation_relation": True},
        {"score": 0.2, "derivation_relation": False},
        {"score": 0.1, "derivation_relation": False},
    ]
    matrix = confusion_matrix(pairs, threshold=0.5)
    assert precision(matrix) == 1.0
    assert recall(matrix) == 1.0
    assert f1(matrix) == 1.0


def test_all_undefined() -> None:
    """Все score=None → share_undefined=1.0, матрица нули."""
    pairs = [
        {"score": None, "derivation_relation": True},
        {"score": None, "derivation_relation": False},
    ]
    matrix = confusion_matrix(pairs, threshold=0.5)
    # score is None для всех → ни одного положительного предсказания:
    # tp=0 и fp=0, fn/tn зависят от меток, сумма = число пар.
    assert matrix["tp"] == 0
    assert matrix["fp"] == 0
    assert matrix["tn"] + matrix["fn"] == len(pairs)
    assert share_undefined(pairs) == 1.0


def test_partial_undefined() -> None:
    """Часть score=None → share_undefined корректна."""
    pairs = [
        {"score": 0.9, "derivation_relation": True},
        {"score": None, "derivation_relation": True},
        {"score": None, "derivation_relation": False},
    ]
    assert share_undefined(pairs) == 2 / 3


def test_empty_pairs() -> None:
    """Пустой набор → нулевая матрица, метрики 0.0, share_undefined 0.0."""
    matrix = confusion_matrix([], threshold=0.5)
    assert matrix == {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    assert precision(matrix) == 0.0
    assert recall(matrix) == 0.0
    assert f1(matrix) == 0.0
    assert share_undefined([]) == 0.0

"""Подбор порога review_required (шаг 7.1 плана ЛР 2).

Проверяют диапазон результата, максимизацию F1, дефолт на пустом наборе
и деградацию при всех score=None.
"""

from __future__ import annotations

from lab2_similarity.threshold import select_threshold


def test_threshold_in_range() -> None:
    """Порог — число в [0, 1]."""
    pairs = [
        {"score": 0.9, "derivation_relation": True},
        {"score": 0.4, "derivation_relation": False},
    ]
    threshold = select_threshold(pairs)
    assert isinstance(threshold, float)
    assert 0.0 <= threshold <= 1.0


def test_threshold_maximizes_f1() -> None:
    """На простом наборе выбран порог действительно максимизирует F1.

    При threshold=0.7: TP=3, FP=0, FN=0 → F1=1.0 (глобальный максимум).
    При любом более низком пороге появляются FP и F1 падает ниже 1.0.
    """
    pairs = [
        {"score": 0.9, "derivation_relation": True},
        {"score": 0.8, "derivation_relation": True},
        {"score": 0.7, "derivation_relation": True},
        {"score": 0.6, "derivation_relation": False},
        {"score": 0.5, "derivation_relation": False},
        {"score": 0.4, "derivation_relation": False},
    ]
    assert select_threshold(pairs) == 0.7


def test_threshold_default() -> None:
    """Пустой набор → 0.5."""
    assert select_threshold([]) == 0.5


def test_threshold_none_scores() -> None:
    """Все score=None → 0.5 (деградация корректна, не падает)."""
    pairs = [
        {"score": None, "derivation_relation": True},
        {"score": None, "derivation_relation": False},
        {"score": None, "derivation_relation": True},
    ]
    assert select_threshold(pairs) == 0.5

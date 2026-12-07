"""Тесты токеновых n-грамм и коэффициента Жаккара (шаг 6.3 плана ЛР 2).

Проверяют идентичность, отсутствие пересечения, пустое объединение
(None — «недостаточно данных») и частичное пересечение.
"""

from __future__ import annotations

from lab2_similarity.features import jaccard


def test_jaccard_identical() -> None:
    """Одинаковые токены → 1.0."""
    assert jaccard({"def", "x", "return"}, {"def", "x", "return"}) == 1.0


def test_jaccard_no_overlap() -> None:
    """Отсутствие пересечения → 0.0."""
    assert jaccard({"a", "b"}, {"c", "d"}) == 0.0


def test_jaccard_empty_union() -> None:
    """Пустые оба множества → None («недостаточно данных»)."""
    assert jaccard(set(), set()) is None


def test_jaccard_partial() -> None:
    """Частичное пересечение → корректное дробное значение."""
    assert jaccard({"a", "b", "c"}, {"b", "c", "d"}) == 2 / 4

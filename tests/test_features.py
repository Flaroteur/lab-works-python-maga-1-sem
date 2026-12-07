"""Тесты токеновых n-грамм и коэффициента Жаккара (шаг 6.3 плана ЛР 2).

Проверяют идентичность, отсутствие пересечения, пустое объединение
(None — «недостаточно данных») и частичное пересечение.
"""

from __future__ import annotations

from lab2_similarity.features import _NGRAM_CACHE, cached_ngrams, jaccard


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


def test_ngrams_cache() -> None:
    """cached_ngrams с одинаковым кодом возвращает тот же объект из _NGRAM_CACHE."""
    code = "def f(x):\n    return x + 1\n"
    first = cached_ngrams(code, 3)
    assert cached_ngrams(code, 3) is first  # кэш отдаёт сохранённое множество
    assert (code, 3) in _NGRAM_CACHE

    # другой n — отдельная запись кэша, другой объект
    assert cached_ngrams(code, 4) is not first
    assert (code, 4) in _NGRAM_CACHE

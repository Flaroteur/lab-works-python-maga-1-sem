"""Токеновые n-граммы и коэффициент Жаккара."""

from __future__ import annotations


def ngrams(tokens: list[str], n: int = 3) -> set[tuple[str, ...]]:
    """Множество токеновых n-грамм (кортежей длины n) из последовательности.

    Возвращает пустое множество, если токенов меньше n. Входной список не
    мутируется.
    """
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def jaccard(set_a: set, set_b: set) -> float | None:
    """|пересечение| / |объединение|; None при пустом объединении.

    Пустое объединение (оба признака пустые) означает «недостаточно данных»,
    а не ноль сходства. Входные множества не мутируются.
    """
    union = set_a | set_b
    if not union:
        return None
    return len(set_a & set_b) / len(union)

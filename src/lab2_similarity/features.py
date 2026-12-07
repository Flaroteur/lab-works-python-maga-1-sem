"""Токеновые n-граммы, кэшированные n-граммы по коду и коэффициент Жаккара."""

from __future__ import annotations

from .tokenizer import tokenize_source

# Кэш токенных n-грамм по ключу (исходный код, n). Позволяет не перетокенизировать
# и не пересчитывать граммы для одного и того же кода при повторных сравнениях.
_NGRAM_CACHE: dict[tuple[str, int], set[tuple[str, ...]]] = {}


def ngrams(tokens: list[str], n: int = 3) -> set[tuple[str, ...]]:
    """Множество токеновых n-грамм (кортежей длины n) из последовательности.

    Возвращает пустое множество, если токенов меньше n. Входной список не
    мутируется. Без кэша — принимает уже готовый список токенов.
    """
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def cached_ngrams(code: str, n: int = 3) -> set[tuple[str, ...]]:
    """Токеновые n-граммы исходной строки кода с кэшем по ключу ``(код, n)``.

    Результат не отличается от ``ngrams(tokenize_source(code))``, поэтому
    смысл score (jaccard) не меняется; кэш только убирает повторную
    токенизацию и построение грамм для одинакового кода. Входная строка не
    мутируется, кэш не мутирует возвращённое множество.
    """
    key = (code, n)
    cached = _NGRAM_CACHE.get(key)
    if cached is None:
        cached = ngrams(tokenize_source(code), n)
        _NGRAM_CACHE[key] = cached
    return cached


def jaccard(set_a: set, set_b: set) -> float | None:
    """|пересечение| / |объединение|; None при пустом объединении.

    Пустое объединение (оба признака пустые) означает «недостаточно данных»,
    а не ноль сходства. Входные множества не мутируются.
    """
    union = set_a | set_b
    if not union:
        return None
    return len(set_a & set_b) / len(union)

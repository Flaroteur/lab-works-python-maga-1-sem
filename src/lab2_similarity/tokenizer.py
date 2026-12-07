"""Токенизация исходного кода: исключение комментариев и служебных токенов."""

from __future__ import annotations

import io
import tokenize

# Токены, которые не несут смысла для сравнения кода и исключаются из результата.
_EXCLUDED_TOKEN_TYPES = {
    tokenize.COMMENT,
    tokenize.ENCODING,
    tokenize.NEWLINE,
    tokenize.NL,
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.ENDMARKER,
}


def tokenize_source(code: str) -> list[str]:
    """Вернуть токены кода без комментариев и служебных токенов.

    Ключевые слова, имена, операторы и литералы (включая строковые)
    сохраняются. Входная строка не мутируется.
    """
    tokens: list[str] = []
    readline = io.StringIO(code).readline
    for token in tokenize.generate_tokens(readline):
        if token.type not in _EXCLUDED_TOKEN_TYPES:
            tokens.append(token.string)
    return tokens

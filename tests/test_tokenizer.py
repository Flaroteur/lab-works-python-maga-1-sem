"""Тесты токенизатора исходного кода (шаг 6.2 плана ЛР 2).

Проверяют, что комментарии исключаются, ключевые слова и строковые
литералы сохраняются, а пустой ввод даёт пустой список.
"""

from __future__ import annotations

from lab2_similarity.tokenizer import tokenize_source


def test_comments_stripped() -> None:
    """Комментарий # ... исключён, ключевые слова и имена сохранены."""
    code = "x = 1  # assign\nprint(x)  # вывести"
    tokens = tokenize_source(code)

    assert "#" not in tokens
    assert "assign" not in tokens
    assert "вывести" not in tokens
    assert "x" in tokens
    assert "=" in tokens
    assert "1" in tokens
    assert "print" in tokens


def test_keywords_preserved() -> None:
    """def / if / return сохраняются как токены."""
    code = "def foo():\n    if x:\n        return x"
    tokens = tokenize_source(code)

    assert "def" in tokens
    assert "if" in tokens
    assert "return" in tokens


def test_empty_input() -> None:
    """Пустая строка → пустой список."""
    assert tokenize_source("") == []


def test_string_literals_preserved() -> None:
    """Строковые литералы сохраняются (пригодятся для шаблонов позже)."""
    code = 'msg = "hello"\nname = \'world\''
    tokens = tokenize_source(code)

    assert '"hello"' in tokens
    assert "'world'" in tokens

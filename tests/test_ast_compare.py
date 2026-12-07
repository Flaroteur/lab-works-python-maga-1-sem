"""Тесты сравнения по AST (шаг 6.4 плана ЛР 2).

Проверяют нормализацию имён, обработку SyntaxError и расхождение структур.
"""

from __future__ import annotations

from lab2_similarity.ast_compare import ast_compare


def test_renamed_vars() -> None:
    """Одинаковый код с другими именами переменных → 1.0."""
    code_a = "x = 1\ny = x + 1"
    code_b = "a = 1\nb = a + 1"
    assert ast_compare(code_a, code_b) == 1.0


def test_syntax_error() -> None:
    """Некорректный код → None, не падение прогона."""
    assert ast_compare("def f(:", "x = 1") is None
    assert ast_compare("x = 1", "def g(:") is None


def test_different_structure() -> None:
    """Разные структуры → сходство < 1.0."""
    code_a = "x = 1\nx = 2"
    code_b = "x = 1\nif x:\n    x = 2"
    score = ast_compare(code_a, code_b)
    assert score is not None
    assert score < 1.0


def test_identical_code() -> None:
    """Одинаковый код → 1.0."""
    code = "z = 42\nprint(z)"
    assert ast_compare(code, code) == 1.0

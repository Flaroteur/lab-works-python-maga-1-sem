"""Сравнение по AST: нормализация имён, обработка SyntaxError."""

from __future__ import annotations

import ast


def _normalize_names(tree: ast.AST) -> ast.AST:
    """Заменить id узлов Name на ``_var_N`` в порядке первого появления.

    Не семантическая эквивалентность: тень имён в разных областях видимости
    не учитывается — одно и то же имя везде получает один нормализованный
    идентификатор. Дерево модифицируется in place (строится из ``ast.parse``,
    исходные строки не мутируются).
    """
    seen: dict[str, str] = {}
    counter = [0]

    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            original = node.id
            if original not in seen:
                counter[0] += 1
                seen[original] = f"_var_{counter[0]}"
            node.id = seen[original]
    return tree


def _nodes_match(a: ast.AST, b: ast.AST) -> bool:
    """Узлы совпадают по типу и полям (через ast.dump без атрибутов строк)."""
    return type(a) is type(b) and ast.dump(a) == ast.dump(b)


def ast_compare(code_a: str, code_b: str) -> float | None:
    """Сходство нормализованных AST в [0.0, 1.0]; None при SyntaxError.

    Если хотя бы один фрагмент не парсится, возвращается None — прогон не
    прерывается. Имена переменных нормализуются в порядке первого появления
    (_var_1, _var_2, ...), поэтому одинаковый код с другими именами даёт 1.0.
    При несовпадении дампов считается доля совпадающих узлов по ast.walk на
    одинаковых позициях.
    """
    try:
        tree_a = ast.parse(code_a)
        tree_b = ast.parse(code_b)
    except SyntaxError:
        return None

    _normalize_names(tree_a)
    _normalize_names(tree_b)

    if ast.dump(tree_a) == ast.dump(tree_b):
        return 1.0

    nodes_a = list(ast.walk(tree_a))
    nodes_b = list(ast.walk(tree_b))
    if not nodes_a and not nodes_b:
        return 1.0
    matches = sum(
        1
        for i in range(min(len(nodes_a), len(nodes_b)))
        if _nodes_match(nodes_a[i], nodes_b[i])
    )
    return matches / max(len(nodes_a), len(nodes_b))

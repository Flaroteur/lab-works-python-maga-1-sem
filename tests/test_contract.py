"""Смок-тест модуля contract: просто импорт."""

import lab2_similarity  # noqa: F401


def test_contract_module_imports() -> None:
    import lab2_similarity

    assert lab2_similarity.__version__ == "0.2.0"

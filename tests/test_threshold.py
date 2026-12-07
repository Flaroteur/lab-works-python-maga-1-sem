"""Смок-тест модуля threshold: просто импорт."""

import lab2_similarity.threshold  # noqa: F401


def test_threshold_module_imports() -> None:
    import lab2_similarity.threshold

    assert lab2_similarity.threshold is not None

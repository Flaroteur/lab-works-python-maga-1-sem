"""Смок-тест модуля metrics: просто импорт."""

import lab2_similarity.metrics  # noqa: F401


def test_metrics_module_imports() -> None:
    import lab2_similarity.metrics

    assert lab2_similarity.metrics is not None

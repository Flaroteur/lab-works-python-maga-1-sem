"""Смок-тест модуля profile: просто импорт."""

import lab2_similarity.profile  # noqa: F401


def test_profile_module_imports() -> None:
    import lab2_similarity.profile

    assert lab2_similarity.profile is not None

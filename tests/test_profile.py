"""Тест модуля profile: профиль отрабатывает без ошибок."""

from lab2_similarity.profile import profile


def test_profile_runs() -> None:
    result = profile(count=100, runs=2)
    expected_keys = {
        "count",
        "runs",
        "seed",
        "wall_times",
        "median_wall",
        "mean_wall",
        "peak_memory",
    }
    assert set(result) == expected_keys
    assert result["count"] == 100
    assert result["runs"] == 2
    assert len(result["wall_times"]) == 2
    assert result["median_wall"] >= 0
    assert result["mean_wall"] >= 0
    assert result["peak_memory"] >= 0

"""Профилирование: wall time и peak memory для 100/1000/5000 записей."""

from __future__ import annotations

import random
import statistics
import time
import tracemalloc
from datetime import datetime, timezone

from .features import ngrams
from .models import CorpusEntry
from .tokenizer import tokenize_source

DEFAULT_SEED = 42


def generate_synthetic_entries(count: int) -> list[CorpusEntry]:
    """Сгенерировать ``count`` синтетических CorpusEntry для нагрузки.

    student_id / assignment_id / family_id повторяются циклически, код —
    простые функции без синтаксических ошибок (не парсятся ast, только нагрузка).
    """
    rng = random.Random(DEFAULT_SEED)
    entries: list[CorpusEntry] = []
    for i in range(count):
        code = (
            f"def func_{i}(x):\n"
            f"    result = 0\n"
            f"    for item in range({rng.randint(1, 10)}):\n"
            f"        result += item * {i}\n"
            f"    return result if x else 0\n"
        )
        entries.append(
            CorpusEntry(
                submission_id=f"s{i:05d}",
                student_id=f"student-{rng.randint(1, 1000)}",
                assignment_id=f"a{rng.randint(1, 5)}",
                family_id=f"f{rng.randint(1, 20)}",
                text=f"submission {i}\n",
                code=code,
                origin="synthetic",
                timestamp=datetime.now(timezone.utc),
            )
        )
    return entries


def profile(count: int, runs: int = 3) -> dict:
    """Замерить wall time и peak memory при обработке ``count`` записей.

    Нагрузка (линейная): для каждой записи токенизировать код и посчитать
    токенные 3-граммы. Wall time — time.perf_counter, peak memory — tracemalloc.
    """
    entries = generate_synthetic_entries(count)
    wall_times: list[float] = []
    peak_memory = 0
    for _ in range(runs):
        tracemalloc.start()
        start = time.perf_counter()
        for entry in entries:
            tokens = tokenize_source(entry.code)
            ngrams(tokens)
        elapsed = time.perf_counter() - start
        _current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        wall_times.append(elapsed)
        if peak > peak_memory:
            peak_memory = peak
    return {
        "count": count,
        "runs": runs,
        "seed": DEFAULT_SEED,
        "wall_times": wall_times,
        "median_wall": statistics.median(wall_times),
        "mean_wall": statistics.mean(wall_times),
        "peak_memory": peak_memory,
    }

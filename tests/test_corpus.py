"""Тесты учебного корпуса этапа Б (см. PLAN-LR2.md §6.6, матрица §9)."""

from lab2_similarity.corpus import build_corpus, build_pairs, eval_set, tuning_set


def _entries():
    return build_corpus()


def _pairs():
    return build_pairs()


def test_corpus_size() -> None:
    entries = _entries()
    pairs = _pairs()
    assert len(entries) >= 30, f"ожидалось >=30 сдач, получено {len(entries)}"
    assert len(pairs) >= 40, f"ожидалось >=40 пар, получено {len(pairs)}"
    assert sum(1 for p in pairs if p.template_only) >= 5


def test_no_family_leak() -> None:
    tuning_families = {e.family_id for e in tuning_set()}
    eval_families = {e.family_id for e in eval_set()}
    assert not (tuning_families & eval_families), (
        f"утечка family между настройкой и оценкой: {tuning_families & eval_families}"
    )


def test_unique_submission_ids() -> None:
    ids = [e.submission_id for e in _entries()]
    assert len(ids) == len(set(ids)), "submission_id не уникальны"


def test_template_only_count() -> None:
    count = sum(1 for p in _pairs() if p.template_only)
    assert count >= 5, f"ожидалось >=5 пар с template_only=True, получено {count}"

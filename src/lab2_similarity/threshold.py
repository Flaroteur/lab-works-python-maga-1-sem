"""Подбор порога review_required на наборе настройки: максимизация F1.

Порог — число в [0, 1]. Предсказание «требует ревью»:
    score is not None and score >= threshold.
TP/FP/FN считаются против derivation_relation (разметка набора настройки).
Выбирается порог с максимумом F1; при равенстве F1 — больший порог
(консервативно, меньше ложноположительных срабатываний).
Если нет не-None score или пар нет — 0.5 (разумное значение по умолчанию).
"""

from __future__ import annotations

DEFAULT_THRESHOLD = 0.5


def _metrics(
    pairs_tuning: list[dict], threshold: float
) -> tuple[int, int, int]:
    """TP/FP/FN для заданного порога против полей пары."""
    tp = fp = fn = 0
    for pair in pairs_tuning:
        score = pair["score"]
        label = bool(pair["derivation_relation"])
        predicted = score is not None and score >= threshold
        if predicted and label:
            tp += 1
        elif predicted and not label:
            fp += 1
        elif not predicted and label:
            fn += 1
    return tp, fp, fn


def _f1(tp: int, fp: int, fn: int) -> float:
    """F1 = 2 * precision * recall / (precision + recall); 0.0 при нулевом знаменателе."""
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    denom = precision + recall
    return 2 * precision * recall / denom if denom else 0.0


def select_threshold(pairs_tuning: list[dict]) -> float:
    """Вернуть порог в [0, 1], максимизирующий F1 на pairs_tuning.

    Кандидаты — уникальные не-None score из набора. Если не-None score
    нет или пар нет — DEFAULT_THRESHOLD (0.5). При равенстве F1 выбирается
    больший порог.
    """
    if not pairs_tuning:
        return DEFAULT_THRESHOLD

    scores = sorted(
        {pair["score"] for pair in pairs_tuning if pair["score"] is not None},
        reverse=True,
    )
    if not scores:
        return DEFAULT_THRESHOLD

    best_threshold = scores[0]
    best_f1 = -1.0
    for threshold in scores:
        tp, fp, fn = _metrics(pairs_tuning, threshold)
        f1 = _f1(tp, fp, fn)
        if f1 > best_f1 or (f1 == best_f1 and threshold > best_threshold):
            best_f1 = f1
            best_threshold = threshold
    return best_threshold

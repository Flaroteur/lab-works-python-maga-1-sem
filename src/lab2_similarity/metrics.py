"""Матрица ошибок, precision, recall, F1, доля неопределённых."""

from __future__ import annotations

DEFAULT_THRESHOLD = 0.5


def confusion_matrix(
    pairs_eval: list[dict], threshold: float = DEFAULT_THRESHOLD
) -> dict:
    """Матрица ошибок для разметки derivation_relation.

    Предсказание «требует ревью»: score is not None and score >= threshold.
    Возвращает dict с ключами tp, fp, fn, tn. Сумма значений = число пар.
    Входные пары не мутируются.
    """
    tp = fp = fn = tn = 0
    for pair in pairs_eval:
        score = pair["score"]
        label = bool(pair["derivation_relation"])
        predicted = score is not None and score >= threshold
        if predicted and label:
            tp += 1
        elif predicted and not label:
            fp += 1
        elif not predicted and label:
            fn += 1
        else:
            tn += 1
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def precision(matrix: dict) -> float:
    """Точность = tp / (tp + fp); 0.0 при нулевом знаменателе."""
    tp = matrix["tp"]
    fp = matrix["fp"]
    denom = tp + fp
    return tp / denom if denom else 0.0


def recall(matrix: dict) -> float:
    """Полнота = tp / (tp + fn); 0.0 при нулевом знаменателе."""
    tp = matrix["tp"]
    fn = matrix["fn"]
    denom = tp + fn
    return tp / denom if denom else 0.0


def f1(matrix: dict) -> float:
    """F1 = 2 * precision * recall / (precision + recall); 0.0 при нулевом знаменателе."""
    p = precision(matrix)
    r = recall(matrix)
    denom = p + r
    return 2 * p * r / denom if denom else 0.0


def share_undefined(pairs_eval: list[dict]) -> float:
    """Доля пар с score is None (неопределённые). Пустой набор → 0.0."""
    total = len(pairs_eval)
    if not total:
        return 0.0
    undefined = sum(1 for pair in pairs_eval if pair["score"] is None)
    return undefined / total

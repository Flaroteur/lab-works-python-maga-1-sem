"""Матрица ошибок, precision, recall, F1, доля неопределённых."""

from __future__ import annotations


def confusion_matrix(pairs_eval, threshold: float = 0.5) -> dict:
    raise NotImplementedError("метод не реализован на каркасном этапе")


def precision(matrix: dict) -> float | None:
    raise NotImplementedError("метод не реализован на каркасном этапе")


def recall(matrix: dict) -> float | None:
    raise NotImplementedError("метод не реализован на каркасном этапе")


def f1(matrix: dict) -> float | None:
    raise NotImplementedError("метод не реализован на каркасном этапе")


def share_undefined(pairs_eval) -> float | None:
    raise NotImplementedError("метод не реализован на каркасном этапе")

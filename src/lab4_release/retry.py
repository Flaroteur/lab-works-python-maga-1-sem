"""Повторы с экспоненциальным backoff и детерминированным jitter (Фаза 3, шаг 6.3, DG-7).

Jitter генерируется отдельным random.Random(jitter_seed) (не глобальный random),
чтобы тесты были воспроизводимы. Permanent ошибки не повторяются.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from typing import TypeVar

from lab4_release.errors import TransientError

T = TypeVar("T")


def retry_call(
    func: Callable[[], T],
    max_attempts: int,
    backoff_base: float = 0.0,
    jitter_seed: int = 0,
    retryable_exceptions: tuple[type[BaseException], ...] = (TransientError,),
) -> T:
    """Выполнить ``func`` с повторами при повторяемых исключениях.

    При успехе возвращает результат функции. При исключении из
    ``retryable_exceptions`` повторяет вызов до ``max_attempts`` всего;
    между попытками задержка ``backoff_base * 2 ** (attempt - 1)`` плюс
    jitter из отдельного ``random.Random(jitter_seed)``. ``time.sleep``
    вызывается только если задержка больше 0. После исчерпания попыток
    последнее исключение перебрасывается. Permanent (и прочие
    неповторяемые) исключения не повторяются и выбрасываются сразу.
    """
    jitter = random.Random(jitter_seed)
    last_exc: BaseException | None = None

    for attempt in range(1, max_attempts + 1):
        try:
            return func()
        except retryable_exceptions as exc:
            last_exc = exc
            if attempt == max_attempts:
                break
            delay = backoff_base * (2.0 ** (attempt - 1)) + jitter.random()
            if delay > 0:
                time.sleep(delay)

    if last_exc is not None:
        raise last_exc
    raise RuntimeError("retry_call завершился без результата и без исключения")

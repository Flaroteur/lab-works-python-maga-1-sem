"""Ограниченная очередь задач и лимиты исполнения."""

from __future__ import annotations

import threading
from collections import deque

from lab3_executor.errors import QueueFullError


class BoundedJobQueue:
    """Очередь задач FIFO с лимитом на поставленные и семафором параллельности.

    `concurrency_limit` ограничивает число одновременно выполняемых задач через
    семафор (захватывается перед запуском, освобождается в `task_done`).
    `queue_limit` ограничивает общее число поставленных в очередь задач;
    при превышении `put` бросает `QueueFullError`.
    """

    def __init__(self, concurrency_limit: int, queue_limit: int) -> None:
        if concurrency_limit <= 0:
            raise ValueError("concurrency_limit должен быть больше 0")
        if queue_limit <= 0:
            raise ValueError("queue_limit должен быть больше 0")
        self._concurrency_limit = concurrency_limit
        self._queue_limit = queue_limit
        self._semaphore = threading.Semaphore(concurrency_limit)
        self._jobs: deque = deque()
        self._lock = threading.Lock()
        self._submitted = 0
        self._active = 0

    @property
    def concurrency_limit(self) -> int:
        return self._concurrency_limit

    @property
    def queue_limit(self) -> int:
        return self._queue_limit

    @property
    def submitted(self) -> int:
        with self._lock:
            return self._submitted

    @property
    def active(self) -> int:
        with self._lock:
            return self._active

    def put(self, job) -> None:
        """Поставить задачу в очередь. `QueueFullError` при превышении `queue_limit`."""
        with self._lock:
            if len(self._jobs) >= self._queue_limit:
                raise QueueFullError(
                    f"очередь переполнена: в очереди {len(self._jobs)}, лимит {self._queue_limit}"
                )
            self._jobs.append(job)
            self._submitted += 1

    def get(self):
        """Вернуть следующую задачу из очереди (FIFO). `IndexError` если пуста."""
        with self._lock:
            if not self._jobs:
                raise IndexError("очередь пуста")
            job = self._jobs.popleft()
            self._submitted = max(0, self._submitted - 1)
            return job

    def acquire(self, blocking: bool = True, timeout: float | None = None) -> bool:
        """Захватить слот семафора перед запуском задачи."""
        return self._semaphore.acquire(blocking=blocking, timeout=timeout)

    def task_done(self) -> None:
        """Освободить слот семафора и увеличить счётчик активных задач."""
        with self._lock:
            self._active = min(self._concurrency_limit, self._active + 1)
        self._semaphore.release()

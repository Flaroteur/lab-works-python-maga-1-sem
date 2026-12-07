"""Тесты ограниченной очереди задач (ЛР 3, шаг 6.3)."""

import threading

import pytest

from lab3_executor.errors import QueueFullError
from lab3_executor.queue import BoundedJobQueue


@pytest.fixture
def queue_3_3(queue_limits):
    """Очередь: concurrency=2, queue_limit=3 (как в примере проверки)."""
    limits = queue_limits(concurrency=2, queue=3)
    return BoundedJobQueue(
        concurrency_limit=limits["concurrency"], queue_limit=limits["queue"]
    )


def test_queue_full_after_limit(queue_3_3):
    """Первые 3 поставки принимаются, 4-я — QueueFullError с кодом queue_full."""
    q = queue_3_3
    for i in range(3):
        q.put(f"job-{i}")
    assert q.submitted == 3
    with pytest.raises(QueueFullError) as exc_info:
        q.put("job-4")
    assert exc_info.value.code == "queue_full"


def test_get_fifo(queue_3_3):
    """Задачи отдаются в порядке постановки (FIFO)."""
    q = queue_3_3
    q.put("a")
    q.put("b")
    q.put("c")
    assert q.get() == "a"
    assert q.get() == "b"
    assert q.get() == "c"
    with pytest.raises(IndexError):
        q.get()


def test_semaphore_limits_concurrency(queue_limits):
    """Семафор не допускает более concurrency_limit задач в running одновременно."""
    limits = queue_limits(concurrency=2, queue=10)
    q = BoundedJobQueue(
        concurrency_limit=limits["concurrency"], queue_limit=limits["queue"]
    )

    max_concurrent = 0
    current = 0
    lock = threading.Lock()
    hold = threading.Event()

    def worker() -> None:
        nonlocal max_concurrent, current
        q.acquire()
        try:
            with lock:
                current += 1
                max_concurrent = max(max_concurrent, current)
            hold.wait(0.05)
        finally:
            with lock:
                current -= 1
            q.task_done()

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert max_concurrent <= limits["concurrency"]

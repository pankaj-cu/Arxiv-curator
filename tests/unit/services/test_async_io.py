import asyncio
import time

import pytest
from src.services.async_io import run_search


@pytest.mark.asyncio
async def test_slow_search_does_not_block_other_tasks():
    progress = []

    async def heartbeat():
        await asyncio.sleep(0.01)
        progress.append("heartbeat")

    async def search():
        await run_search(time.sleep, 0.08)
        progress.append("search")

    await asyncio.gather(search(), heartbeat())
    assert progress == ["heartbeat", "search"]


@pytest.mark.asyncio
async def test_parallel_waits_overlap():
    start = time.perf_counter()
    await asyncio.gather(*(run_search(time.sleep, 0.1) for _ in range(4)))
    assert time.perf_counter() - start < 0.32


@pytest.mark.asyncio
async def test_cancelled_requests_keep_running_threads_inside_limit():
    import threading

    release = threading.Event()
    lock = threading.Lock()
    active = 0
    maximum = 0

    def slow():
        nonlocal active, maximum
        with lock:
            active += 1
            maximum = max(maximum, active)
        release.wait(timeout=1)
        with lock:
            active -= 1

    tasks = [asyncio.create_task(run_search(slow)) for _ in range(4)]
    await asyncio.sleep(0.03)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    more = [asyncio.create_task(run_search(slow)) for _ in range(4)]
    await asyncio.sleep(0.03)
    assert maximum == 4
    release.set()
    await asyncio.gather(*more)
    assert active == 0

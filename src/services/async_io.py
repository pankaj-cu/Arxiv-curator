"""Bound synchronous OpenSearch reads without blocking the request event loop.

The installed transport is synchronous. Four calls per worker may run at once.
A disconnected request can stop waiting immediately, while its already-running
socket operation retains its slot until it finishes (transport timeout: 8s).
"""

import asyncio
from functools import partial
from weakref import WeakKeyDictionary

_limiters = WeakKeyDictionary()


async def run_search(function, *args, **kwargs):
    loop = asyncio.get_running_loop()
    limiter = _limiters.setdefault(loop, asyncio.Semaphore(4))
    await limiter.acquire()

    async def execute():
        try:
            return await asyncio.to_thread(partial(function, *args, **kwargs))
        finally:
            limiter.release()

    task = asyncio.create_task(execute())
    # Consume errors if a client disconnects before the transport returns.
    task.add_done_callback(lambda done: None if done.cancelled() else done.exception())
    return await asyncio.shield(task)

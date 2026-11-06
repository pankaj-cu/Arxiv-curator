"""Temporary benchmark server: frozen retrieval and controlled blocking/offload comparisons.

Run on a separate local port. No ingestion, generation, cache, or tracing is started.
"""

import asyncio
import os
import resource
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from src.routers.hybrid_search import router
from src.services.async_io import run_search
from src.services.embeddings.factory import make_embeddings_service
from src.services.opensearch.factory import make_opensearch_client_fresh


@asynccontextmanager
async def lifespan(app):
    app.state.opensearch_client = make_opensearch_client_fresh()
    app.state.opensearch_client.index_name = os.environ["EVAL_INDEX"]
    app.state.embeddings_service = make_embeddings_service()
    yield
    await app.state.embeddings_service.close()
    app.state.opensearch_client.client.close()


app = FastAPI(lifespan=lifespan)
app.include_router(router, prefix="/api/v1")


@app.post("/controlled/{mode}")
async def controlled(mode: str):
    """Same 50ms blocking dependency, with a heartbeat on this worker's event loop."""
    started = time.perf_counter()

    async def heartbeat():
        await asyncio.sleep(0.005)
        return max(0, time.perf_counter() - started - 0.005)

    tick = asyncio.create_task(heartbeat())
    await asyncio.sleep(0)
    if mode == "blocking":
        time.sleep(0.05)
    else:
        await run_search(time.sleep, 0.05)
    lag = await tick
    return {"hits": [], "event_loop_lag_seconds": lag}


@app.get("/resources")
def resources():
    stats = resource.getrusage(resource.RUSAGE_SELF)
    return {"pid": os.getpid(), "max_rss_kib": stats.ru_maxrss, "cpu_seconds": stats.ru_utime + stats.ru_stime}

"""Real Gradio UI and HTTP transport with deterministic, local backend events."""

import asyncio
import json
import os
import threading
import time

import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.responses import StreamingResponse

os.environ["API_BASE_URL"] = "http://127.0.0.1:7863/api/v1"
os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
backend = FastAPI()
requests = []


@backend.get("/api/v1/hybrid-search/indexed-papers")
def papers():
    return {"papers": [{"arxiv_id": "fixture-v1", "title": "Browser fixture paper"}]}


@backend.get("/requests")
def received():
    return requests


@backend.post("/api/v1/stream")
async def stream(body: dict):
    requests.append(body)

    async def events():
        if body["query"] == "error case":
            yield "data: " + json.dumps({"error": "generation_unavailable", "terminal": True}) + "\n\n"
            return
        if body["query"] == "malformed case":
            yield "data: {broken-json\n\n"
            return
        yield "data: " + json.dumps({"search_mode": "hybrid", "chunks_used": 1}) + "\n\n"
        yield "data: " + json.dumps({"chunk": "Fixture answer [E1]."}) + "\n\n"
        # Deliberately expose the provisional state before final completion.
        await asyncio.sleep(2)
        final = {
            "done": True,
            "answer": "Fixture answer [E1].",
            "search_mode": "hybrid",
            "chunks_used": 1,
            "citation_status": "valid",
            "citations": [
                {
                    "label": "E1",
                    "title": "Browser fixture paper",
                    "excerpt": "The fixture contains exactly 85 tasks.",
                    "source": "https://arxiv.org/abs/fixture-v1",
                }
            ],
        }
        yield "data: " + json.dumps(final) + "\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


if __name__ == "__main__":
    threading.Thread(
        target=uvicorn.run, args=(backend,), kwargs={"host": "127.0.0.1", "port": 7863, "log_level": "warning"}, daemon=True
    ).start()
    for attempt in range(100):
        try:
            httpx.get("http://127.0.0.1:7863/requests", timeout=1).raise_for_status()
            break
        except httpx.HTTPError:
            time.sleep(0.1)
    else:
        raise RuntimeError("Fixture backend failed to start")
    from src.gradio_app import create_gradio_interface

    create_gradio_interface().launch(server_name="0.0.0.0", server_port=7862, share=False)

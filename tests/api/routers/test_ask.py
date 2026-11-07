import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from src.exceptions import GeminiException, OpenSearchException

pytestmark = pytest.mark.asyncio
BODY = {"query": "How many tasks are evaluated?"}


def events(response):
    return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]


async def test_answer_carries_exact_evidence(client):
    r = await client.post("/api/v1/ask", json=BODY)
    assert r.status_code == 200
    d = r.json()
    assert d["answer"] == "There are 85 tasks [E1]."
    assert d["citations"][0]["chunk_id"] == "chunk-a"
    assert d["citations"][0]["support"] == "not_assessed"
    assert not d["abstained"]


async def test_stream_handles_split_citation(client):
    r = await client.post("/api/v1/stream", json=BODY)
    assert r.status_code == 200
    assert "text/event-stream" in r.headers["content-type"]
    rows = events(r)
    assert rows[0]["citation_status"] == "pending"
    assert "".join(x.get("chunk", "") for x in rows) == rows[-1]["answer"]
    assert rows[-1]["done"] and rows[-1]["citation_status"] == "valid"


async def test_embedding_failure_reports_keyword_fallback(client, services):
    services.embeddings.embed_query.side_effect = RuntimeError("unavailable")
    r = await client.post("/api/v1/ask", json=BODY)
    assert r.status_code == 200
    assert r.json()["search_mode"] == "bm25" and r.json()["fallback"]
    assert services.search.search_unified.call_args.kwargs["use_hybrid"] is False


async def test_search_failure_is_not_abstention(client, services):
    services.search.search_unified.side_effect = OpenSearchException("offline")
    assert (await client.post("/api/v1/ask", json=BODY)).status_code == 503
    rows = events(await client.post("/api/v1/stream", json=BODY))
    assert rows[-1]["error"] == "search_unavailable"
    assert not any(r.get("done") for r in rows)


async def test_empty_search_abstains(client, services):
    services.search.search_unified.return_value = {"total": 0, "hits": []}
    r = await client.post("/api/v1/ask", json=BODY)
    assert r.status_code == 200 and r.json()["abstained"]
    assert r.json()["citations"] == []


async def test_fabricated_citation_withholds_answer(client, services):
    async def bad(*args):
        yield {"response": "Invented fact [E99].", "done": False}
        yield {"done": True}

    services.gemini.generate_stream = bad
    r = await client.post("/api/v1/ask", json=BODY)
    assert r.json()["abstained"] and r.json()["invalid_citations"] == ["E99"]
    assert "Invented fact" not in r.json()["answer"]


async def test_provider_failure_and_partial_stream(client, services):
    async def fail(*args):
        yield {"response": "Partial ", "done": False}
        raise GeminiException("provider down")

    services.gemini.generate_stream = fail
    assert (await client.post("/api/v1/ask", json=BODY)).status_code == 502
    rows = events(await client.post("/api/v1/stream", json=BODY))
    assert rows[-1]["terminal"] and not any(r.get("done") for r in rows)


async def test_incomplete_stream_is_error_and_never_cached(client, services):
    async def incomplete(*args):
        yield {"response": "Partial answer [E1].", "done": False}

    services.gemini.generate_stream = incomplete
    services.cache = AsyncMock()
    services.cache.find_cached_response.return_value = None
    assert (await client.post("/api/v1/ask", json=BODY)).status_code == 502
    rows = events(await client.post("/api/v1/stream", json=BODY))
    assert rows[-1]["terminal"] and not any(r.get("done") for r in rows)
    services.cache.store_response.assert_not_awaited()


async def test_cache_hit_avoids_search_and_generation(client, services):
    from src.schemas.api.ask import AskResponse

    result = (await client.post("/api/v1/ask", json=BODY)).json()
    services.cache = AsyncMock()
    services.cache.find_cached_response.return_value = AskResponse(**result)
    services.search.search_unified.reset_mock()
    rows = events(await client.post("/api/v1/stream", json=BODY))
    assert rows[-1]["cache_hit"]
    services.search.search_unified.assert_not_called()


async def test_cache_failure_continues(client, services):
    services.cache = AsyncMock()
    services.cache.find_cached_response.side_effect = RuntimeError("cache offline")
    assert (await client.post("/api/v1/ask", json=BODY)).status_code == 200


async def test_request_deadline(client, services, monkeypatch):
    import src.routers.ask as route

    monkeypatch.setattr(route, "REQUEST_TIMEOUT", 0.02)

    async def slow(*args):
        await asyncio.sleep(1)
        yield {"response": "too late"}

    services.gemini.generate_stream = slow
    assert (await client.post("/api/v1/ask", json=BODY)).status_code == 504


@pytest.mark.parametrize("body", [{"query": ""}, {}, {"query": "x", "top_k": 0}])
async def test_validation(client, body):
    assert (await client.post("/api/v1/ask", json=body)).status_code == 422


async def test_cancelled_generation_never_caches(client, services):
    services.cache = AsyncMock()
    services.cache.find_cached_response.return_value = None
    entered = asyncio.Event()
    cleaned = asyncio.Event()

    async def wait(*args):
        try:
            entered.set()
            await asyncio.Event().wait()
            yield {}
        finally:
            cleaned.set()

    services.gemini.generate_stream = wait
    task = asyncio.create_task(client.post("/api/v1/ask", json=BODY))
    await entered.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert cleaned.is_set()
    services.cache.store_response.assert_not_awaited()


@pytest.mark.parametrize("provider_status,http_status", [(429, 429), (503, 502)])
async def test_provider_status_is_reported_without_sensitive_details(client, services, provider_status, http_status):
    async def fail(*args):
        raise GeminiException("sensitive provider URL", provider_status=provider_status)
        yield {}

    services.gemini.generate_stream = fail
    response = await client.post("/api/v1/ask", json=BODY)
    assert response.status_code == http_status
    assert "sensitive" not in response.text
    rows = events(await client.post("/api/v1/stream", json=BODY))
    assert rows[-1]["provider_status"] == provider_status
    assert not any(r.get("done") for r in rows)


async def test_sdk_rate_limit_maps_to_http_and_sse_429(client, services):
    from langchain_google_genai.chat_models import GoogleRateLimitError
    from src.services.gemini.client import generation_error

    services.cache = AsyncMock()
    services.cache.find_cached_response.return_value = None

    async def fail(*args):
        raise generation_error(GoogleRateLimitError("private provider details"))
        yield {}

    services.gemini.generate_stream = fail
    response = await client.post("/api/v1/ask", json=BODY)
    assert response.status_code == 429
    assert "private" not in response.text
    rows = events(await client.post("/api/v1/stream", json=BODY))
    assert rows[-1]["provider_status"] == 429
    assert not any(row.get("done") for row in rows)
    services.cache.store_response.assert_not_awaited()

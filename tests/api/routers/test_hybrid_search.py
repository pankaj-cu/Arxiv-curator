import pytest
from src.exceptions import OpenSearchException

pytestmark = pytest.mark.asyncio


async def test_hybrid_passes_filters(client, services):
    r = await client.post("/api/v1/hybrid-search/", json={"query": "tasks", "categories": ["cs.AI"], "size": 2})
    assert r.status_code == 200
    assert services.search.search_unified.call_args.kwargs["categories"] == ["cs.AI"]
    assert r.json()["hits"][0]["chunk_id"] == "chunk-a"


async def test_unavailable_is_503(client, services):
    services.search.search_unified.side_effect = OpenSearchException("offline")
    r = await client.post("/api/v1/hybrid-search/", json={"query": "tasks"})
    assert r.status_code == 503


async def test_evidence_lookup_and_stale_identity(client, services):
    from src.services.evidence import evidence_id

    chunk = services.search.search_unified.return_value["hits"][0]
    services.search.get_chunks_by_paper.return_value = [chunk]
    url = "/api/v1/hybrid-search/evidence/" + evidence_id(chunk)
    response = await client.get(url, params={"arxiv_id": chunk["arxiv_id"]})
    assert response.status_code == 200
    assert response.json()["chunk_text"] == chunk["chunk_text"]
    services.search.get_chunks_by_paper.return_value = [{**chunk, "chunk_text": "changed"}]
    assert (await client.get(url, params={"arxiv_id": chunk["arxiv_id"]})).status_code == 404


async def test_cache_write_failure_does_not_discard_answer(client, services):
    from unittest.mock import AsyncMock

    services.cache = AsyncMock()
    services.cache.find_cached_response.return_value = None
    services.cache.store_response.side_effect = RuntimeError("offline")
    assert (await client.post("/api/v1/ask", json={"query": "tasks"})).status_code == 200

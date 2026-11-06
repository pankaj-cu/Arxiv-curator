from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from src.schemas.api.ask import AskRequest, AskResponse
from src.services.cache.client import CacheClient


@pytest.mark.asyncio
async def test_redis_io_awaited_and_revision_invalidates():
    redis = AsyncMock()
    redis.get.return_value = None
    c = CacheClient(redis, SimpleNamespace(ttl_hours=1))
    r = AskRequest(query="question")
    assert await c.find_cached_response(r, "corpus-a") is None
    redis.get.assert_awaited_once()
    assert c._generate_cache_key(r, "corpus-a") != c._generate_cache_key(r, "corpus-b")
    response = AskResponse(query="question", answer="answer", sources=[], chunks_used=0, search_mode="bm25")
    await c.store_response(r, response, "corpus-a")
    redis.set.assert_awaited_once()

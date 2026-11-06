from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI
from src import dependencies as deps
from src.config import Settings
from src.routers.ask import ask_router, stream_router
from src.routers.hybrid_search import router as search_router
from src.routers.ping import router as ping_router
from src.services.gemini.client import GeminiClient
from src.services.gemini.prompts import RAGPromptBuilder


@pytest.fixture
def services():
    search = MagicMock()
    search.health_check.return_value = True
    search.get_index_stats.return_value = {"index_name": "fixture", "document_count": 1}
    search.corpus_revision.return_value = "fixture-v1"
    search.search_unified.return_value = {
        "total": 1,
        "hits": [
            {
                "arxiv_id": "test.00001v1",
                "chunk_id": "chunk-a",
                "chunk_index": 0,
                "title": "Test paper",
                "chunk_text": "The benchmark contains 85 engineering tasks.",
                "score": 1.0,
            }
        ],
    }
    embeddings = SimpleNamespace(embed_query=AsyncMock(return_value=[0.1, 0.2]))

    async def generate(model, prompt):
        yield {"response": "There are 85 tasks [E", "done": False}
        yield {"response": "1].", "done": False}
        yield {"done": True, "usage_metadata": {"input_tokens": 30, "output_tokens": 8}}

    gemini = SimpleNamespace(prompt_builder=RAGPromptBuilder(), generate_stream=generate)
    tracer = MagicMock()
    tracer.trace_rag_request.side_effect = lambda **kwargs: nullcontext(None)
    tracer.create_span.return_value = None
    tracer.get_trace_id.return_value = None
    return SimpleNamespace(search=search, embeddings=embeddings, gemini=gemini, tracer=tracer, cache=None)


@pytest.fixture
async def client(services, monkeypatch):
    monkeypatch.setattr(GeminiClient, "health_check", AsyncMock(return_value={"status": "healthy", "message": "fixture"}))
    app = FastAPI()
    app.include_router(ping_router, prefix="/api/v1")
    app.include_router(ask_router, prefix="/api/v1")
    app.include_router(stream_router, prefix="/api/v1")
    app.include_router(search_router, prefix="/api/v1")
    app.dependency_overrides.update(
        {
            deps.get_settings: lambda: Settings(),
            deps.get_database: lambda: MagicMock(),
            deps.get_opensearch_client: lambda: services.search,
            deps.get_embeddings_service: lambda: services.embeddings,
            deps.get_gemini_client: lambda: services.gemini,
            deps.get_langfuse_tracer: lambda: services.tracer,
            deps.get_cache_client: lambda: services.cache,
        }
    )
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as c:
        yield c

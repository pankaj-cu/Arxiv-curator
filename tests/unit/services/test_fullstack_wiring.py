import asyncio
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from langchain_core.messages import AIMessage
from src.config import LangfuseSettings
from src.services.agents.factory import make_agentic_rag_service
from src.services.agents.models import GradeDocuments, GuardrailScoring
from src.services.langfuse.client import LangfuseTracer


def test_sdk_environment_aliases(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    assert LangfuseSettings().public_key == "pk-test"
    assert LangfuseSettings().secret_key == "sk-test"


def test_trace_context_does_not_swallow_request_failure():
    tracer = object.__new__(LangfuseTracer)

    @contextmanager
    def span(**kwargs):
        yield MagicMock()

    tracer.client = SimpleNamespace(start_as_current_span=span)
    import pytest

    with pytest.raises(ValueError, match="request failed"):
        with tracer.trace_rag_request("question"):
            raise ValueError("request failed")


def test_agent_runs_with_structured_gemini_and_returns_source_urls():
    llm = MagicMock()

    def structured(schema):
        if schema is GuardrailScoring:
            return SimpleNamespace(ainvoke=AsyncMock(return_value=GuardrailScoring(score=95, reason="AI research")))
        assert schema is GradeDocuments
        return SimpleNamespace(ainvoke=AsyncMock(return_value=GradeDocuments(binary_score="yes", reasoning="relevant")))

    llm.with_structured_output.side_effect = structured
    llm.ainvoke = AsyncMock(return_value=AIMessage(content="Grounded answer [E1]"))
    gemini = SimpleNamespace(get_langchain_model=MagicMock(return_value=llm))
    search = MagicMock()
    search.search_unified.return_value = {
        "hits": [{"arxiv_id": "1234.5678", "chunk_text": "Transformers use attention.", "title": "Paper"}]
    }
    embeddings = SimpleNamespace(embed_query=AsyncMock(return_value=[0.1] * 1024))
    agent = make_agentic_rag_service(search, gemini, embeddings, model="gemini-test", use_hybrid=False, top_k=2)
    result = asyncio.run(agent.ask("What are transformers?"))
    assert result["answer"] == "Grounded answer [E1]"
    assert result["sources"] == ["https://arxiv.org/pdf/1234.5678.pdf"]
    assert result["chunks_used"] == 1
    assert result["retrieval_attempts"] == 1
    embeddings.embed_query.assert_not_called()
    assert search.search_unified.call_args.kwargs["size"] == 2

    assert result["citations"][0]["label"] == "E1"
    assert result["retrieval_rounds"][0]["evidence_ids"] == result["evidence_ids"]

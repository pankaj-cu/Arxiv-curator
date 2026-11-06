import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage
from src.exceptions import OpenSearchException
from src.services.agents.factory import make_agentic_rag_service
from src.services.agents.models import GradeDocuments, GuardrailScoring
from src.services.agents.nodes.rewrite_query_node import QueryRewriteOutput


def setup_agent(grades, categories=None):
    llm = MagicMock()
    grading = AsyncMock(side_effect=[GradeDocuments(binary_score=g, reasoning="fixture") for g in grades])

    def structured(schema):
        if schema is GuardrailScoring:
            return SimpleNamespace(ainvoke=AsyncMock(return_value=GuardrailScoring(score=95, reason="research")))
        if schema is GradeDocuments:
            return SimpleNamespace(ainvoke=grading)
        return SimpleNamespace(
            ainvoke=AsyncMock(return_value=QueryRewriteOutput(rewritten_query="revised research query", reasoning="fixture"))
        )

    llm.with_structured_output.side_effect = structured
    llm.ainvoke = AsyncMock(return_value=AIMessage(content="Answer [E1]."))
    search = MagicMock()
    search.search_unified.side_effect = [
        {"hits": [{"arxiv_id": f"paper{i}v1", "chunk_text": f"Evidence {i}", "chunk_index": 0}]} for i in (1, 2)
    ]
    gemini = SimpleNamespace(get_langchain_model=MagicMock(return_value=llm))
    emb = SimpleNamespace(embed_query=AsyncMock(return_value=[1.0]))
    return make_agentic_rag_service(search, gemini, emb, top_k=2, categories=categories), search, llm


@pytest.mark.asyncio
async def test_rewrite_uses_only_final_round_for_citations():
    agent, search, llm = setup_agent(["no", "yes"], ["cs.AI"])
    r = await agent.ask("Original research question")
    assert len(r["retrieval_rounds"]) == 2
    assert r["citations"][0]["arxiv_id"] == "paper2v1"
    assert r["sources"] == ["https://arxiv.org/pdf/paper2v1.pdf"]
    assert search.search_unified.call_args.kwargs["categories"] == ["cs.AI"]
    assert "Original research question" in llm.ainvoke.call_args.args[0]


@pytest.mark.asyncio
async def test_attempt_limit_abstains():
    agent, search, llm = setup_agent(["no", "no"])
    r = await agent.ask("Research question")
    assert r["abstained"] and not r["citations"]
    assert search.search_unified.call_count == 2
    llm.ainvoke.assert_not_awaited()


@pytest.mark.asyncio
async def test_agent_search_failure_is_not_answer():
    agent, search, llm = setup_agent(["yes"])
    search.search_unified.side_effect = OpenSearchException("offline")
    with pytest.raises(OpenSearchException):
        await agent.ask("Research question")


@pytest.mark.asyncio
async def test_concurrent_agents_keep_options_separate():
    a, s1, _ = setup_agent(["yes"], ["cs.AI"])
    b, s2, _ = setup_agent(["yes"], ["cs.LG"])
    await asyncio.gather(a.ask("Question A"), b.ask("Question B"))
    assert s1.search_unified.call_args.kwargs["categories"] == ["cs.AI"]
    assert s2.search_unified.call_args.kwargs["categories"] == ["cs.LG"]


@pytest.mark.asyncio
async def test_empty_retrieval_preserves_actual_fallback_mode():
    agent, search, _ = setup_agent([])
    search.search_unified.side_effect = None
    search.search_unified.return_value = {"hits": []}
    agent.embeddings.embed_query.side_effect = TimeoutError()
    result = await agent.ask("Research question")
    assert result["abstained"] and result["search_mode"] == "bm25" and result["fallback"]
    assert all(r["search_mode"] == "bm25" for r in result["retrieval_rounds"])


@pytest.mark.asyncio
async def test_rewrite_provider_failure_remains_dependency_error():
    from src.exceptions import GeminiException

    agent, _, llm = setup_agent(["no"])
    structured = llm.with_structured_output.side_effect

    def override(schema):
        if schema is QueryRewriteOutput:
            return SimpleNamespace(ainvoke=AsyncMock(side_effect=GeminiException("down", provider_status=503)))
        return structured(schema)

    llm.with_structured_output.side_effect = override
    with pytest.raises(GeminiException) as error:
        await agent.ask("Research question")
    assert error.value.provider_status == 503

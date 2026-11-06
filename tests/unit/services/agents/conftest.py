from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from src.services.agents.context import Context
from src.services.agents.models import GradeDocuments, GuardrailScoring


@pytest.fixture
def mock_opensearch_client():
    c = MagicMock()
    c.search_unified.return_value = {
        "hits": [
            {
                "arxiv_id": "1706.03762",
                "title": "Attention Is All You Need",
                "score": 0.95,
                "chunk_index": 0,
                "chunk_text": "Transformers are neural network architectures based on self-attention mechanisms.",
            },
            {"arxiv_id": "second", "title": "Second", "score": 0.8, "chunk_index": 0, "chunk_text": "More evidence."},
        ]
    }
    return c


@pytest.fixture
def mock_jina_embeddings_client():
    return SimpleNamespace(embed_query=AsyncMock(return_value=[0.1, 0.2]))


@pytest.fixture
def mock_gemini_client():
    llm = MagicMock()
    llm.ainvoke = AsyncMock(return_value=AIMessage(content="Grounded answer [E1]."))
    llm.with_structured_output.side_effect = lambda schema: SimpleNamespace(
        ainvoke=AsyncMock(
            return_value=GuardrailScoring(score=95, reason="AI research")
            if schema is GuardrailScoring
            else GradeDocuments(binary_score="yes", reasoning="fixture")
        )
    )
    return SimpleNamespace(get_langchain_model=MagicMock(return_value=llm))


@pytest.fixture
def test_context(mock_opensearch_client, mock_jina_embeddings_client, mock_gemini_client):
    return Context(
        opensearch_client=mock_opensearch_client,
        embeddings_client=mock_jina_embeddings_client,
        gemini_client=mock_gemini_client,
        langfuse_tracer=None,
        trace=None,
        langfuse_enabled=False,
        model_name="gemini-test",
        temperature=0.0,
        top_k=3,
        max_retrieval_attempts=2,
        guardrail_threshold=60,
    )


@pytest.fixture
def sample_human_message():
    return HumanMessage(content="What is machine learning?")


@pytest.fixture
def sample_ai_message():
    return AIMessage(content="A response")


@pytest.fixture
def sample_tool_message():
    return ToolMessage(content="[E1] Transformers use attention.", tool_call_id="fixture", name="retrieve_papers")

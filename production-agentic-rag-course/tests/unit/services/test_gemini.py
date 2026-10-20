import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, AIMessageChunk
from src.config import Settings
from src.exceptions import GeminiException
from src.services.gemini.client import GeminiClient, message_text


def client():
    return GeminiClient(Settings(gemini_api_key="test-key", gemini_model="gemini-test"))


def test_visible_text_excludes_thoughts():
    message = SimpleNamespace(content=[{"type": "thinking", "text": "private"}, {"type": "text", "text": "answer"}])
    assert message_text(message) == "answer"


def test_missing_key_is_actionable():
    c = GeminiClient(Settings(gemini_api_key=""))
    with pytest.raises(GeminiException, match="GEMINI_API_KEY"):
        c.get_langchain_model()


def test_generation_preserves_usage_and_citations():
    c = client()
    model = MagicMock()
    model.ainvoke = AsyncMock(return_value=AIMessage(content="A grounded answer", usage_metadata={"input_tokens": 5, "output_tokens": 3, "total_tokens": 8}))
    c.get_langchain_model = MagicMock(return_value=model)
    result = asyncio.run(c.generate(None, "question"))
    assert result["usage_metadata"]["total_tokens"] == 8
    result = asyncio.run(c.generate_rag_answer("question", [{"arxiv_id": "1234.5678v2", "chunk_text": "paper"}]))
    assert result["sources"] == ["https://arxiv.org/pdf/1234.5678.pdf"]
    assert result["answer"] == "A grounded answer"


def test_stream_emits_text_and_completion():
    async def chunks(prompt):
        yield AIMessageChunk(content="Hello ")
        yield AIMessageChunk(content="world")
    c = client()
    c.get_langchain_model = MagicMock(return_value=SimpleNamespace(astream=chunks))
    async def collect():
        return [item async for item in c.generate_stream(None, "question")]
    result = asyncio.run(collect())
    assert "".join(item["response"] for item in result) == "Hello world"
    assert result[-1]["done"] is True


def test_stream_failure_does_not_report_success_or_leak_provider_error():
    async def chunks(prompt):
        yield AIMessageChunk(content="partial")
        raise RuntimeError("sensitive provider detail")
    c = client()
    c.get_langchain_model = MagicMock(return_value=SimpleNamespace(astream=chunks))
    async def collect():
        return [item async for item in c.generate_stream(None, "question")]
    with pytest.raises(GeminiException) as exc:
        asyncio.run(collect())
    assert "sensitive" not in str(exc.value)


def test_model_configuration_uses_gemini_key():
    c = client()
    with patch("src.services.gemini.client.ChatGoogleGenerativeAI") as model:
        c.get_langchain_model()
        assert model.call_args.kwargs["api_key"] == "test-key"
        assert model.call_args.kwargs["vertexai"] is False

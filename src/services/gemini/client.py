"""Gemini generation shared by standard RAG, streaming, and LangGraph."""

import logging
import time
from functools import lru_cache
from typing import Any, Dict, List, Optional

import httpx
from langchain_core.exceptions import ModelRateLimitError
from langchain_google_genai import ChatGoogleGenerativeAI
from src.config import Settings
from src.exceptions import GeminiException
from src.services.gemini.prompts import RAGPromptBuilder, ResponseParser

logger = logging.getLogger(__name__)


def generation_error(exc):
    """Retain a numeric provider status without exposing request details or keys."""
    # LangChain's typed rate-limit wrapper need not retain the SDK's numeric code.
    status = (
        429 if isinstance(exc, ModelRateLimitError) else (getattr(exc, "provider_status", None) or getattr(exc, "code", None))
    )
    logger.warning("Generation failure classified (%s)", type(exc).__name__)
    return GeminiException("Generation service unavailable", provider_status=status if isinstance(status, int) else None)


def message_text(message) -> str:
    """Extract visible text, excluding reasoning blocks from newer Gemini models."""
    content = message.content
    if isinstance(content, str):
        return content
    return "".join(
        block if isinstance(block, str) else block.get("text", "")
        for block in content
        if isinstance(block, str) or (block.get("type") == "text" and not block.get("thought"))
    )


class GeminiClient:
    def __init__(self, settings: Settings):
        self.api_key = settings.gemini_api_key
        self.model = settings.gemini_model
        self.timeout = settings.gemini_timeout
        self.prompt_builder = RAGPromptBuilder()
        self.response_parser = ResponseParser()

    @lru_cache(maxsize=8)
    def get_langchain_model(self, model: Optional[str] = None, temperature: float = 1.0):
        if not self.api_key:
            raise GeminiException("Set GEMINI_API_KEY in .env and recreate the application containers")
        model = model or self.model
        # Google recommends temperature 1 for Gemini 3 reasoning models.
        if model.startswith("gemini-3"):
            temperature = 1.0
        return ChatGoogleGenerativeAI(
            model=model,
            api_key=self.api_key,
            vertexai=False,
            temperature=temperature,
            timeout=self.timeout,
            max_retries=0,
            max_output_tokens=2048,
        )

    async def health_check(self) -> Dict[str, Any]:
        """Validate access without generating tokens. Used only by explicit diagnostics."""
        if not self.api_key:
            return {"status": "unhealthy", "message": "GEMINI_API_KEY is missing"}
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}",
                    headers={"x-goog-api-key": self.api_key},
                )
            if response.status_code != 200:
                return {"status": "unhealthy", "message": f"Gemini model access returned HTTP {response.status_code}"}
            return {"status": "healthy", "message": f"Gemini model available: {self.model}"}
        except httpx.RequestError:
            return {"status": "unhealthy", "message": "Cannot reach Gemini model API"}

    async def generate(self, model: Optional[str], prompt: str, stream: bool = False, **kwargs):
        if stream:
            raise ValueError("Use generate_stream() for streaming")
        llm = self.get_langchain_model(model, kwargs.get("temperature", 1.0))
        start = time.perf_counter()
        try:
            schema = kwargs.get("format")
            if schema:
                result = await llm.with_structured_output(schema, method="json_schema").ainvoke(prompt)
                import json

                return {"response": json.dumps(result), "usage_metadata": {}}
            response = await llm.ainvoke(prompt)
            answer = message_text(response)
            if not answer:
                raise GeminiException("Gemini returned no answer; inspect model access and safety settings")
            usage = response.usage_metadata or {}
            return {
                "response": answer,
                "usage_metadata": {
                    "prompt_tokens": usage.get("input_tokens"),
                    "completion_tokens": usage.get("output_tokens"),
                    "total_tokens": usage.get("total_tokens"),
                    "complete": all(k in usage for k in ("input_tokens", "output_tokens")),
                    "latency_ms": round((time.perf_counter() - start) * 1000, 2),
                },
            }
        except GeminiException:
            raise
        except Exception as exc:
            # Provider exceptions may include request URLs or credentials; keep them out of responses.
            logger.warning("Gemini generation failed (%s)", type(exc).__name__)
            raise generation_error(exc) from None

    async def generate_stream(self, model: Optional[str], prompt: str, **kwargs):
        llm = self.get_langchain_model(model, kwargs.get("temperature", 1.0))
        received_text = False
        usage = {}
        try:
            async for chunk in llm.astream(prompt):
                text = message_text(chunk)
                if chunk.usage_metadata:
                    # LangChain reports per-chunk token deltas. The final
                    # chunk can contain no usage, so keep the running totals.
                    for key in ("input_tokens", "output_tokens", "total_tokens"):
                        count = chunk.usage_metadata.get(key)
                        if isinstance(count, int):
                            usage[key] = usage.get(key, 0) + count
                if text:
                    received_text = True
                    yield {"response": text, "done": False}
            if not received_text:
                raise GeminiException("Gemini returned no text")
            yield {"response": "", "done": True, "usage_metadata": usage}
        except GeminiException:
            raise
        except Exception as exc:
            logger.warning("Gemini streaming failed (%s)", type(exc).__name__)
            raise generation_error(exc) from None

    async def generate_rag_answer(
        self,
        query: str,
        chunks: List[Dict[str, Any]],
        model: Optional[str] = None,
        use_structured_output: bool = False,
    ) -> Dict[str, Any]:
        """
        Generate a RAG answer using retrieved chunks.

        Args:
            query: User's question
            chunks: Retrieved document chunks with metadata
            model: Model to use for generation
            use_structured_output: Whether to use Gemini's structured output feature

        Returns:
            Dictionary with answer, sources, confidence, and citations
        """
        try:
            if use_structured_output:
                # Use structured output with Pydantic model
                prompt_data = self.prompt_builder.create_structured_prompt(query, chunks)

                # Generate with structured format
                response = await self.generate(
                    model=model,
                    prompt=prompt_data["prompt"],
                    temperature=1.0,
                    top_p=0.9,
                    format=prompt_data["format"],
                )
            else:
                # Fallback to plain text mode
                prompt = self.prompt_builder.create_rag_prompt(query, chunks)

                # Generate without format restrictions
                response = await self.generate(
                    model=model,
                    prompt=prompt,
                    temperature=1.0,
                    top_p=0.9,
                )

            if response and "response" in response:
                answer_text = response["response"]
                logger.debug(f"Raw LLM response: {answer_text[:500]}")

                if use_structured_output:
                    # Try to parse structured response if enabled
                    parsed_response = self.response_parser.parse_structured_response(answer_text)
                    logger.debug(f"Parsed response: {parsed_response}")
                    return parsed_response
                else:
                    # For plain text response, build simple response structure
                    sources = []
                    seen_urls = set()
                    for chunk in chunks:
                        arxiv_id = chunk.get("arxiv_id")
                        if arxiv_id:
                            arxiv_id_clean = arxiv_id.split("v")[0] if "v" in arxiv_id else arxiv_id
                            pdf_url = f"https://arxiv.org/pdf/{arxiv_id_clean}.pdf"
                            if pdf_url not in seen_urls:
                                sources.append(pdf_url)
                                seen_urls.add(pdf_url)

                    citations = list(set(chunk.get("arxiv_id") for chunk in chunks if chunk.get("arxiv_id")))

                    return {
                        "usage_metadata": response.get("usage_metadata", {}),
                        "answer": answer_text,
                        "sources": sources,
                        "confidence": "medium",
                        "citations": citations[:5],
                    }
            else:
                raise GeminiException("No response generated from Gemini")

        except Exception as e:
            logger.error(f"Error generating RAG answer: {e}")
            raise GeminiException(f"Failed to generate RAG answer: {e}")

    async def generate_rag_answer_stream(
        self,
        query: str,
        chunks: List[Dict[str, Any]],
        model: Optional[str] = None,
    ):
        """
        Generate a streaming RAG answer using retrieved chunks.

        Args:
            query: User's question
            chunks: Retrieved document chunks with metadata
            model: Model to use for generation

        Yields:
            Streaming response chunks with partial answers
        """
        try:
            # Create prompt for streaming (simpler than structured)
            prompt = self.prompt_builder.create_rag_prompt(query, chunks)

            # Stream the response
            async for chunk in self.generate_stream(
                model=model,
                prompt=prompt,
                temperature=1.0,
                top_p=0.9,
            ):
                yield chunk

        except Exception as e:
            logger.error(f"Error generating streaming RAG answer: {e}")
            raise GeminiException(f"Failed to generate streaming RAG answer: {e}")

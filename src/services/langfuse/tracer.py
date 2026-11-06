"""Simple, efficient Langfuse tracing utility for RAG pipeline."""

import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Dict, List

from .client import LangfuseTracer


class RAGTracer:
    """Clean, purpose-built tracer for RAG operations."""

    def __init__(self, tracer: LangfuseTracer):
        self.tracer = tracer

    @contextmanager
    def trace_request(self, user_id: str, query: str):
        """Main request trace context manager."""
        trace = None
        try:
            with self.tracer.trace_rag_request(
                query=query, user_id=user_id, session_id=f"session_{user_id}", metadata={"simplified_tracing": True}
            ) as trace:
                yield trace
        finally:
            # The SDK batches trace export; flushing here blocks the request loop.
            pass

    @contextmanager
    def trace_embedding(self, trace, query: str):
        """Query embedding operation with timing."""
        start_time = time.time()
        span = self.tracer.create_span(
            trace=trace, name="query_embedding", input_data={"query": query, "query_length": len(query)}
        )
        try:
            yield span
        finally:
            duration = time.time() - start_time
            if span:
                self.tracer.update_span(span=span, output={"embedding_duration_ms": round(duration * 1000, 2)})
                span.end()

    @contextmanager
    def trace_search(self, trace, query: str, top_k: int):
        """Search operation with timing."""
        span = self.tracer.create_span(trace=trace, name="search_retrieval", input_data={"query": query, "top_k": top_k})
        try:
            yield span
        finally:
            if span:
                span.end()

    def end_search(self, span, chunks: List[Dict], arxiv_ids: List[str], total_hits: int):
        """End search span with essential results."""
        if not span:
            return

        self.tracer.update_span(
            span=span,
            output={
                "chunks_returned": len(chunks),
                "unique_papers": len(set(arxiv_ids)),
                "total_hits": total_hits,
                "arxiv_ids": list(set(arxiv_ids)),
                "evidence_ids": [c.get("evidence_id") for c in chunks],
            },
        )

    @contextmanager
    def trace_prompt_construction(self, trace, chunks: List[Dict]):
        """Prompt building with timing."""
        span = self.tracer.create_span(trace=trace, name="prompt_construction", input_data={"chunk_count": len(chunks)})
        try:
            yield span
        finally:
            if span:
                span.end()

    def end_prompt(self, span, prompt: str):
        """End prompt span with final prompt."""
        if not span:
            return

        self.tracer.update_span(
            span=span,
            output={
                "prompt_length": len(prompt),
                # Don't duplicate the full prompt here since it's in llm_generation input
                "prompt_preview": prompt[:200] + "..." if len(prompt) > 200 else prompt,
            },
        )

    @contextmanager
    def trace_generation(self, trace, model: str, prompt: str):
        """LLM generation with timing."""
        span = trace.start_generation(name="llm_generation", model=model, input=prompt) if trace else None
        try:
            yield span
        finally:
            if span:
                span.end()

    def end_generation(self, span, response: str, model: str, usage=None):
        """End generation span with response."""
        if not span:
            return

        details = {}
        if usage:
            for name, keys in {
                "input": ("prompt_tokens", "input_tokens"),
                "output": ("completion_tokens", "output_tokens"),
                "total": ("total_tokens",),
            }.items():
                count = next((usage[key] for key in keys if key in usage), None)
                if isinstance(count, int):
                    details[name] = count
        update = {"output": response, "model": model}
        if details:
            update["usage_details"] = details
        span.update(**update)

    def mark_first_token(self, span):
        """Record when a streamed response first produces visible text."""
        if span:
            span.update(completion_start_time=datetime.now(timezone.utc))

    def end_request(self, trace, response: str, total_duration: float):
        """End main request trace."""
        if not trace:
            return

        try:
            trace.update(
                output={"answer": response, "total_duration_seconds": round(total_duration, 3), "response_length": len(response)}
            )
        except Exception:
            # Silently fail - don't break the request for tracing issues
            pass

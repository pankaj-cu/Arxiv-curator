"""Rewrite retrieval terms while retaining the original user question for answering."""

import logging
import time

from langchain_core.messages import HumanMessage
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field
from src.services.gemini.client import generation_error

from ..context import Context
from ..prompts import REWRITE_PROMPT
from ..state import AgentState

logger = logging.getLogger(__name__)


class QueryRewriteOutput(BaseModel):
    rewritten_query: str = Field(description="Improved query optimized for document retrieval")
    reasoning: str = Field(description="Brief explanation of the change")


async def ainvoke_rewrite_query_step(state: AgentState, runtime: Runtime[Context]) -> dict:
    original = state.get("original_query") or state["messages"][0].content
    started = time.perf_counter()
    span = None
    if runtime.context.langfuse_enabled and runtime.context.trace:
        span = runtime.context.langfuse_tracer.create_span(
            trace=runtime.context.trace,
            name="query_rewriting",
            input_data={"original_query": original, "attempt": state.get("retrieval_attempts", 0)},
            metadata={"node": "rewrite_query", "model": runtime.context.model_name},
        )
    try:
        llm = runtime.context.gemini_client.get_langchain_model(model=runtime.context.model_name, temperature=0.3)
        result = await llm.with_structured_output(QueryRewriteOutput).ainvoke(REWRITE_PROMPT.format(question=original))
        if not result or not isinstance(result.rewritten_query, str) or not result.rewritten_query.strip():
            raise ValueError("Empty rewritten query")
        rewritten = result.rewritten_query.strip()
        if span:
            runtime.context.langfuse_tracer.end_span(
                span,
                output={"rewritten_query": rewritten, "reasoning": result.reasoning},
                metadata={"execution_time_ms": (time.perf_counter() - started) * 1000},
            )
        return {"messages": [HumanMessage(content=rewritten)], "rewritten_query": rewritten}
    except Exception as exc:
        if span:
            runtime.context.langfuse_tracer.end_span(span, output={"error": "rewrite_failed"})
        logger.warning("Agent rewrite failed (%s)", type(exc).__name__)
        raise generation_error(exc) from None

"""Shared RAG workflow for JSON and SSE, with evidence and bounded failures."""

import asyncio
import json
import logging
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from src.dependencies import CacheDep, EmbeddingsDep, GeminiDep, LangfuseDep, OpenSearchDep
from src.exceptions import GeminiException, OpenSearchException
from src.schemas.api.ask import AskRequest, AskResponse
from src.services.async_io import run_search
from src.services.evidence import citation_report, prepare_evidence
from src.services.langfuse.tracer import RAGTracer

logger = logging.getLogger(__name__)
ask_router = APIRouter(tags=["ask"])
stream_router = APIRouter(tags=["stream"])
REQUEST_TIMEOUT = 90


async def _prepare_chunks_and_sources(request, search, embeddings, tracer, trace):
    vector = None
    if request.use_hybrid:
        with tracer.trace_embedding(trace, request.query) as span:
            try:
                async with asyncio.timeout(10):
                    vector = await embeddings.embed_query(request.query)
            except Exception as exc:
                logger.warning("Embedding fallback (%s)", type(exc).__name__)
                if span:
                    span.update(metadata={"fallback": True, "actual_mode": "bm25"})
    mode = "hybrid" if request.use_hybrid and vector is not None else "bm25"
    with tracer.trace_search(trace, request.query, request.top_k) as span:
        result = await run_search(
            search.search_unified,
            query=request.query,
            query_embedding=vector,
            size=request.top_k,
            categories=request.categories,
            use_hybrid=mode == "hybrid",
            min_score=0.0,
        )
        chunks = prepare_evidence(result.get("hits", []))
        tracer.end_search(span, chunks, [c.get("arxiv_id", "") for c in chunks], result.get("total", 0))
        if span:
            span.update(metadata={"actual_mode": mode, "evidence_ids": [c["evidence_id"] for c in chunks]})
    sources = list(dict.fromkeys(f"https://arxiv.org/pdf/{c['arxiv_id']}.pdf" for c in chunks if c.get("arxiv_id")))
    return chunks, sources, mode


def finalize_answer(query, answer, chunks, sources, mode, fallback=False, usage=None):
    report = citation_report(answer, chunks)
    abstained = answer.strip().startswith("[ABSTAIN]") or not chunks
    # Fail closed on fabricated labels or a factual answer lacking citations.
    # Semantic claim support remains explicitly unassessed; existence is not entailment.
    if report["invalid_citations"] or (not abstained and not report["citations"]):
        answer = "I couldn't produce an answer with valid passage citations. Please narrow the question or inspect the retrieved evidence."
        abstained = True
    else:
        answer = answer.replace("[ABSTAIN]", "", 1).strip() if abstained else answer
    return AskResponse(
        query=query,
        answer=answer,
        sources=sources,
        chunks_used=len(chunks),
        search_mode=mode,
        fallback=fallback,
        abstained=abstained,
        usage=usage or {},
        **report,
    )


async def rag_events(request, search, embeddings, gemini, langfuse, cache):
    tracer = RAGTracer(langfuse)
    started = time.perf_counter()
    async with asyncio.timeout(REQUEST_TIMEOUT):
        with tracer.trace_request("api_user", request.query) as trace:
            revision = None
            if cache:
                try:
                    corpus = await run_search(search.corpus_revision)
                    prompt_hash = gemini.prompt_builder.revision()
                    revision = f"{corpus}:{prompt_hash}"
                    cached = await cache.find_cached_response(request, revision)
                    if cached:
                        cached = cached.model_copy(
                            update={"cache_hit": True, "usage": {}, "trace_id": langfuse.get_trace_id(trace)}
                        )
                        if trace:
                            trace.update(
                                metadata={
                                    "cache_hit": True,
                                    "search_mode": cached.search_mode,
                                    "evidence_ids": cached.evidence_ids,
                                    "citation_status": cached.citation_status,
                                }
                            )
                        tracer.end_request(trace, cached.answer, time.perf_counter() - started)
                        yield {"done": True, **cached.model_dump()}
                        return
                except Exception as exc:
                    logger.warning("Cache bypass (%s)", type(exc).__name__)
                    revision = None
            chunks, sources, mode = await _prepare_chunks_and_sources(request, search, embeddings, tracer, trace)
            fallback = request.use_hybrid and mode == "bm25"
            yield {
                "sources": sources,
                "chunks_used": len(chunks),
                "search_mode": mode,
                "fallback": fallback,
                "citation_status": "pending",
            }
            answer, usage = "[ABSTAIN] No relevant evidence was found in the indexed papers.", {}
            if chunks:
                with tracer.trace_prompt_construction(trace, chunks) as span:
                    prompt = gemini.prompt_builder.create_rag_prompt(request.query, chunks)
                    tracer.end_prompt(span, prompt)
                with tracer.trace_generation(trace, request.model, prompt) as span:
                    answer = ""
                    completed = False
                    async for item in gemini.generate_stream(request.model, prompt):
                        text = item.get("response", "")
                        if text:
                            if not answer:
                                tracer.mark_first_token(span)
                            answer += text
                            yield {"chunk": text, "citation_status": "pending"}
                        if item.get("done"):
                            usage = item.get("usage_metadata", {})
                            completed = True
                    if not completed:
                        raise GeminiException("Generation stream ended before completion")
                    tracer.end_generation(span, answer, request.model, usage)
            result = finalize_answer(request.query, answer, chunks, sources, mode, fallback, usage)
            result.trace_id = langfuse.get_trace_id(trace)
            if trace:
                trace.update(
                    metadata={
                        "cache_hit": False,
                        "fallback": fallback,
                        "search_mode": mode,
                        "evidence_ids": result.evidence_ids,
                        "citation_status": result.citation_status,
                        "abstained": result.abstained,
                    }
                )
            tracer.end_request(trace, result.answer, time.perf_counter() - started)
            if cache and revision and not fallback and result.citation_status != "invalid":
                try:
                    await cache.store_response(request, result, revision)
                except Exception:
                    logger.warning("Cache write unavailable; returning completed answer")
            yield {"done": True, **result.model_dump()}


@ask_router.post("/ask", response_model=AskResponse)
async def ask_question(
    request: AskRequest,
    opensearch_client: OpenSearchDep,
    embeddings_service: EmbeddingsDep,
    gemini_client: GeminiDep,
    langfuse_tracer: LangfuseDep,
    cache_client: CacheDep,
):
    try:
        async for event in rag_events(
            request, opensearch_client, embeddings_service, gemini_client, langfuse_tracer, cache_client
        ):
            if event.get("done"):
                return AskResponse(**{k: v for k, v in event.items() if k != "done"})
    except OpenSearchException:
        raise HTTPException(503, "Search service unavailable") from None
    except TimeoutError:
        raise HTTPException(504, "Request deadline exceeded") from None
    except GeminiException as exc:
        raise HTTPException(429 if exc.provider_status == 429 else 502, "Generation service unavailable") from None


@stream_router.post("/stream")
async def ask_question_stream(
    request: AskRequest,
    opensearch_client: OpenSearchDep,
    embeddings_service: EmbeddingsDep,
    gemini_client: GeminiDep,
    langfuse_tracer: LangfuseDep,
    cache_client: CacheDep,
):
    async def events():
        try:
            async for event in rag_events(
                request, opensearch_client, embeddings_service, gemini_client, langfuse_tracer, cache_client
            ):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as exc:
            code = (
                "search_unavailable"
                if isinstance(exc, OpenSearchException)
                else "deadline_exceeded"
                if isinstance(exc, TimeoutError)
                else "generation_failed"
            )
            logger.warning("Stream failed (%s)", type(exc).__name__)
            yield f"data: {json.dumps({'error': code, 'terminal': True, 'provider_status': getattr(exc, 'provider_status', None)})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

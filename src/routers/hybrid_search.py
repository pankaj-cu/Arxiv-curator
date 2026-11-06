import asyncio
import logging

from fastapi import APIRouter, HTTPException, Query
from src.dependencies import EmbeddingsDep, OpenSearchDep
from src.exceptions import OpenSearchException
from src.schemas.api.search import HybridSearchRequest, SearchHit, SearchResponse
from src.services.async_io import run_search
from src.services.evidence import prepare_evidence

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/hybrid-search", tags=["hybrid-search"])


@router.get("/indexed-papers")
async def indexed_papers(opensearch_client: OpenSearchDep) -> dict:
    """Show what the RAG assistant can currently answer questions about."""
    try:
        papers = await run_search(opensearch_client.list_indexed_papers)
        return {"papers": papers, "count": len(papers)}
    except Exception as exc:
        logger.error("Could not list indexed papers: %s", exc)
        raise HTTPException(status_code=503, detail="Indexed papers are unavailable") from None


@router.get("/evidence/{evidence_id}")
async def inspect_evidence(
    evidence_id: str, opensearch_client: OpenSearchDep, arxiv_id: str = Query(min_length=1, max_length=80)
) -> dict:
    """Resolve a citation within one paper; stale/unknown identities return 404."""
    if len(evidence_id) != 27 or not evidence_id.startswith("ev_"):
        raise HTTPException(422, "Invalid evidence identity")
    try:
        chunks = await run_search(opensearch_client.get_chunks_by_paper, arxiv_id)
    except OpenSearchException:
        raise HTTPException(503, "Search service unavailable") from None
    for chunk in prepare_evidence(chunks):
        if chunk["evidence_id"] == evidence_id:
            return {k: v for k, v in chunk.items() if k != "embedding"}
    raise HTTPException(404, "Evidence is unavailable or has changed; retrieve the paper again")


@router.post("/", response_model=SearchResponse)
async def hybrid_search(
    request: HybridSearchRequest, opensearch_client: OpenSearchDep, embeddings_service: EmbeddingsDep
) -> SearchResponse:
    """
    Hybrid search endpoint supporting multiple search modes.
    """
    try:
        if not await run_search(opensearch_client.health_check):
            raise HTTPException(status_code=503, detail="Search service is currently unavailable")

        query_embedding = None
        if request.use_hybrid:
            try:
                async with asyncio.timeout(10):
                    query_embedding = await embeddings_service.embed_query(request.query)
                logger.info("Generated query embedding for hybrid search")
            except Exception as e:
                logger.warning(f"Failed to generate embeddings, falling back to BM25: {e}")
                query_embedding = None

        logger.info(f"Hybrid search: '{request.query}' (hybrid: {request.use_hybrid and query_embedding is not None})")

        results = await run_search(
            opensearch_client.search_unified,
            query=request.query,
            query_embedding=query_embedding,
            size=request.size,
            from_=request.from_,
            categories=request.categories,
            latest=request.latest_papers,
            use_hybrid=request.use_hybrid,
            min_score=request.min_score,
        )

        hits = []
        for hit in results.get("hits", []):
            hits.append(
                SearchHit(
                    arxiv_id=hit.get("arxiv_id", ""),
                    title=hit.get("title", ""),
                    authors=hit.get("authors"),
                    abstract=hit.get("abstract"),
                    published_date=hit.get("published_date"),
                    pdf_url=hit.get("pdf_url"),
                    score=hit.get("score", 0.0),
                    highlights=hit.get("highlights"),
                    chunk_text=hit.get("chunk_text"),
                    chunk_id=hit.get("chunk_id"),
                    section_name=hit.get("section_name"),
                )
            )

        search_response = SearchResponse(
            query=request.query,
            total=results.get("total", 0),
            hits=hits,
            size=request.size,
            **{"from": request.from_},
            search_mode="hybrid" if (request.use_hybrid and query_embedding) else "bm25",
        )

        logger.info(f"Search completed: {search_response.total} results returned")
        return search_response

    except OpenSearchException:
        raise HTTPException(status_code=503, detail="Search service unavailable") from None
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Hybrid search error: {e}")
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

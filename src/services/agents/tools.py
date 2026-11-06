import asyncio
import logging

from langchain_core.documents import Document
from langchain_core.tools import tool
from src.services.async_io import run_search
from src.services.embeddings.jina_client import JinaEmbeddingsClient
from src.services.evidence import prepare_evidence
from src.services.opensearch.client import OpenSearchClient

logger = logging.getLogger(__name__)


def create_retriever_tool(
    opensearch_client: OpenSearchClient,
    embeddings_client: JinaEmbeddingsClient,
    top_k: int = 3,
    use_hybrid: bool = True,
    categories: list[str] | None = None,
):
    """Create a retriever tool that wraps OpenSearch service.

    :param opensearch_client: Existing OpenSearch service
    :param embeddings_client: Existing Jina embeddings service
    :param top_k: Number of chunks to retrieve
    :param use_hybrid: Use hybrid search (BM25 + vector)
    :returns: LangChain tool for retrieving papers
    """

    @tool(response_format="content_and_artifact")
    async def retrieve_papers(query: str):
        """Search and return relevant arXiv research papers.

        Use this tool when the user asks about:
        - Machine learning concepts or techniques
        - Deep learning architectures
        - Natural language processing
        - Computer vision methods
        - AI research topics
        - Specific algorithms or models

        :param query: The search query describing what papers to find
        :returns: List of relevant paper excerpts with metadata
        """
        logger.info(f"Retrieving papers for query: {query[:100]}...")
        logger.debug(f"Search mode: {'hybrid' if use_hybrid else 'bm25'}, top_k: {top_k}")

        # Generate query embedding
        logger.debug("Generating query embedding")
        query_embedding = None
        if use_hybrid:
            try:
                async with asyncio.timeout(10):
                    query_embedding = await embeddings_client.embed_query(query)
            except Exception:
                logger.warning("Agent embedding fallback to BM25")
        logger.debug(f"Generated embedding with {len(query_embedding or [])} dimensions")

        # Search using OpenSearch
        logger.debug("Searching OpenSearch")
        search_results = await run_search(
            opensearch_client.search_unified,
            query=query,
            query_embedding=query_embedding,
            size=top_k,
            use_hybrid=use_hybrid and query_embedding is not None,
            categories=categories,
        )

        # Convert SearchHit to LangChain Document
        documents = []
        hits = search_results.get("hits", [])
        logger.info(f"Found {len(hits)} documents from OpenSearch")

        for hit in prepare_evidence(hits):
            doc = Document(
                page_content=hit["chunk_text"],
                metadata={
                    "evidence_id": hit["evidence_id"],
                    "chunk_id": hit.get("chunk_id"),
                    "chunk_index": hit.get("chunk_index"),
                    "label": hit["label"],
                    "arxiv_id": hit["arxiv_id"],
                    "title": hit.get("title", ""),
                    "authors": hit.get("authors", ""),
                    "score": hit.get("score", 0.0),
                    "source": f"https://arxiv.org/pdf/{hit['arxiv_id']}.pdf",
                    "section": hit.get("section_name", ""),
                    "search_mode": "hybrid" if use_hybrid and query_embedding is not None else "bm25",
                    "top_k": top_k,
                },
            )
            documents.append(doc)

        logger.debug(f"Converted {len(documents)} hits to LangChain Documents")
        logger.info(f"✓ Retrieved {len(documents)} papers successfully")

        content = "\n\n".join(
            f"[{doc.metadata['label']}] arXiv:{doc.metadata['arxiv_id']} {doc.page_content}" for doc in documents
        )
        return content, {
            "documents": documents,
            "search_mode": "hybrid" if use_hybrid and query_embedding is not None else "bm25",
            "fallback": use_hybrid and query_embedding is None,
            "query": query,
        }

    return retrieve_papers

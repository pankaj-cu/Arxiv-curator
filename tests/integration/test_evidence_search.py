"""Real OpenSearch contract check; creates and removes only uniquely named test resources."""

import os
import uuid

import pytest
from src.services.evidence import prepare_evidence
from src.services.opensearch.factory import make_opensearch_client_fresh
from src.services.opensearch.index_config_hybrid import HYBRID_RRF_PIPELINE

pytestmark = pytest.mark.skipif(os.getenv("RUN_SEARCH_INTEGRATION") != "1", reason="Explicit isolated OpenSearch integration job")


def test_real_hybrid_filters_and_evidence(monkeypatch):
    client = make_opensearch_client_fresh()
    name = "rag-test-evidence-" + uuid.uuid4().hex[:12]
    client.index_name = name
    pipeline = name + "-rrf"
    monkeypatch.setitem(HYBRID_RRF_PIPELINE, "id", pipeline)
    try:
        client.setup_indices()
        for i, category in enumerate(("cs.AI", "cs.LG")):
            client.client.index(
                index=name,
                id=str(i),
                body={
                    "arxiv_id": f"fixture{i}v1",
                    "chunk_index": 0,
                    "chunk_text": "Research benchmark evidence",
                    "title": "Fixture",
                    "categories": [category],
                    "embedding": [0.01] * 1024,
                },
                refresh=True,
            )
        result = client.search_unified("research benchmark", query_embedding=[0.01] * 1024, categories=["cs.AI"], size=3)
        assert len(result["hits"]) == 1
        assert result["hits"][0]["categories"] == ["cs.AI"]
        first = prepare_evidence(result["hits"])[0]
        looked_up = prepare_evidence(client.get_chunks_by_paper(first["arxiv_id"]))[0]
        assert first["evidence_id"] == looked_up["evidence_id"]
        assert not client.search_unified("research", query_embedding=[0.01] * 1024, categories=["absent"], size=3)["hits"]
        old_revision = client.corpus_revision()
        client.client.update(index=name, id="0", body={"doc": {"chunk_text": "Changed evidence"}}, refresh=True)
        assert old_revision != client.corpus_revision()
        assert first["evidence_id"] != prepare_evidence(client.get_chunks_by_paper(first["arxiv_id"]))[0]["evidence_id"]
    finally:
        if client.client.indices.exists(index=name):
            client.client.indices.delete(index=name)
        try:
            client.client.transport.perform_request("DELETE", "/_search/pipeline/" + pipeline)
        finally:
            client.client.close()

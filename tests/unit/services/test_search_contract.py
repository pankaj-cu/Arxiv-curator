from unittest.mock import MagicMock

import pytest
from src.exceptions import OpenSearchException
from src.services.opensearch.client import OpenSearchClient


def client():
    c = object.__new__(OpenSearchClient)
    c.client = MagicMock()
    c.index_name = "fixture"
    c.client.search.return_value = {
        "hits": {
            "total": {"value": 99},
            "hits": [{"_id": "a", "_score": 1.0, "_source": {"arxiv_id": "1", "chunk_text": "test"}}],
        }
    }
    return c


def test_category_constraint_applies_to_both_hybrid_branches():
    c = client()
    r = c.search_unified("query", [0.1], categories=["cs.AI"], size=1)
    queries = c.client.search.call_args.kwargs["body"]["query"]["hybrid"]["queries"]
    assert queries[0]["bool"]["filter"] == [{"terms": {"categories": ["cs.AI"]}}]
    assert queries[1]["bool"]["filter"] == [{"terms": {"categories": ["cs.AI"]}}]
    assert r["total"] == 99 and r["returned"] == 1


def test_transport_error_is_distinct_from_empty_search():
    c = client()
    c.client.search.side_effect = TimeoutError()
    with pytest.raises(OpenSearchException):
        c.search_unified("query")

import math

import pytest
from evals.metrics import percentile, retrieval_metrics


def test_metrics_hand_calculated():
    m = retrieval_metrics(["x", "y", "a"], {"a": 2, "b": 1}, 3)
    assert m["mrr"] == pytest.approx(1 / 3)
    assert m["recall"] == 0.5
    assert m["ndcg"] == pytest.approx((3 / math.log2(4)) / (3 + 1 / math.log2(3)))
    assert m["unjudged"] == 2


def test_perfect_duplicates_empty_and_cutoff():
    assert retrieval_metrics(["a", "a", "b"], {"a": 2, "b": 1}, 2)["ndcg"] == 1
    assert retrieval_metrics([], {"a": 1}, 3)["recall"] == 0
    assert retrieval_metrics(["a"], {}, 3)["recall"] is None
    assert retrieval_metrics(["b", "a"], {"a": 1}, 1)["mrr"] == 0
    assert percentile([1, 2, 3], 0.5) == 2

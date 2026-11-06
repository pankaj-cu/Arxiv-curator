import pytest
from evals.quality import summarize


def test_pending_is_not_a_perfect_score():
    report = summarize([{"reviewer": None}])
    assert report["reviewed"] == 0 and report["faithfulness"] is None


def test_reviewed_counts_and_invalid_denominators():
    row = {
        "reviewer": "human",
        "correct_facts": 1,
        "total_expected_facts": 2,
        "supported_claims": 2,
        "total_claims": 3,
        "supported_citations": 1,
        "total_citations": 2,
        "cited_factual_claims": 2,
        "abstention_correct": True,
    }
    report = summarize([row])
    assert report["fact_correctness"] == 0.5
    assert report["faithfulness"] == pytest.approx(2 / 3)
    with pytest.raises(ValueError):
        summarize([{**row, "correct_facts": 4}])

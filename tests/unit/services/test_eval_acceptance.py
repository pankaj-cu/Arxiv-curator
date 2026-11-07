import pytest
from evals.acceptance import assess


def inputs():
    policy = {
        "corpus_version": "v1",
        "execution_success_rate_min": 1,
        "non_abstaining_citation_validity_min": 1,
        "expected_absent_abstention_rate_min": 1,
        "retrieval_reference_floors": {"bm25": {"mrr": 0.5, "recall": 0.5, "ndcg": 0.5}},
    }
    questions = [
        {"id": "q1", "split": "heldout", "expected_abstention": False, "relevance": {"e1": 2}},
        {"id": "q2", "split": "heldout", "expected_abstention": True, "relevance": {}},
    ]
    rows = [
        {
            "question_id": "q1",
            "strategy": "bm25",
            "corpus_version": "v1",
            "ok": True,
            "ranked_evidence_ids": ["e1"],
            "answer": "Fact [E1]",
            "abstained": False,
            "citation_status": "valid",
        },
        {
            "question_id": "q2",
            "strategy": "bm25",
            "corpus_version": "v1",
            "ok": True,
            "ranked_evidence_ids": [],
            "answer": "Insufficient evidence",
            "abstained": True,
        },
    ]
    return policy, questions, rows


def test_complete_pilot_does_not_certify_semantic_quality():
    report = assess(*inputs())
    assert report["pilot_pass"] is True
    assert report["semantic_quality"] is None


def test_missing_answerable_case_counts_as_failure_and_zero_retrieval():
    policy, questions, rows = inputs()
    report = assess(policy, questions, rows[1:])["strategies"]["bm25"]
    assert report["execution_success_rate"] == 0.5
    assert report["retrieval_at_10"] == {"mrr": 0, "recall": 0, "ndcg": 0}
    assert report["missing_question_ids"] == ["q1"]
    assert report["gates"]["citation_identity"] is None
    assert report["pilot_pass"] is False


def test_failed_case_cannot_use_its_stale_ranking():
    policy, questions, rows = inputs()
    rows[0]["ok"] = False
    report = assess(policy, questions, rows)["strategies"]["bm25"]
    assert report["retrieval_at_10"]["recall"] == 0
    assert report["failed_question_ids"] == ["q1"]


@pytest.mark.parametrize("change", ["duplicate", "wrong_split", "wrong_corpus"])
def test_invalid_comparisons_rejected(change):
    policy, questions, rows = inputs()
    if change == "duplicate":
        rows.append(rows[0])
    elif change == "wrong_split":
        questions[0]["split"] = "dev"
    else:
        rows[0]["corpus_version"] = "other"
    with pytest.raises(ValueError):
        assess(policy, questions, rows)

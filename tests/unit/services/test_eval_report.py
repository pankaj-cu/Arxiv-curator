import json

import pytest
from evals.report import combine


def test_failed_attempts_survive_successful_recheck(tmp_path):
    rows = [
        {
            "question_id": "q1",
            "strategy": "agentic",
            "corpus_version": "v1",
            "review_status": "draft",
            "expected_abstention": False,
            "latency_seconds": 1,
            "ok": False,
        },
        {
            "question_id": "q1",
            "strategy": "agentic",
            "corpus_version": "v1",
            "review_status": "draft",
            "expected_abstention": False,
            "latency_seconds": 2,
            "ok": True,
            "retrieval": {"10": {"mrr": 1, "recall": 1, "ndcg": 1}},
        },
    ]
    path = tmp_path / "results.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    s = combine([path])["strategies"]["agentic"]
    assert s["questions"] == 1 and s["attempts"] == 2 and s["failed_attempts"] == 1 and s["final_failures"] == 0
    assert s["retrieval"]["10"]["mrr"] == 1 and s["cost_usd"] is None


def test_mixed_corpora_cannot_be_combined(tmp_path):
    path = tmp_path / "results.jsonl"
    path.write_text("\n".join(json.dumps({"corpus_version": v}) for v in ("a", "b")))
    with pytest.raises(ValueError, match="different corpora"):
        combine([path])

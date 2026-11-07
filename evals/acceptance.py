"""Apply a predeclared pilot policy without inventing human quality judgments."""

import argparse
import hashlib
import json
from pathlib import Path

from evals.metrics import retrieval_metrics


def assess(policy, questions, results):
    expected = {q["id"]: q for q in questions if q["split"] == "heldout"}
    if not expected:
        raise ValueError("Held-out questions are required")
    seen = set()
    for row in results:
        key = (row["strategy"], row["question_id"])
        if key in seen or row["question_id"] not in expected:
            raise ValueError("Duplicate attempt or non-held-out question")
        if row.get("corpus_version") != policy["corpus_version"]:
            raise ValueError("Corpus differs from the declared policy")
        if row["strategy"] not in policy["retrieval_reference_floors"]:
            raise ValueError("Unexpected strategy")
        seen.add(key)
    strategies = {}
    for strategy, floors in policy["retrieval_reference_floors"].items():
        rows = {r["question_id"]: r for r in results if r["strategy"] == strategy}
        good = [r for r in rows.values() if r["ok"]]
        success_rate = len(good) / len(expected)
        answerable = [q for q in expected.values() if not q["expected_abstention"]]
        scores = []
        for q in answerable:
            row = rows.get(q["id"], {})
            ranked = row.get("ranked_evidence_ids", []) if row.get("ok") else []
            scores.append(retrieval_metrics(ranked, q["relevance"], 10))
        metrics = {m: sum(s[m] for s in scores) / len(scores) if scores else None for m in ("mrr", "recall", "ndcg")}
        factual = [r for r in good if r.get("answer") and not r.get("abstained")]
        valid = sum(r.get("citation_status") == "valid" and not r.get("invalid_citations") for r in factual)
        citation_rate = valid / len(factual) if factual else None
        absent = [q for q in expected.values() if q["expected_abstention"]]
        abstained = sum(bool(rows.get(q["id"], {}).get("ok") and rows[q["id"]].get("abstained")) for q in absent)
        abstention_rate = abstained / len(absent) if absent else None
        gates = {
            "execution": success_rate >= policy["execution_success_rate_min"],
            "citation_identity": citation_rate >= policy["non_abstaining_citation_validity_min"]
            if citation_rate is not None
            else None,
            "absent_abstention": abstention_rate >= policy["expected_absent_abstention_rate_min"]
            if abstention_rate is not None
            else None,
            **{m: metrics[m] >= floors[m] if metrics[m] is not None else None for m in metrics},
        }
        strategies[strategy] = {
            "expected_questions": len(expected),
            "attempted": len(rows),
            "successful": len(good),
            "missing_question_ids": sorted(set(expected) - set(rows)),
            "failed_question_ids": sorted(r["question_id"] for r in rows.values() if not r["ok"]),
            "execution_success_rate": success_rate,
            "answerable_denominator": len(answerable),
            "retrieval_at_10": metrics,
            "non_abstaining_answers": len(factual),
            "citation_identity_rate": citation_rate,
            "expected_absent_count": len(absent),
            "attempted_absent_count": sum(q["id"] in rows for q in absent),
            "absent_abstention_rate": abstention_rate,
            "gates": gates,
            "pilot_pass": all(v is True for v in gates.values()),
        }
    return {
        "status": "assumption-based pilot; semantic quality not certified",
        "strategies": strategies,
        "pilot_pass": all(s["pilot_pass"] for s in strategies.values()),
        "semantic_quality": None,
        "note": "Missing or failed executions score zero retrieval and failure against the full planned denominator. Citation identity is not claim support. No retries are collapsed.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--questions", type=Path, default=Path("evals/questions.jsonl"))
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    policy = json.loads(args.policy.read_text())
    if hashlib.sha256(args.questions.read_bytes()).hexdigest() != policy["questions_sha256"]:
        raise ValueError("Questions changed after policy declaration")
    report = assess(
        policy,
        [json.loads(l) for l in args.questions.read_text().splitlines()],
        [json.loads(l) for l in args.results.read_text().splitlines()],
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))

"""Aggregate human judgments; never silently score unreviewed answers as correct."""

import argparse
import json
from pathlib import Path


def summarize(rows):
    approved = []
    for r in rows:
        if not r.get("reviewer"):
            continue
        for n, d in [
            ("correct_facts", "total_expected_facts"),
            ("supported_claims", "total_claims"),
            ("supported_citations", "total_citations"),
            ("cited_factual_claims", "total_claims"),
        ]:
            if not isinstance(r.get(n), int) or not isinstance(r.get(d), int) or not 0 <= r[n] <= r[d]:
                raise ValueError(f"Invalid reviewed counts: {n}/{d}")
        if not isinstance(r.get("abstention_correct"), bool):
            raise ValueError("Reviewed answer requires abstention judgment")
        approved.append(r)

    def ratio(n, d):
        total = sum(r[d] for r in approved)
        return sum(r[n] for r in approved) / total if total else None

    return {
        "reviewed": len(approved),
        "pending": len(rows) - len(approved),
        "fact_correctness": ratio("correct_facts", "total_expected_facts"),
        "faithfulness": ratio("supported_claims", "total_claims"),
        "citation_support_precision": ratio("supported_citations", "total_citations"),
        "citation_completeness": ratio("cited_factual_claims", "total_claims"),
        "abstention_decision_accuracy": sum(r["abstention_correct"] for r in approved) / len(approved) if approved else None,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("reviews", type=Path)
    a = p.parse_args()
    print(json.dumps(summarize([json.loads(l) for l in a.reviews.read_text().splitlines()]), indent=2))

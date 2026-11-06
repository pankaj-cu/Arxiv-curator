"""Combine runs without discarding failed attempts; latest attempt supplies each final ranking."""

import argparse
import json
from pathlib import Path

from evals.metrics import percentile


def combine(paths):
    attempts = [json.loads(line) for path in paths for line in path.read_text().splitlines()]
    versions = {r.get("corpus_version") for r in attempts if r.get("corpus_version")}
    if len(versions) > 1:
        raise ValueError("Cannot combine different corpora")
    latest = {(r["question_id"], r["strategy"]): r for r in attempts}
    summary = {
        "provisional": any(r.get("review_status") != "approved" for r in attempts),
        "corpus_version": next(iter(versions), None),
        "quality": "Awaiting human review; citation identity does not establish claim support",
        "attempts": len(attempts),
        "strategies": {},
    }
    for strategy in sorted({r["strategy"] for r in attempts}):
        all_rows = [r for r in attempts if r["strategy"] == strategy]
        rows = [r for r in latest.values() if r["strategy"] == strategy]
        answerable = [r for r in rows if not r["expected_abstention"]]
        stats = {
            "questions": len(rows),
            "attempts": len(all_rows),
            "failed_attempts": sum(not r["ok"] for r in all_rows),
            "final_failures": sum(not r["ok"] for r in rows),
            "unanswerable_questions": len(rows) - len(answerable),
            "p50_seconds_all_attempts": percentile([r["latency_seconds"] for r in all_rows], 0.5),
            "p95_seconds_all_attempts": percentile([r["latency_seconds"] for r in all_rows], 0.95),
            "small_latency_sample": len(all_rows) < 100,
            "retrieval": {},
            "cost_usd": None,
            "citation_validity_rate": None,
        }
        with_answers = [r for r in rows if r.get("answer") and not r.get("abstained")]
        if with_answers:
            stats["citation_validity_rate"] = sum(r.get("citation_status") == "valid" for r in with_answers) / len(with_answers)
        for k in ("1", "3", "5", "10"):
            applicable = [r for r in answerable if not r["ok"] or k in r.get("retrieval", {})]
            if not applicable:
                continue
            stats["retrieval"][k] = {
                "answerable_count": len(applicable),
                **{
                    metric: sum(r.get("retrieval", {}).get(k, {}).get(metric, 0) or 0 for r in applicable) / len(applicable)
                    for metric in ("mrr", "recall", "ndcg")
                },
            }
        known_costs = [r.get("cost_usd") for r in all_rows]
        if all(c is not None for c in known_costs):
            stats["cost_usd"] = sum(known_costs)
        summary["strategies"][strategy] = stats
    return summary


def markdown(summary):
    lines = [
        "# Provisional strategy comparison",
        "",
        "All labels require human review. Failures are retained; repeated questions use their latest attempt for final ranking metrics.",
        "",
        "| Strategy | Questions | Failed attempts / attempts | MRR@10 | Recall@10 | nDCG@10 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for strategy, s in summary["strategies"].items():
        m = s["retrieval"].get("10", {})

        def f(k):
            return f"{m[k]:.3f}" if k in m else "unavailable"

        lines.append(
            f"| {strategy} | {s['questions']} | {s['failed_attempts']} / {s['attempts']} | {f('mrr')} | {f('recall')} | {f('ndcg')} |"
        )
    lines.extend(
        [
            "",
            "Partial relevance judgments can penalize useful unjudged passages. Compare denominators before comparing strategies. Human correctness, faithfulness, citation support, and abstention scores remain unknown. Dollar cost is unknown without configured token rates and complete usage.",
        ]
    )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("runs", nargs="+", type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    s = combine(a.runs)
    a.output.mkdir(parents=True, exist_ok=True)
    (a.output / "comparison.json").write_text(json.dumps(s, indent=2))
    (a.output / "comparison.md").write_text(markdown(s))

"""Build a readable source-and-answer review sheet; never approves labels automatically."""

import argparse
import json
from pathlib import Path

from evals.dataset import load_dataset


def sheet(corpus, questions, output, results=None, split="dev"):
    manifest, rows, qs = load_dataset(corpus, questions, True, split)
    evidence = {r["evidence_id"]: r for r in rows}
    answers = [json.loads(l) for l in results.read_text().splitlines()] if results else []
    lines = [
        "# Evidence review worksheet",
        "",
        f"Corpus: `{manifest['version']}`",
        "",
        "Draft labels. Check each fact against its passages, add overlooked relevant passages, then record a reviewer. Never approve from model output alone.",
        "",
    ]
    for q in qs:
        lines.extend(
            [
                f"## {q['id']}: {q['question']}",
                "",
                f"Split: {q['split']}; kind: {q['kind']}; expected abstention: {q['expected_abstention']}",
                "",
            ]
        )
        lines.extend("- [ ] " + fact for fact in q["expected_facts"])
        lines.extend(["", "Review rationale: " + q["review_notes"], ""])
        ids = set(q["relevance"])
        for answer in answers:
            if answer["question_id"] != q["id"]:
                continue
            lines.extend(
                [f"### {answer['strategy']}", "", answer.get("answer", "Failure: " + answer.get("error", "unknown")), ""]
            )
            ids.update(answer.get("ranked_evidence_ids", []))
        for eid in sorted(ids):
            row = evidence[eid]
            lines.extend(
                [
                    f"### {eid}",
                    "",
                    f"{row.get('title', '')} · arXiv:{row['arxiv_id']} · chunk {row.get('chunk_index')}",
                    "",
                    row["chunk_text"],
                    "",
                ]
            )
        lines.extend(
            [
                "- [ ] Facts and citation support checked",
                "- [ ] Missing relevant passages added",
                "- [ ] Abstention rationale checked",
                "",
                "Reviewer: __________",
                "",
            ]
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--corpus", type=Path, default=Path("evals/local/corpus"))
    p.add_argument("--questions", type=Path, default=Path("evals/questions.jsonl"))
    p.add_argument("--results", type=Path)
    p.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    sheet(a.corpus, a.questions, a.output, a.results, a.split)

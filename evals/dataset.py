import hashlib
import json
from pathlib import Path

from src.services.evidence import evidence_id


def load_dataset(corpus_dir, questions_path, include_draft=False, split="dev"):
    path = Path(corpus_dir)
    content = (path / "corpus.jsonl").read_bytes()
    manifest = json.loads((path / "manifest.json").read_text())
    if hashlib.sha256(content).hexdigest() != manifest["version"]:
        raise ValueError("Corpus checksum mismatch")
    rows = [json.loads(line) for line in content.splitlines()]
    evidence = {r["evidence_id"]: r for r in rows}
    if len(evidence) != len(rows) or any(evidence_id(r) != r["evidence_id"] for r in rows):
        raise ValueError("Duplicate or invalid evidence identities")
    questions = [json.loads(line) for line in Path(questions_path).read_text().splitlines() if line.strip()]
    if len({q["id"] for q in questions}) != len(questions) or len({q["question"] for q in questions}) != len(questions):
        raise ValueError("Duplicate questions")
    for q in questions:
        if q["corpus_version"] != manifest["version"]:
            raise ValueError("Question corpus version mismatch")
        if any(e not in evidence or grade not in (0, 1, 2) for e, grade in q["relevance"].items()):
            raise ValueError("Invalid relevance judgment")
        if not q["expected_abstention"] and not any(g > 0 for g in q["relevance"].values()):
            raise ValueError("Answerable question lacks evidence")
        if q["review_status"] == "approved" and not q.get("reviewer"):
            raise ValueError("Approval requires reviewer")
    return (
        manifest,
        rows,
        [q for q in questions if (split == "all" or q["split"] == split) and (include_draft or q["review_status"] == "approved")],
    )

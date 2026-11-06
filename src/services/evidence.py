"""Stable passage identity and citation validity (not semantic verification)."""

import hashlib
import json
import re

POLICY_VERSION = "evidence-v1"
MARKER = re.compile(r"\[E(\d+)\]")


def evidence_id(chunk: dict) -> str:
    identity = [
        POLICY_VERSION,
        chunk.get("arxiv_id", ""),
        chunk.get("chunk_index"),
        chunk.get("chunk_text", chunk.get("content", "")),
    ]
    return "ev_" + hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()[:24]


def prepare_evidence(chunks: list[dict]) -> list[dict]:
    result = []
    seen = set()
    for chunk in chunks:
        eid = evidence_id(chunk)
        if eid in seen:
            continue
        seen.add(eid)
        result.append({**chunk, "evidence_id": eid, "label": f"E{len(result) + 1}"})
    return result


def citation_report(answer: str, chunks: list[dict]) -> dict:
    """Resolve labels only to this answer's context. Never claim entailment."""
    evidence = prepare_evidence(chunks)
    labels = {c["label"]: c for c in evidence}
    mentioned = list(dict.fromkeys(f"E{n}" for n in MARKER.findall(answer)))
    invalid = [label for label in mentioned if label not in labels]
    citations = []
    for label in mentioned:
        if label not in labels:
            continue
        c = labels[label]
        citations.append(
            {
                "label": label,
                "evidence_id": c["evidence_id"],
                "chunk_id": c.get("chunk_id"),
                "arxiv_id": c.get("arxiv_id", ""),
                "title": c.get("title", ""),
                "excerpt": c.get("chunk_text", ""),
                "section": c.get("section_title", c.get("section_name")),
                "source": f"https://arxiv.org/pdf/{c.get('arxiv_id', '')}.pdf",
                "validity": "valid",
                "support": "not_assessed",
            }
        )
    return {
        "citations": citations,
        "invalid_citations": invalid,
        "citation_status": "invalid" if invalid else "valid" if citations else "uncited",
        "evidence_ids": [c["evidence_id"] for c in evidence],
        "evidence_scores": [c.get("score") for c in evidence],
    }

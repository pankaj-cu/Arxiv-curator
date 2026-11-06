import hashlib
import json

import pytest
from evals.dataset import load_dataset
from src.services.evidence import evidence_id


def fixture(tmp_path):
    row = {"arxiv_id": "1v1", "chunk_index": 0, "chunk_text": "evidence"}
    row["evidence_id"] = evidence_id(row)
    content = json.dumps(row) + "\n"
    version = hashlib.sha256(content.encode()).hexdigest()
    (tmp_path / "corpus.jsonl").write_text(content)
    (tmp_path / "manifest.json").write_text(json.dumps({"version": version}))
    q = {
        "id": "q1",
        "question": "question",
        "corpus_version": version,
        "relevance": {row["evidence_id"]: 2},
        "expected_abstention": False,
        "review_status": "draft",
        "split": "dev",
    }
    questions = tmp_path / "questions.jsonl"
    questions.write_text(json.dumps(q) + "\n")
    return questions, q


def test_drafts_require_explicit_opt_in(tmp_path):
    p, q = fixture(tmp_path)
    assert load_dataset(tmp_path, p)[2] == []
    assert len(load_dataset(tmp_path, p, True)[2]) == 1


@pytest.mark.parametrize(
    "change", ["checksum", "identity", "duplicate", "unknown_evidence", "grade", "version", "reviewer", "no_evidence"]
)
def test_invalid_dataset_is_rejected(tmp_path, change):
    p, q = fixture(tmp_path)
    if change == "checksum":
        (tmp_path / "corpus.jsonl").write_text("changed")
    elif change == "identity":
        content = json.dumps({"evidence_id": "wrong"}) + "\n"
        (tmp_path / "corpus.jsonl").write_text(content)
        (tmp_path / "manifest.json").write_text(json.dumps({"version": hashlib.sha256(content.encode()).hexdigest()}))
    elif change == "unknown_evidence":
        q["relevance"] = {"missing": 2}
    elif change == "grade":
        q["relevance"] = {next(iter(q["relevance"])): 3}
    elif change == "version":
        q["corpus_version"] = "wrong"
    elif change == "reviewer":
        q["review_status"] = "approved"
    elif change == "no_evidence":
        q["relevance"] = {}
    p.write_text(json.dumps(q) + "\n" + (json.dumps(q) + "\n" if change == "duplicate" else ""))
    with pytest.raises(ValueError):
        load_dataset(tmp_path, p, True)

from src.services.evidence import citation_report, evidence_id


def test_stable_identity_tracks_content_and_version():
    c = {"arxiv_id": "1v1", "chunk_index": 0, "chunk_text": "evidence"}
    assert evidence_id(c) == evidence_id({**c, "chunk_id": "new-index-id"})
    assert evidence_id(c) != evidence_id({**c, "chunk_text": "changed"})
    assert evidence_id(c) != evidence_id({**c, "arxiv_id": "1v2"})


def test_validity_does_not_assert_support():
    c = {"arxiv_id": "1v1", "chunk_text": "Blue is a color."}
    report = citation_report("The moon is cheese [E1]. More [E1]. Fake [E99].", [c])
    assert len(report["citations"]) == 1
    assert report["citations"][0]["support"] == "not_assessed"
    assert report["invalid_citations"] == ["E99"]
    assert report["citation_status"] == "invalid"


def test_same_paper_different_chunks_keep_separate_citations():
    c = {"arxiv_id": "1v1", "chunk_text": "one"}
    report = citation_report("A [E1]. B [E2].", [c, {**c, "chunk_text": "two"}])
    assert len(report["citations"]) == 2
    assert len(set(report["evidence_ids"])) == 2

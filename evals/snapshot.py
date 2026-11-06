"""Export a bounded immutable corpus; never mutates the live index."""

import argparse
import hashlib
import json
from pathlib import Path

from opensearchpy.helpers import scan
from src.services.evidence import evidence_id
from src.services.opensearch.factory import make_opensearch_client


def export(destination: Path, max_papers=15, max_chunks=2000):
    client = make_opensearch_client()
    papers = client.list_indexed_papers(limit=max_papers)
    ids = sorted(p["arxiv_id"] for p in papers)
    if not ids:
        raise ValueError("Cannot evaluate an empty corpus")
    rows = []
    for hit in scan(client.client, index=client.index_name, query={"query": {"terms": {"arxiv_id": ids}}}, size=100):
        row = {**hit["_source"], "chunk_id": hit["_id"]}
        row["evidence_id"] = evidence_id(row)
        rows.append(row)
        if len(rows) > max_chunks:
            raise ValueError("Snapshot cap exceeded; reduce selected papers")
    rows.sort(key=lambda r: r["evidence_id"])
    payload = "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows)
    if len(payload.encode()) > 50_000_000:
        raise ValueError("Snapshot exceeds 50MB cap")
    digest = hashlib.sha256(payload.encode()).hexdigest()
    destination.mkdir(parents=True, exist_ok=False)
    (destination / "corpus.jsonl").write_text(payload)
    manifest = {
        "version": digest,
        "papers": papers,
        "chunks": len(rows),
        "source_index": client.index_name,
        "mapping": client.client.indices.get_mapping(index=client.index_name)[client.index_name]["mappings"],
        "settings": client.client.indices.get_settings(index=client.index_name)[client.index_name]["settings"]["index"],
    }
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps({"papers": len(ids), "chunks": len(rows), "bytes": len(payload), "version": digest}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("destination", type=Path)
    p.add_argument("--max-papers", type=int, default=15)
    args = p.parse_args()
    export(args.destination, args.max_papers)

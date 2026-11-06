"""Bounded live API smoke: one question twice, one stream, one agent request."""

import argparse
import asyncio
import json
import time
from pathlib import Path

import httpx


async def smoke(base):
    report = {}
    async with httpx.AsyncClient(timeout=95) as client:
        response = await client.get(base + "/health")
        response.raise_for_status()
        report["health"] = response.json()
        body = {"query": "How many tasks and suites does LIBERO-PeRM introduce?", "use_hybrid": False, "top_k": 3}
        for name in ("first_answer", "repeated_answer"):
            start = time.perf_counter()
            response = await client.post(base + "/ask", json=body)
            response.raise_for_status()
            data = response.json()
            assert data["citation_status"] == "valid" and not data["abstained"], data
            report[name] = {"seconds": time.perf_counter() - start, **data}
        assert report["repeated_answer"]["cache_hit"], "Second request must exercise the cache"
        citation = report["first_answer"]["citations"][0]
        evidence = await client.get(
            base + "/hybrid-search/evidence/" + citation["evidence_id"], params={"arxiv_id": citation["arxiv_id"]}
        )
        evidence.raise_for_status()
        assert evidence.json()["chunk_text"] == citation["excerpt"]
        report["evidence_lookup"] = "passed"
        started = time.perf_counter()
        first_text = None
        final = None
        async with client.stream(
            "POST", base + "/stream", json={"query": "What are Narrow Decision Models?", "top_k": 3}
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                item = json.loads(line[6:])
                if item.get("chunk") and first_text is None:
                    first_text = time.perf_counter() - started
                assert "error" not in item, item
                if item.get("done"):
                    final = item
        assert final and final["citation_status"] == "valid", final
        report["stream"] = {"seconds": time.perf_counter() - started, "first_text_seconds": first_text, **final}
        started = time.perf_counter()
        response = await client.post(base + "/ask-agentic", json=body)
        response.raise_for_status()
        data = response.json()
        assert data["citation_status"] == "valid" and data["retrieval_rounds"], data
        report["agent"] = {"seconds": time.perf_counter() - started, **data}
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:8000/api/v1")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    report = asyncio.run(smoke(args.base))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2))
    print(
        json.dumps(
            {
                k: {
                    f: v
                    for f, v in value.items()
                    if f in ("seconds", "first_text_seconds", "cache_hit", "citation_status", "trace_id", "status")
                }
                if isinstance(value, dict)
                else value
                for k, value in report.items()
            }
        )
    )

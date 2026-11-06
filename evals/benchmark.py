"""Bounded HTTP load probe. Failed requests remain in the report."""

import argparse
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals.metrics import percentile


def benchmark(url, payload, requests=100, concurrency=1):
    def call(_):
        start = time.perf_counter()
        try:
            req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as response:
                result = json.load(response)
                return {
                    "seconds": time.perf_counter() - start,
                    "ok": response.status == 200,
                    "returned": len(result.get("hits", [])),
                    "event_loop_lag_seconds": result.get("event_loop_lag_seconds"),
                }
        except Exception as exc:
            return {"seconds": time.perf_counter() - start, "ok": False, "error": type(exc).__name__}

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        rows = list(pool.map(call, range(requests)))
    elapsed = time.perf_counter() - start
    good = [r["seconds"] for r in rows if r["ok"]]
    return {
        "requests": requests,
        "concurrency": concurrency,
        "seconds": elapsed,
        "successes": len(good),
        "failures": requests - len(good),
        "successful_rps": len(good) / elapsed,
        "p50_seconds": percentile(good, 0.5),
        "p95_seconds": percentile(good, 0.95),
        "p95_sample_count": len(good),
        "all_attempts_p95_seconds": percentile([r["seconds"] for r in rows], 0.95),
        "workload": "closed-loop; request latency excludes time before a worker starts it",
        "event_loop_lag_p95_seconds": percentile(
            [r["event_loop_lag_seconds"] for r in rows if r.get("event_loop_lag_seconds") is not None], 0.95
        ),
        "results": rows,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8000/api/v1/hybrid-search/")
    p.add_argument("--requests", type=int, default=100)
    p.add_argument("--concurrency", type=int, default=1)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    if not 1 <= args.requests <= 1000 or not 1 <= args.concurrency <= 8:
        p.error("requests must be 1..1000 and concurrency 1..8")
    report = benchmark(
        args.url, {"query": "agent research benchmark", "size": 3, "use_hybrid": False}, args.requests, args.concurrency
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != "results"}))

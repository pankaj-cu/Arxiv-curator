"""Run bounded one/two-worker probes without changing the running application."""

import argparse
import json
import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from evals.benchmark import benchmark


def read(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.load(response)


def run(args):
    rows = []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    for workers in (1, 2):
        port = 8020 + workers
        base = f"http://127.0.0.1:{port}"
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "evals.probe_app:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--workers",
                str(workers),
                "--no-access-log",
                "--log-level",
                "error",
            ],
            start_new_session=True,
        )
        try:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError("Probe failed to start")
                try:
                    read(base + "/resources")
                    break
                except Exception:
                    time.sleep(0.1)
            else:
                raise TimeoutError("Probe startup deadline exceeded")
            for workload in ("blocking", "offload", "retrieval"):
                url = base + ("/api/v1/hybrid-search/" if workload == "retrieval" else "/controlled/" + workload)
                payload = {"query": "agent research benchmark", "size": 3, "use_hybrid": False}
                for concurrency in (1, 2, 4, 8):
                    benchmark(url, payload, requests=4, concurrency=concurrency)
                    for trial in range(args.trials):
                        resources_before = {r["pid"]: r for r in (read(base + "/resources") for _ in range(16))}
                        result = benchmark(url, payload, requests=args.requests, concurrency=concurrency)
                        resources_after = {r["pid"]: r for r in (read(base + "/resources") for _ in range(16))}
                        result.update(
                            workers=workers,
                            workload_name=workload,
                            trial=trial + 1,
                            resources_before=resources_before,
                            resources_after=resources_after,
                        )
                        rows.append(result)
                        args.output.write_text(json.dumps(rows, indent=2))
                        print(
                            json.dumps(
                                {k: v for k, v in result.items() if k not in ("results", "resources_before", "resources_after")}
                            ),
                            flush=True,
                        )
        finally:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--requests", type=int, default=100)
    p.add_argument("--trials", type=int, default=2)
    a = p.parse_args()
    if not 100 <= a.requests <= 200 or not 1 <= a.trials <= 3:
        p.error("requests 100..200, trials 1..3")
    if not os.getenv("EVAL_INDEX", "").startswith("rag-eval-"):
        p.error("Set EVAL_INDEX to the frozen evaluation index")
    run(a)

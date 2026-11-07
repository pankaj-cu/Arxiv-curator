# Evaluate retrieval, citations, and reliability

Use the running API image to avoid another full Python installation on the Codespace. Start the stack with `./scripts/start.sh`. Commands below run from the repository root; outputs under `evals/runs/` and the exact corpus under `evals/local/` are ignored by Git. The wrapper copies results back from the container. It does not rebuild images or clear Redis.

## 1. Run the regression tests

```bash
./scripts/test-container.sh -q
./scripts/test-container.sh --ingestion -q
```

The first run installs a small test toolset in `/tmp` inside each existing image. The API suite excludes two PDF/metadata test modules that require ingestion-only dependencies; the second command runs those modules in Airflow's image. Offline tests reject real network connections. CI runs the API/unit suite and an isolated OpenSearch integration job. Both jobs passed on pushed commit `14f0c74`; see [the automated follow-up](reports/completion/CHECKPOINT.md).

For a supported Python 3.12 environment outside Docker:

```bash
uv sync --frozen --no-dev --no-install-project
uv pip install pytest pytest-asyncio pytest-dotenv asgi-lifespan
uv run --no-sync ./scripts/test.sh -q
```

The integration test creates/removes its own unique index and search pipeline. It requires OpenSearch 2.19 with the RRF processor:

```bash
RUN_SEARCH_INTEGRATION=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  uv run --no-sync python -m pytest -p pytest_asyncio.plugin -p pytest_dotenv.plugin \
  tests/integration/test_evidence_search.py -q
```

## 2. Freeze the evidence

This Codespace already has the snapshot in `evals/local/corpus/`: 12 papers, 328 passages, about 6.2 MB including reusable embeddings. The version is recorded in `corpus_manifest.json`. Keep that directory to reproduce the recorded results. It is deliberately excluded from Git; a fresh clone needs the exact exported corpus as a separate artifact, or a new snapshot and matching labels. The committed manifest alone cannot reconstruct the text/embeddings.

On a new installation with indexed papers, export once to a new directory:

```bash
./scripts/evaluate.sh snapshot evals/local/corpus --max-papers 15
```

Snapshot export reads the live index and caps documents/bytes; it does not ingest PDFs or modify the index. It refuses to overwrite an existing snapshot. Different text, chunk positions, paper versions, or index contents can produce a new corpus version. Do not reuse the included question labels against a different version.

The evaluator creates `rag-eval-<version-prefix>`, verifies its version/count, and blocks writes. It never replaces the live index. Stable evidence IDs depend on paper version, chunk position, content, and identity-policy version; OpenSearch's internal document ID is retained separately.

## 3. Review the 30 draft questions

There are 20 development and 10 held-out questions. All labels are drafts with **partial** relevance judgments. They are useful for exercising the tooling, but the provisional metrics do not establish answer quality or a winning retrieval method. Multiple chunks can support the same fact; overlooking them penalizes a useful retrieval.

```bash
./scripts/evaluate.sh review --output evals/runs/label-review.md
```

Read the generated worksheet alongside `questions.jsonl`. Verify required facts, add all relevant passages and grades, check absent-question rationales, and record `reviewer` plus `review_status: approved` only after human review. See [REVIEW.md](REVIEW.md). The local worksheet already prepared for this Codespace is `evals/local/REVIEW_WORKSHEET.md`.

Keep held-out cases out of tuning. The existing split keeps direct paraphrase pairs together where applicable; different questions can share a paper. A subsequent assumption-based held-out pilot has now been run: retrieval completed, while generation stopped on a quota error. See [held-out results](reports/heldout/RESULTS.md). The split is consumed; do not describe it as untouched. Set and record numerical acceptance thresholds from reviewed development results before that final run.

## 4. Compare retrieval on the fixed corpus

Provisional development run with the draft labels:

```bash
./scripts/evaluate.sh run --include-draft --strategies bm25 hybrid \
  --split dev --limit 20 --k 10 --output evals/runs/retrieval-dev
```

BM25 uses no paid generation. Hybrid makes Jina query-embedding calls. Drop `--include-draft` for approved-label evaluation. The evaluator rejects checksum mismatches, unknown evidence IDs, duplicates, invalid grades, and answerable questions without evidence.

MRR uses the first grade-positive result; recall uses all positive judged IDs. nDCG uses `2^grade - 1` gains and `log2(rank + 1)` discounts. Rankings deduplicate evidence IDs before cutoff. Questions without positive judgments are excluded from these relevance metrics; evaluate their abstention separately. Reports count unjudged results and calculate paper coverage separately.

## 5. Run bounded generation and agent checks

```bash
./scripts/evaluate.sh run --include-draft --strategies bm25 hybrid agentic \
  --answers --allow-live --question-ids q01 q03 --limit 2 --k 3 \
  --max-live-questions 2 --max-live-calls 14 --max-seconds 120 \
  --output evals/runs/live-smoke
```

Generation is sequential, limited to 2,048 output tokens per call, with no SDK retries. Each request has a 90-second deadline. An agent can make up to five model calls with two retrieval attempts. `--max-live-calls` checks this conservative upper bound before starting. The run stops after a generation/agent failure and saves partial results. Its runtime budget is checked between requests, so a final in-flight request can extend beyond that budget by its request deadline. Rate limits and failed calls are real outcomes, not zero-cost successes.

The initial longer agent run hit a server error and a later 429. The follow-up completed all 20 development questions with successful latest attempts, retaining three failures across 23 total agent attempts. A q30 grading failure remains unexplained; its diagnostic rerun succeeded through a different guardrail path. See [the combined follow-up report](reports/completion/CHECKPOINT.md). Human quality review and held-out final evaluation are deferred; these execution results do not establish answer quality. Do not repeat retries to force a clean report.

Agent output includes every retrieval round and ordered final context. Final-context top-k metrics and cumulative evidence coverage are separate. Model usage includes guardrail, grading, rewriting, and answer calls where reported. Failed calls with missing usage remain unknown. Add `--input-rate` and `--output-rate` as dollars per million tokens using your current provider pricing if you want a generation-token cost estimate; embeddings and infrastructure are outside that estimate.

Each generation run produces `results.jsonl`, `summary.json`, and `review-template.jsonl`. Complete the review counts for correctness, faithfulness, citation support/completeness, and abstention; then:

```bash
./scripts/evaluate.sh quality evals/runs/live-smoke/review-template.jsonl
```

Unreviewed answers yield unknown quality scores. `[E1]` validity means the model received that passage; it does not mean every attached claim follows from it. For a readable answer/evidence sheet, pass `--results evals/runs/live-smoke/results.jsonl` to `review`.

After an agent development run at the same k (10), combine its results with retrieval results while retaining failed attempts:

```bash
./scripts/evaluate.sh report evals/runs/retrieval-dev/results.jsonl \
  evals/runs/agentic-dev/results.jsonl --output evals/runs/comparison
```

Compare the same question set and k when interpreting strategies; the command cannot make differently sampled runs equivalent. Use `run --summarize-existing` with the original arguments to rebuild a report without repeating provider calls.

## 6. Inspect citations and failures in the product

Ask an indexed-paper question in Gradio. Streaming text is provisional until the final event validates its labels. Expand an `[E1]` excerpt and compare the claim with the passage. Unknown labels cause the final answer to be withheld. Claim support remains `not_assessed` until reviewed.

API responses carry `evidence_ids`, `citations`, `citation_status`, `abstained`, `search_mode`, `fallback`, `cache_hit`, `usage`, and `trace_id`. Resolve a current passage at:

```text
GET /api/v1/hybrid-search/evidence/{evidence_id}?arxiv_id={versioned-paper-id}
```

Lookup reads up to 1,000 chunks from one paper. A changed/deleted identity returns 404. JSON search failures return 503; generation failures return 502, provider rate limits 429, and request deadlines 504. After SSE headers are sent, failures arrive as terminal error events with no successful `done`. Cache failures continue uncached; embedding failure switches to BM25 and reports the fallback.

Redis uses async I/O, no retries, a connection pool capped at 20, and socket/connect waits capped at two seconds. OpenSearch reads use four bounded offload slots per API worker because the installed client has no usable async transport. A cancelled caller stops waiting, while a running socket operation holds its slot until completion (transport timeout eight seconds).

## 7. Reproduce performance checks

```bash
./scripts/evaluate.sh benchmark --requests 100 --concurrency 4 \
  --output evals/runs/api-search-c4.json
./scripts/evaluate.sh matrix --output evals/runs/matrix.json
./scripts/evaluate.sh smoke --output evals/runs/api-smoke.json
```

The matrix launches temporary local probe servers with one/two workers on ports 8021/8022; it stops them afterward. It measures blocking versus offloaded 50 ms dependencies and real BM25 retrieval against the frozen index. There are two trials, 100 completions per cell, at concurrency 1/2/4/8. It does not change the real API worker count or invoke Gemini. The load generator is closed-loop: latency includes server queueing, but excludes time before a client worker starts a request. Each trial stores p50/p95, throughput, errors, controlled event-loop lag, and sampled per-worker CPU/max RSS. Individual worker samples are not whole-stack resource totals.

The live smoke invokes the normal API/cache/SSE/agent paths with a small number of calls; its timings are examples, not statistically reliable latency percentiles. Run it only after provider quota is available. Inspect its trace IDs in Langfuse. See [reports/VALIDATION.md](reports/VALIDATION.md) for recorded conditions, results, and remaining acceptance work.

## 8. Assess the held-out pilot without provider calls

The predeclared policy, incomplete live run, full retrieval results, and assessment are in [reports/heldout/RESULTS.md](reports/heldout/RESULTS.md). `python3 -m evals.acceptance` recomputes the policy screen from those artifacts, rejects duplicate/non-held-out attempts and corpus mismatches, checks the frozen dataset checksum, and counts missing/failed cases against the planned denominator. It does not invent semantic quality scores. Overall acceptance is not passed while generation remains incomplete.

## 9. Browser coverage and key-rotation continuation

Run `./scripts/test-browser.sh` to exercise the real Gradio browser journey with a controlled local backend. See [browser prerequisites and scope](../tests/browser/README.md). The fixture uses no `.env` credentials, sends no provider requests, and is cleaned up on exit.

[Continuation results](reports/heldout/continuation/RESULTS.md) preserve the new-key run separately: 16 additional cases completed, a further 429 stopped generation, and combined first-attempt coverage reached 26 successes, two failures, and two unattempted cases. The new key was verified but did not remove the observed quota constraint. Do not rerun the held-out suite wholesale or hide the earlier failures.

## 10. Completed held-out execution

The [7 November completion report](reports/heldout/completion-20261107/RESULTS.md) supersedes the earlier quota-limited coverage: all 30 combinations now have successful latest results. Full history retains 32 attempts including two failures; the separate latest-result view contains 30 rows. The pilot still falls below its development MRR references, and semantic scores are not fabricated from the user's qualitative confirmation. Recompute the offline policy screen with `evals.acceptance` using the report's exact command; do not rerun providers to regenerate reports.

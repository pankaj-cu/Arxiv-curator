# Implementation validation — updated 7 November 2026

Implementation is exercised locally; final quality acceptance remains pending. These results are specific to this Codespace, its warmed search index, and current provider access.

## Held-out execution complete — 7 November

[Completed held-out report](heldout/completion-20261107/RESULTS.md): all 30 strategy/question combinations have successful latest results, with 32 total attempts retaining two earlier quota failures. Citation identity and both expected-absent questions pass across all strategies on latest results. Recall@10 is 0.75 for each strategy; MRR remains below the frozen development references, so overall pilot acceptance is not declared. User qualitative review is confirmed; numerical semantic scores remain uncomputed. The following sections retain the earlier history.

## Real Telegram delivery verified

The user sent the XStack question to the running Telegram bot and confirmed receipt of the answer, E1/E2 citation excerpts, PDF links, and the claim-support disclaimer. API access logs independently show Telegram-originated search and answer requests both returned HTTP 200. See [delivery evidence](telegram-delivery.json). The separate search reply was not supplied by the user, so only its backend execution is independently verified. Delivery success does not certify semantic claim support.

## New-key continuation and broader coverage

[Latest continuation](heldout/continuation/RESULTS.md): 16 additional generation cases completed before another 429; first-attempt totals are 26 successful, two failed, two unattempted. Five controlled Gradio browser checks passed, plus a read-only live corpus-list check. A fresh 22-page PDF was parsed into stored text and 30 embedded/indexed passages; two oversized PDFs were policy-skipped. All original failures and partial results remain retained.

## Held-out pilot follow-up

[Held-out pilot](heldout/RESULTS.md): full BM25/hybrid retrieval completed for 10 questions. Generation stopped on Gemini quota after 10 successes and one failure. Acceptance remains incomplete. A typed SDK rate-limit classification bug was found and fixed with offline regression tests. This pilot used the user's review assumption; it does not certify semantic support.

## Latest follow-up

[Automated follow-up](completion/CHECKPOINT.md): 169 local checks passed again; both GitHub CI jobs passed; all 20 development agent questions now have successful latest attempts. Three failed agent attempts remain in the combined history, including an unexplained grading failure. Human quality review and held-out final acceptance are deferred by the user. The sections below preserve the earlier measurements and run history.

## Verification

- Offline API/unit suite: 153 passed on the final rerun; details are recorded in `final-tests.txt`. Offline network access is blocked by fixtures.
- PDF/parser and metadata unit checks in the ingestion image: 15 passed. These are unit checks, not a new end-to-end PDF ingestion run.
- Real OpenSearch integration: 1 passed, using a unique temporary index/pipeline that was removed afterward. Checked category exclusions, stable evidence lookup, changed text, and cache corpus revision.
- Live API smoke: health ok; uncached answer 1.373 s; repeated cache hit 0.073 s; passage lookup passed; uncached SSE first text 1.470 s, completion 2.084 s; agent completion 3.596 s. These single observations are not p95 estimates.
- Langfuse readback returned HTTP 200 for all three generated-request trace IDs, with 4, 5, and 22 observations respectively. Gradio received a live source update through its mounted code; renderer/stream contracts are unit-tested. No real Telegram message was sent.

## Retrieval and answer evaluation

Frozen corpus: 12 papers / 328 chunks; version `772b8bada459bec1b729d3efbe66b814ef5f4c7b83f371591a1e1c5a55536be7`. Runtime Python 3.12.15; Gemini model `gemini-3.5-flash-lite`; generation cap 2,048 output tokens/call; SDK retries disabled. Development labels are draft and partial. Held-out generation/retrieval evaluation was not run.

BM25 and hybrid each completed all 20 development questions. Agent evaluation attempted 15 unique development questions across 16 attempts: a server failure was rechecked successfully, and a later provider 429 stopped the continuation. The failed attempt is retained and five cases remain unattempted. See `development/comparison.md`; its denominators differ, so it does not establish a strategy winner.

Some live answers abstained on answerable questions despite valid execution. That is a retrieval/answer-quality finding, not a passing quality score. Citation validity only verifies supplied identities; semantic support remains `not_assessed`. Human correctness, faithfulness, citation-support precision/completeness, and abstention accuracy remain unknown pending review. Dollar cost is unknown without configured current rates; failed-call usage can also be incomplete.

## Performance

The original real-API BM25 baseline used 100 requests, concurrency four, two workers: p50 205 ms, p95 412 ms, 18.48 successful requests/s. The after-change run used the same endpoint/query/count/concurrency and two workers: p50 70 ms, p95 160 ms, 49.21 successful requests/s. Both had zero failures. Warming, time, and shared-stack load were not controlled, so the difference cannot be attributed solely to the code changes.

The controlled comparison isolates blocking versus thread offload for the same 50 ms synchronous dependency. The matrix also exercises real BM25 against the frozen index. Each cell has two trials of 100 requests; 48 trials / 4,800 requests completed without failures. P95 ranges below are trial ranges, not a pooled percentile.

| Workload | Workers | Concurrency | p95 range (ms) | Throughput range (requests/s) |
| --- | --- | --- | --- | --- |
| blocking | 1 | 1 | 57.2–57.3 | 17.7–17.7 |
| blocking | 1 | 2 | 102.7–102.7 | 19.5–19.6 |
| blocking | 1 | 4 | 253.6–253.6 | 19.7–19.7 |
| blocking | 1 | 8 | 408.3–409.5 | 19.6–19.6 |
| blocking | 2 | 1 | 57.0–57.2 | 17.7–17.7 |
| blocking | 2 | 2 | 102.2–102.6 | 32.5–33.6 |
| blocking | 2 | 4 | 154.2–170.9 | 38.4–38.5 |
| blocking | 2 | 8 | 255.0–258.9 | 38.4–39.1 |
| offload | 1 | 1 | 52.3–54.7 | 19.2–19.4 |
| offload | 1 | 2 | 53.2–53.4 | 38.2–38.2 |
| offload | 1 | 4 | 53.9–54.1 | 75.5–76.5 |
| offload | 1 | 8 | 102.3–103.4 | 78.5–78.7 |
| offload | 2 | 1 | 52.1–52.1 | 19.3–19.3 |
| offload | 2 | 2 | 52.8–52.9 | 38.3–38.4 |
| offload | 2 | 4 | 53.5–54.6 | 76.2–76.5 |
| offload | 2 | 8 | 98.6–101.4 | 103.4–129.2 |
| retrieval | 1 | 1 | 49.6–52.3 | 26.7–27.0 |
| retrieval | 1 | 2 | 59.9–70.8 | 43.0–43.2 |
| retrieval | 1 | 4 | 85.8–118.9 | 56.2–63.9 |
| retrieval | 1 | 8 | 161.7–221.3 | 55.6–66.7 |
| retrieval | 2 | 1 | 43.3–48.6 | 28.2–30.1 |
| retrieval | 2 | 2 | 56.6–67.1 | 44.2–49.6 |
| retrieval | 2 | 4 | 101.3–124.5 | 51.7–57.7 |
| retrieval | 2 | 8 | 175.8–214.3 | 60.0–64.9 |

With one worker/concurrency four, controlled p95 fell from about 254 ms to 54 ms and throughput rose from about 20 to 76 requests/s. Controlled event-loop lag p95 fell from about 96 ms to below 1 ms. This demonstrates overlapping waits; it is not a claim about Gemini speed.

Load is closed-loop: measured latency includes server queueing but excludes time before a load-generator worker begins a request. Real-retrieval probes use no answer cache or generation. Resource samples in `final-matrix.json` contain per-worker CPU/max RSS; whole-stack post-run sampling showed roughly 5.5 GiB of container memory in use. The full stack stayed running. Disk headroom remained about 2.6 GiB; no image rebuild or live-volume deletion was used.

## Compatibility and remaining acceptance

The installed OpenSearch client exposes no usable async transport, so API reads use four bounded thread slots per worker. Cancellation leaves active socket work holding its slot until completion. The nmslib index does not support inline efficient vector filtering, and this OpenSearch version rejects top-level hybrid filters. The fix filters the keyword and vector branches separately. Boolean vector filtering can underfill top-k; no live index migration was performed. See the [OpenSearch filtering documentation](https://docs.opensearch.org/latest/vector-search/filter-search-knn/index/).

Before final quality acceptance: human-review the 30 labels and generated answers, broaden relevance coverage, complete the paused agent development cases within quota, set numerical development-based acceptance thresholds, and run the held-out set once. CI configuration is prepared but its GitHub execution is unverified until pushed. The live service smoke did not trigger fresh arXiv/PDF ingestion or send a Telegram message.

Commands and failure reproduction are documented in `evals/README.md`. Historical failures remain in the local raw results; compact comparison results are committed as reviewable artifacts only when the user chooses to commit.

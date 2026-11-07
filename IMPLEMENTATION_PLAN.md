# RAG quality, citations, and reliability implementation plan

Status: implementation delivered; held-out execution completed on 2026-11-07 (30/30 successful latest cases, 32 total attempts retaining two quota failures). Qualitative review is user-confirmed; the pilot MRR reference remains unmet and an earlier grading failure remains unexplained. Implementation through `14f0c74` is pushed; subsequent fixes/tests/reports remain local.

See [the automated follow-up](evals/reports/completion/CHECKPOINT.md) for the latest test results, CI verification, and unresolved limitations. Human review was initially deferred; the user later requested an assumed-review scenario for the held-out pilot. Actual semantic scores remain unknown.

## Held-out execution completion — 7 November 2026

[Completed evaluation](evals/reports/heldout/completion-20261107/RESULTS.md): the four outstanding cases succeeded. All 30 combinations now have successful latest results; the two earlier quota failures remain recorded. Citation-identity and expected-absent abstention checks pass on latest results. Each strategy remains below its development MRR reference, so the declared pilot screen is not passed. The updates below preserve the earlier run history.

## Held-out pilot update

At the user's instruction, proceeded using an assumed-review scenario. [Held-out results](evals/reports/heldout/RESULTS.md): all 10 questions completed BM25/hybrid retrieval; generation stopped after 10 successes and a Gemini rate-limit failure (11 of 30 planned cases attempted). Acceptance is not passed. Labels and semantic scores were not fabricated. The split is now consumed. Fixed SDK typed-rate-limit classification with offline regression coverage; remaining live generation requires quota.

## Key-rotation continuation

[Continuation](evals/reports/heldout/continuation/RESULTS.md): verified the new key, completed 16 additional cases, then stopped on another correctly classified 429. Held-out first-attempt coverage is now 26 successes, two failures, and two unattempted cases. A repeatable headless browser journey passed five UI/stream/citation/error checks with a controlled backend. Fresh PDF-to-search coverage also passed for a new 22-page paper (30 indexed passages), including its appearance in the live Gradio UI after refresh. Two longer PDFs were policy-skipped and retained as metadata only. Live generation acceptance remains incomplete.

## Telegram delivery update

Real answer delivery is verified: the user received the XStack answer, citation excerpts, source links, and support disclaimer. Bot-originated search and answer requests both returned HTTP 200. See [delivery evidence](evals/reports/telegram-delivery.json). The separate search reply was not user-confirmed. Older checkpoint entries below retain the historical test scope.

## User review confirmation

The repository owner confirmed checking the answers and finding them satisfactory. Qualitative human review is therefore user-confirmed rather than merely assumed. See [confirmation](evals/reports/human-review-confirmation.json). Per-answer counts and question/strategy scope were not supplied, so numerical correctness, faithfulness, citation-support, and completeness scores remain uncomputed; individual relevance labels are unchanged.

## Progress checkpoint

| Area | Delivered | Remaining acceptance |
| --- | --- | --- |
| Baseline and harness | Original failures/baseline saved; strict API fixtures; offline network guard; 163 API/unit (latest offline suite) + 15 ingestion + 1 isolated OpenSearch checks passed | Both GitHub CI jobs passed on `14f0c74`; latest local changes await CI |
| Frozen corpus and labels | 12 papers / 328 chunks; manifest and stable IDs; 30 draft questions; readable evidence worksheet | Human label approval and broader relevance coverage; retain the matching corpus artifact |
| Evaluation | BM25/hybrid completed 20 development cases each; agent completed all 20 development cases (latest attempts); metrics, per-question records, usage and review/report tools | 23 total agent attempts retain three failures; one grading failure remains unexplained despite a successful alternate-path rerun. Held-out execution now complete: 30 successful latest cases across 32 attempts; pilot MRR reference unmet, numerical semantic scores not supplied |
| Citations | JSON/SSE/agent/cache evidence contract; Gradio excerpts; Telegram formatting; bounded evidence lookup and stale-ID handling | Qualitative user review confirmed; per-answer support counts not supplied; no automatic semantic-verification claim |
| Async and reliability | Async Redis; four bounded OpenSearch slots per worker; cancellation/deadline tests; correct fallback/error contracts; matching category filters | Production-scale load and provider reliability remain environment dependent |
| Performance and delivery | 4,800-request one/two-worker matrix with zero failures; comparable API probe; live API/cache/SSE/agent/trace checks; CI configuration and reproduction/learning guides | Fresh eligible PDF, browser, live corpus list, and real Telegram answer verified; ranking screen not passed, no numerical semantic certification |

See [evals/reports/VALIDATION.md](evals/reports/VALIDATION.md) for conditions, measurements, limitations, and the final test checkpoint, and [evals/README.md](evals/README.md) for commands. The earlier usage-limit interruption is resolved; this checkpoint supersedes the earlier 29-test status.

The live API smoke measured an uncached answer at 1.373 s, cached answer at 0.073 s, and streamed first text at 1.470 s. These are individual observations. The controlled one-worker/concurrency-four test showed roughly 20 versus 76 requests/s for blocking versus offloaded 50 ms dependencies. Do not attribute Gemini speed or final answer quality to that controlled result.

Citation validity currently means a cited passage was supplied. Semantic support remains explicitly `not_assessed`. All 30 labels remain draft; final correctness, faithfulness, citation-support, and abstention scores are unknown until reviewed. All failed attempts are retained. The follow-up completed development execution coverage; a grading failure on q30 was not reproduced on a single diagnostic rerun and remains unexplained.

## Outcome

Deliver all three upgrades together: a reproducible RAG evaluation suite, answers with inspectable passage citations, and a request path that handles concurrent requests and dependency failures predictably. Preserve the working Gemini-based stack, Gradio streaming, and the ingestion pipeline.

Each stage ends with focused tests, a small demonstration, and recorded results. Capture the existing behavior before fixing it. Do not choose the winning retrieval strategy or promise a speedup before measuring it.

## Repository findings that shape the work

- `src/routers/ask.py` retains paper IDs and passage text but drops the retrieved chunk ID before generation.
- `src/services/cache/client.py` uses synchronous Redis methods inside async functions; `ask.py` also calls synchronous OpenSearch search directly.
- Correction to the initial audit: `src/dependencies.py` already forwarded per-request `top_k`, `use_hybrid`, and model when constructing the agent. Categories and accurate reporting of the actual search mode needed changes.
- The hybrid search code applies category filters inside the keyword branch; the vector branch needs matching filtering. It also overwrites total hits with the number of returned results.
- Search failures can become an empty result set, confusing an infrastructure failure with absence of evidence.
- Several API tests accept 200, 500, or 503 as successful outcomes; the streaming test expects `text/plain` rather than the route's `text/event-stream` contract. Some test model IDs still contain `:3b`.
- Existing traces provide a useful starting point, but final-context IDs, fallback state, cache state, and aggregate agent costs need explicit recording.

These are code observations, not a claim that the current test suite has been executed or that each suspected issue has been reproduced.

## Stage 0 — Establish a trustworthy baseline and test harness

Implementation:

1. Record commit, Python/dependency versions, model, prompt hash, worker count, resource limits, and available disk/RAM. Verify the working app before modifying it.
2. Run existing focused tests using the project's supported Python environment. Record genuine failures separately from missing tooling or unavailable external services.
3. Repair fixtures to override dependencies where the application looks them up. Offline tests must not accidentally contact Google, Jina, or production databases.
4. Replace permissive success assertions with exact expected behavior. Keep separate success, validation, provider-failure, and streaming-error cases.
5. Capture initial retrieval and request-performance results on a small fixed fixture before implementation changes. Save known bugs as explicit failures, not silently passing tests.

Tests and completion gate:

- Offline success tests require 200 and correct response contents; a forced dependency failure must not pass a success test.
- Streaming tests parse SSE events and assert event order, error handling, and terminal completion.
- Record the baseline report and outstanding failures. Only proceed with a harness that can detect regressions in the affected paths.

## Stage 1 — Freeze evidence and create evaluation labels

Implementation:

1. Create `evals/` with a versioned corpus manifest, dataset schema, question set, relevance judgments, review instructions, and report format.
2. Use a bounded collection already available locally, targeting approximately 10–15 papers if available. Save exact passage text, paper version, chunk position, content hash, and relevant indexing configuration. Reuse stored embeddings when compatible; do not download or parse every PDF again.
3. Give each evidence passage a reproducible ID based on paper version, chunking version, position, and content hash. Retain a mapping to existing OpenSearch IDs. Reindexing unchanged text must preserve evidence identity; changed content must not silently reuse it.
4. Use an isolated evaluation index or bounded immutable snapshot. Do not delete/rebuild the live index. Scheduled ingestion can continue against live data without changing evaluation evidence.
5. Start with 30 questions: 10 direct factual, 8 semantic/paraphrased, 6 requiring multiple passages or papers, and 6 unanswerable/underspecified relative to the snapshot. Include the broad 'most technically advanced' question as a scope/abstention case.
6. Label relevant paper and chunk IDs, relevance grades (0 irrelevant, 1 useful, 2 direct evidence), required facts, forbidden unsupported claims, acceptable alternative answers, and expected abstention. Mark partial-answer cases explicitly.
7. Split 20 development and 10 held-out questions before tuning, distributing question types and avoiding near-duplicate questions across splits. Report this as a small pilot, not a statistically definitive benchmark.
8. Draft labels from the frozen passages, check each label against its source, and record reviewer/status. Model-generated judgments stay provisional until human-reviewed; prepare a review sheet for the user to complete the human acceptance step.

Tests and completion gate:

- Dataset validation rejects missing IDs, duplicate questions, invalid grades, missing evidence for answerable questions, and snapshot/hash mismatches.
- Every approved expected fact is linked to supporting evidence. Unanswerable questions have a written rationale checked against the bounded corpus.
- A repeat export of unchanged content produces the same IDs and manifest. Evaluation uses only approved labels for scored results.

## Stage 2 — Evaluate retrieval and answer quality

Implementation:

1. Add shared result contracts carrying ranked evidence IDs, scores, actual search mode, filters, fallback state, and corpus version. Preserve baseline outputs before fixing request-option propagation and category-filter behavior.
2. Add adapters for BM25, hybrid, and the existing agent workflow, all against the same frozen evidence and model configuration. Forward agent options per request without mutating shared service state.
3. Compute MRR@k, Recall@k, and nDCG@k for k = 1, 3, 5, 10. State relevance thresholds, deduplication rules, nDCG gains/discounts, and denominators. Measure chunk relevance and paper coverage separately; unknown judgments are not automatically certified irrelevant.
4. Exclude genuinely unanswerable questions from relevance metrics that require positive labels; score their abstention separately. Zero relevant results on an answerable question scores zero.
5. For agents, record each retrieval round and the actual ordered final context. Score final-context top-k separately from cumulative evidence coverage; do not compare an unlimited union of agent results against a single top-k retrieval call. Bound attempts and report the extra work.
6. Evaluate fact correctness against the reviewed reference facts, faithfulness against the actual supplied context, missing facts, and correct/incorrect abstention. A correct statement unsupported by retrieved text is not counted as faithful.
7. If using an LLM judge, require structured verdicts with evidence references, version its model/prompt, compare it with human labels, report disagreement, and keep judge cost separate. Do not treat its score as ground truth.
8. Save per-question JSONL and aggregate Markdown/JSON reports, with trace IDs, input/output tokens, retrieval rounds, latency, failures, and estimated cost. Count all agent calls, including grading and query rewriting. Missing usage/cost remains unknown, not zero.

Tests and completion gate:

- Metric tests use hand-calculated rankings: perfect ranking, relevant result at rank 3, missing evidence, duplicates, graded relevance, k larger than result count, and unanswerable cases.
- Agent tests exercise direct success, rewrite-and-retry, attempt exhaustion, and option propagation; concurrent requests must not share settings or evidence.
- Repeat deterministic retrieval runs on the same snapshot and confirm identical metric outputs. Repeat a bounded live-generation subset to expose model variability.
- Produce a baseline strategy comparison with per-question failures, denominators, sample counts, and explicit limitations. No strategy needs to win for this stage to succeed.

## Stage 3 — Implement inspectable and verifiable citations

Implementation:

1. Carry evidence IDs and provenance through indexing/retrieval, prompts, agent state, responses, cache payloads, and traces. Use the Stage 1 identity contract.
2. Give the model compact citation labels mapped server-side to actual evidence IDs. Require factual claims to cite supporting passages. Resolve labels only against evidence supplied for that answer.
3. Add structured citation records containing evidence ID, versioned paper ID, title, excerpt, source link, and section/page metadata only where extraction actually provides it. Add a bounded read-only way to inspect an evidence record; handle stale IDs explicitly.
4. Separate two checks: deterministic citation validity (exists and was supplied) and claim support (does this passage entail this claim?). Assess claim support with reviewed labels or a calibrated evaluator, exposing its status honestly.
5. Preserve existing response fields where possible and extend Gradio to show cited excerpts next to the answer. Update Telegram formatting and agentic responses so citations are usable across clients.
6. For streaming, send evidence metadata first and treat arriving text/citation markers as provisional. Resolve and validate citations at completion, then send final citation records/status. Never label early text 'verified' before checking it. Update the UI to consume final citation fields.
7. For invalid citations or unsupported claims, apply a bounded, explicit repair/qualification or abstention policy. Do not substitute an unrelated source. Record validation/repair latency and token cost.
8. Version cached response schemas and include corpus, prompt, and generation-policy versions in cache identity. Old cached answers must not bypass the new citation requirements.

Tests and completion gate:

- Test valid, fabricated, stale, duplicate, wrong-paper, and retrieved-but-unsupported citations, as well as factual claims with no citation.
- Test multi-paper claims, insufficient evidence, and citation markers split across streamed text chunks. Validity and support must remain distinct in response/UI state.
- API, stream, agent, cached, and UI paths preserve the same source identity. All final citations marked valid must resolve to evidence actually supplied.
- Add citation validity rate, claim-support precision, and citation completeness to the report. Human-review a representative sample, including failures, before claiming grounded answers.

## Stage 4 — Fix async behavior and define failures

Implementation:

1. Replace request-path Redis calls with `redis.asyncio`, including async startup, bounded timeouts, connection-pool limits, and shutdown.
2. Add an async OpenSearch adapter for API/agent reads using the installed client's async support where compatible. Keep ingestion's synchronous interface intact. A bounded thread offload is an interim alternative only if compatibility requires it; document its pool limit and cancellation limitations.
3. Audit all API/agent request paths for remaining blocking work, including tracing flushes and dependency setup. Reuse clients per worker and close them during application shutdown.
4. Define outcomes: cache unavailable -> continue uncached; embedding unavailable -> BM25 fallback with accurate metadata; search unavailable -> explicit dependency error; no relevant evidence -> abstention; generation failure -> explicit error. Distinguish these outcomes in traces and reports.
5. Bound retries and total request deadlines. Propagate disconnect cancellation as far as clients permit, release resources, and never cache partial/error responses.
6. HTTP failures before streaming starts use appropriate status codes; failures after headers are sent use a terminal SSE error event. Do not emit a successful `done` event after an error.
7. Fix adjacent correctness issues exposed by tests: matching category constraints across keyword/vector branches, accurate fallback mode, returned-count vs total-hits semantics, and agent option propagation.

Tests and completion gate:

- Use controlled slow dependencies to show another request and an event-loop heartbeat can progress while Redis/OpenSearch waits. Test with one API worker so multiple workers cannot conceal event-loop blocking.
- Inject Redis errors, Jina timeout, OpenSearch timeout, empty retrieval, Gemini 429/503/timeout, malformed streaming data, and client disconnects without breaking live services.
- Assert deadlines, retry limits, status/SSE contracts, cleanup, no cached partial answers, and no cross-request state leakage.
- Repeat fixed retrieval fixtures to verify async changes preserve ranking and evidence. Re-run citation and agent tests.

## Stage 5 — Measure concurrency and before/after performance

Implementation:

1. Capture a performance baseline before Stage 4 and repeat the same workload afterward. Use the same corpus, clients, worker count, query distribution, model settings, cache policy, and resource limits.
2. Run three workload groups separately: controlled dependencies (isolates event-loop behavior), real retrieval without generation, and a small full-RAG workload using live providers.
3. Test concurrency 1, 2, 4, and 8; compare one and two API workers. Four workers are optional only if measured memory headroom permits. Keep the full stack running on the Codespace.
4. Separate deliberate cache hits from confirmed cache misses. Use a dedicated evaluation cache namespace or test configuration; never clear the user's Redis database or alter question wording merely to evade cache.
5. Record end-to-end p50/p95, first-text latency, successful requests/second, error/timeout/429 rate, event-loop lag, CPU/RAM, and estimated per-answer cost. Include client queue time in end-to-end measurements and document any load-generator pacing.
6. Run a warm-up, then a fixed measurement window with repeated trials. Target at least 100 completions per reported p95 cell for controlled/retrieval tests. Small live-provider samples remain explicitly labeled smoke tests, not reliable p95 estimates.
7. Bound live calls by maximum count, runtime, concurrency, and estimated spend. Stop on quota errors, excessive failures, or insufficient disk/RAM. Interleave live comparisons where possible to reduce time-of-day/provider-load bias.

Tests and completion gate:

- Load-test accounting verifies attempted = completed + failed + cancelled/in-flight as applicable; failed requests must not disappear from latency/error reporting.
- Controlled-delay tests demonstrate overlapping waits after the async fix without relaxing failure/citation behavior.
- Publish before/after results, sample counts, run conditions, and variability. Report any quality/performance tradeoff rather than assuming all metrics improve.

## Stage 6 — Final acceptance, CI, and learning material

Implementation:

1. Add fast offline unit/API/contract checks to CI. Run bounded real-service integration tests against isolated fixtures; keep paid provider evaluation and load testing as explicit manual jobs.
2. Run held-out quality evaluation once implementation/tuning is complete. Do not retune on held-out failures and continue presenting it as untouched; version a new split if further tuning uses those examples.
3. Publish a report with baseline/final retrieval metrics, correctness, faithfulness, abstention, citation metrics, latency, throughput, failures, and cost. Clearly distinguish human-reviewed and automated-only findings.
4. Update README, RUN_GUIDE, and LEARNING_PATH with reproducible commands, final data flow, limitations, and one experiment per stage. Include how to reproduce a failed question and inspect its evidence/trace.

Final acceptance:

- All three requested retrieval strategies are evaluated against the same versioned dataset under documented budgets.
- All applicable offline tests pass; no success test treats a 500 response as acceptable.
- Unknown citation IDs are rejected/flagged; users can inspect evidence and see whether claim support has been assessed.
- Infrastructure failures remain distinguishable from insufficient evidence in both streaming and ordinary responses.
- The async/concurrency report includes honest before/after measurements; quality changes are accompanied by reviewed failure analysis.
- Full-stack smoke checks pass for UI, standard API, streaming, agent, cache, ingestion compatibility, and trace recording.
- No arbitrary quality/speed target is invented after seeing held-out results. Lock numerical quality acceptance thresholds using the development baseline before final evaluation.

## Delivery sequence and resource constraints

Use small reviewable changes: (1) harness/baseline, (2) corpus/labels, (3) metrics and adapters, (4) citations across all paths, (5) async and reliability, (6) benchmarks/CI/docs. Keep behavioral fixes separated where practical so their effects can be measured.

No new always-on service is required. Prefer the existing app environment and Compose stack; do not install another full ML environment or rebuild ingestion images just to run evaluation. Check current disk space before exporting evidence, cap snapshot/report size, ignore bulky generated outputs, and retain compact approved fixtures and summaries. Do not commit secrets or modify live paper volumes for tests.

At every milestone provide: what changed, tests run and results, one observable learning exercise, and remaining failures. Human review of evidence labels is a real dependency: prepare the full review artifact first, and keep unreviewed results provisional rather than blocking unrelated implementation work.

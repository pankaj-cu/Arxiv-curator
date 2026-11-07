# Held-out continuation after key rotation — 6 November 2026

The API and notebook containers were recreated without building images so they load the current local Gemini key. The API environment was checked against Compose without printing credentials. A model-access request and a minimal generation succeeded. Neither the key nor a hash of it is stored in these reports.

## Generation accounting

Sixteen additional strategy/question cases completed successfully. The next new case, BM25 q29, failed with `GoogleRateLimitError`, correctly normalized to provider status 429 by the new mapping. All further Gemini calls stopped; the original failed hybrid q10 was not retried. A different key did not remove the observed quota constraint.

Combined first-attempt coverage is **28 attempted, 26 successful, two failed, two unattempted**, out of 30 planned cases. Earlier successful cases were not repeated. Original records remain in the parent directory; `combined-first-attempts.jsonl` combines those with the untouched-case continuation, retaining both failures.

| Strategy | Successful | Failed | Unattempted |
| --- | --- | --- | --- |
| agentic | 9 | 0 | 1 |
| bm25 | 9 | 1 | 0 |
| hybrid | 8 | 1 | 1 |

Outstanding generation cases are failed hybrid q10, failed BM25 q29, and unattempted hybrid/agentic q29. Retests of failed cases must remain additional attempts, not replacements for the failure history. No remaining case was silently marked passed.

The measured citation-identity rate is 1.0 among completed, non-abstaining answers. That does not certify claim support. The expected-absent q26 completed with abstention under all three strategies; q29 has no successful answer. Therefore the planned absent-case completion rate is 1/2, reflecting incomplete coverage rather than an observed fabricated answer on q29. Other answerable cases can still abstain; execution success is not answer correctness.

Overall pilot acceptance remains **not passed**, due to incomplete generation coverage and the original development-reference screens. Actual human correctness, faithfulness, claim-support/completeness, and cost judgments remain unknown. The user-assumed review scenario is preserved; no reviewer records were invented. The exact source and question checksums are in `provenance.json`. There was no retrieval/prompt tuning between the original run and this continuation.

## Browser coverage

The real headless Chromium / Gradio journey passed five checks, twice (direct run and reusable wrapper): blank question rejection, visible provisional streaming, final expandable citation/excerpt/source/support status, terminal error replacing a prior answer, and malformed-stream handling. See `browser.json`.

The app used a controlled local HTTP/SSE backend. This exercises browser interaction, the Gradio queue, real Python callback, and network event handling without provider calls. It is not a live Gemini browser run. `scripts/test-browser.sh` recreates this check with pinned Playwright 1.65.0 and cleans up its temporary container. Browser tooling and extracted OS libraries live under `/tmp`, outside the application environment. See `tests/browser/README.md`.

## Ingestion coverage

The first newest-paper DAG completed all tasks but skipped the 40-page PDF under the configured 30-page limit, saving metadata only. A bounded two-paper run also skipped the next 63-page PDF. These are retained negative outcomes; a green DAG alone did not prove a searchable paper was produced. No page limit was increased.

A preflight of the next new candidate found a 22-page PDF, downloaded it, and selected a bounded three-paper DAG batch for full parsing/indexing. The selected run completed all five tasks. It parsed arXiv `2611.08472v1`, **XStack: A Benchmark for ML Repo Migration**, using Docling: 72,018 characters of stored text, 30 searchable passages, and 30 generated 1,024-dimensional embeddings. A keyword query returned the new paper. A read-only browser check refreshed the actual Gradio UI and confirmed the paper title was visible, without asking Gemini a question. See `ingestion-final.json`, `ingestion-runs.json`, and `live-corpus-browser.json`. The PDF was downloaded during preflight and reused from cache by the DAG; the full fresh-paper flow spans that download and the normal DAG parsing/indexing. The first two oversized papers remain metadata-only, with their skips retained in the run counters. Original metadata-only evidence is retained in `ingestion.json`.

## What remains outside these results

Four generation cases still lack successful results (two failed and two unattempted). Real Telegram answer delivery was subsequently verified by the user, and bot-originated search/ask requests returned HTTP 200; see `../../telegram-delivery.json`. The earlier intermittent q30 relevance-grading failure remains unexplained. No message was sent to an unspecified recipient. The held-out split is consumed and must not be represented as untouched after tuning. Current reports and new browser tests are local; GitHub CI has not yet run on these latest changes.

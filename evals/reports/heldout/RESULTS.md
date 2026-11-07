# Held-out pilot — 6 November 2026

The user instructed us to assume human review was done and proceed. Existing labels are unchanged: no actual reviewer identity, fact judgments, or semantic-support scores were invented. Treat this as an assumption-based pilot, not certified human quality acceptance.

## Subsequent continuation

The [new-key continuation](continuation/RESULTS.md) added 16 successful cases before another quota failure. Combined first-attempt coverage is 26 successes, two failures, and two unattempted cases. The original single-pass results below are retained unchanged as history. Browser coverage was added separately.

## Policy and provenance

`acceptance-policy.json` was saved before any held-out execution. It records the corpus version, question-file checksum, tested application commit `14f0c74`, model-call budget, and development-derived retrieval references. Those references are a descriptive screen, not statistically validated production thresholds. Policy and dataset checksums are enforced by `evals.acceptance`.

The held-out set has now been used. Do not tune on these results and later describe this split as untouched. All runs used the same frozen corpus; no papers or labels were replaced.

## Retrieval-only results

Both methods completed all 10 held-out questions. Retrieval metrics use the eight answerable questions; the other two have expected abstention labels.

| Strategy | MRR@10 | Recall@10 | nDCG@10 | Development-reference screen |
| --- | --- | --- | --- | --- |
| bm25 | 0.299 | 0.750 | 0.380 | mrr: below reference, recall: pass, ndcg: pass |
| hybrid | 0.121 | 0.750 | 0.271 | mrr: below reference, recall: pass, ndcg: pass |

Both methods fall below their own development MRR reference while exceeding their recall and nDCG references. With eight answerable cases and partial relevance labels, this does not demonstrate a statistically significant regression or a winning method. Hybrid's additional component did not improve MRR in this pilot. Keep the full question-level results rather than selecting a favorable aggregate.

## Generation and agent results: quota-limited, incomplete

The single pass attempted 11 of 30 planned strategy/question cases: 10 completed and one failed. BM25 completed four, hybrid completed three and failed one, and agent completed three. Gemini generation hit a typed `GoogleRateLimitError` on hybrid q10, and the runner stopped as designed. The original normalized failure has `provider_status: null`; the runtime log identifies the rate-limit exception. No held-out retry was made.

All eight completed non-abstaining answers had valid citation identities; two completed answers abstained on answerable questions. This is not a perfect answer-quality result. No expected-absent question reached generation before the stop, so abstention behavior on those cases remains untested. `assessment.json` counts unattempted cases against the planned denominator, explicitly lists missing IDs, and does not grant overall acceptance for incomplete execution. Its zero absent-case completion score reflects missing tests, not observed hallucinations on those absent questions.

**Overall pilot acceptance: not passed; generation coverage incomplete.** Human semantic scores and dollar cost remain unknown. Usage and raw answers are retained in `results.jsonl`; the unfilled answer review form is `review-template.jsonl`.

## Discovered bug and follow-up fix

The installed Gemini SDK wraps quota errors in `GoogleRateLimitError`, a subclass of LangChain `ModelRateLimitError`, which need not expose a numeric `code`. The adapter previously inspected numeric fields only, losing 429 classification. The adapter now recognizes that typed exception and emits a safe 429 while logging only its exception class. New unit and API/SSE regression tests cover the real exception type, preservation of already-normalized statuses, safe unknown-error diagnostics, and no caching on failure.

This fix was made after the held-out run and is tested offline. These artifacts describe the original implementation, not a post-fix held-out rerun. The earlier q30 grading failure is still unexplained; safe exception-class logging will improve future diagnosis. A successful alternate-path rerun never established that it was fixed.

## Regression verification after the mapping fix

The complete offline API/unit suite passed: **163 passed**, 18 warnings, 3.83 s. This includes six acceptance-accounting cases, three exception-classification cases, and one API/SSE case added since the earlier 153-test suite. Ruff F/I checks, formatting, and whitespace checks passed for changed Python files. The previously verified 15 ingestion unit checks and real OpenSearch integration were not rerun for this isolated error-mapping/reporting change. GitHub CI has not run on these new local changes yet.

## Reproduce report calculation without provider calls

```bash
python3 -m evals.acceptance \
  --policy evals/reports/heldout/acceptance-policy.json \
  --questions evals/questions.jsonl \
  --results evals/reports/heldout/results.jsonl \
  --output evals/reports/heldout/assessment.json
```

No Gemini calls are needed to recompute this assessment. Completing untouched generation cases requires available quota; rerunning already-attempted cases would need explicit accounting as additional attempts. Fresh PDF ingestion, a real Telegram message, and full browser automation remain separate unperformed journeys.

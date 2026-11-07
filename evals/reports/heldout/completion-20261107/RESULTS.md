# Held-out execution completed — 7 November 2026

## Execution coverage

The four remaining strategy/question cases completed successfully: BM25 q29, hybrid q10, hybrid q29, and agentic q29. No quota error occurred during this continuation. Two cases were first attempts and two were retests of previously recorded quota failures. The earlier failures were retained, not overwritten.

**All 30 held-out strategy/question combinations now have successful latest results.** Full history contains 32 attempts: 30 successful attempts and two historical quota failures. BM25 and hybrid each have 11 total attempts for 10 questions; agentic has 10 attempts for 10 questions. See `all-attempts.jsonl`, `latest-results.jsonl`, and `comparison.json`.

The three newly completed q29 answers abstained as expected; hybrid q10 returned an answer with valid supplied-evidence citations. All six expected-absent combinations (two questions across three strategies) now abstain on their latest successful attempt. This is small-sample agreement with the current labels, not proof of general abstention reliability.

## Retrieval metrics

Metrics below use the same eight answerable held-out questions. The two expected-absent cases are excluded from relevance metrics.

| Strategy | Latest execution success | MRR@10 | Recall@10 | nDCG@10 |
| --- | --- | --- | --- | --- |
| agentic | 10 / 10 | 0.121 | 0.750 | 0.271 |
| bm25 | 10 / 10 | 0.299 | 0.750 | 0.380 |
| hybrid | 10 / 10 | 0.121 | 0.750 | 0.271 |

Every method's Recall@10 is 0.75. All meet the frozen development-reference recall and nDCG screens, but each falls below its own development MRR reference. BM25's reference was approximately 0.306; hybrid/agentic approximately 0.141. Thus the declared **overall pilot screen remains not passed**, even though execution coverage, citation identity, and expected-absent abstention gates now pass. No thresholds or labels were changed after seeing held-out outcomes.

With eight answerable cases and partial relevance judgments, the MRR difference is descriptive; it is not a statistically significant regression claim. Do not tune on this consumed split and continue describing it as untouched. Further retrieval improvements should use development data and a new final holdout when appropriate.

## Quality and provenance

Citation identity is valid for all completed non-abstaining answers; this verifies supplied evidence identity, not semantic support. The owner's earlier qualitative answer-review confirmation is recorded in `../../human-review-confirmation.json`. It supplies no per-answer correctness/faithfulness/support/completeness counts, so those numerical scores are not invented. Relevance labels remain marked draft/partial. Dollar cost remains unknown without configured verified rates and complete failed-call usage.

`assessment.json` explicitly reports a latest-attempt view. All historical attempts are retained separately, with their failures counted in `attempt_accounting`. The inputs to its policy screen are `latest-results.jsonl`; older incomplete assessments remain in their original directories as history. `provenance.json` records source checksums and base commit; the working tree contains local changes. No prompts, retrieval settings, or model were tuned for this completion run.

The API was initially unhealthy after the Codespace lost its Docker bridge forwarding rules. `scripts/start.sh` repaired the scoped forwarding and restarted dependencies using existing images. Model access was verified before generation. No volumes were deleted and no images rebuilt.

## Remaining limitation

The prior development q30 grading failure remains unexplained. Today's agent q29 completed two retrieval rounds and five model calls, exercising relevance grading without reproducing that failure. That does not establish a historical root cause or justify claiming it fixed. Safe exception-class diagnostics remain in place for any future occurrence.

Browser checks, fresh eligible PDF parsing/indexing and live UI discovery, and real Telegram answer delivery were already verified in the linked earlier reports. No additional ingestion, Telegram messages, or browser runs were required here. Application code did not change during this continuation, so the prior 163-pass API/unit regression result remains the most recent offline suite; the new work was live evaluation and report validation. Latest local changes and these reports have not been pushed or checked by GitHub CI yet.

## Recompute the policy screen without provider calls

```bash
python3 -m evals.acceptance \
  --policy evals/reports/heldout/acceptance-policy.json \
  --results evals/reports/heldout/completion-20261107/latest-results.jsonl \
  --output /tmp/arxiv-latest-assessment.json
```

This recomputes policy metrics for the explicit latest-result view. `all-attempts.jsonl` is the separate complete failure/attempt history; the committed report's `attempt_accounting` annotation is added when assembling the final artifacts.

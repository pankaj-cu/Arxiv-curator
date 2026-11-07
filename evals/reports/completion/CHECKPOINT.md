# Automated validation follow-up — 6 November 2026

Tested application commit: `14f0c74413cd4a779bcac851c732d4ad1a594c06`. No application code changed in this follow-up.

## Checks completed

| Check | Result |
| --- | --- |
| Offline API/unit regression (`./scripts/test-container.sh -q --disable-warnings`) | 153 passed, 18 warnings, 8.11 s |
| Ingestion unit checks (`./scripts/test-container.sh --ingestion -q --disable-warnings`) | 15 passed, 12 warnings, 44.16 s |
| Real OpenSearch isolated integration | 1 passed, 1.12 s; temporary index/pipeline cleaned up |
| GitHub Actions: offline suite and isolated search integration | Both jobs passed on the pushed commit |
| Live API smoke | Health, standard answers, cache reuse, citation lookup, SSE completion, and agent response passed |
| Langfuse readback | Four smoke traces returned HTTP 200; observation counts 1, 1, 1, 22 |
| Running stack | All 15 services running; all configured health checks healthy |

[GitHub Actions run](https://github.com/pankaj-cu/Arxiv-curator/actions/runs/42249696809). This verifies the pushed application commit; subsequent documentation edits are not included in that CI result.

## Development evaluation completed, quality approval deferred

BM25 and hybrid each cover the same 20 development questions. Agent execution now also covers all 20 with a successful latest attempt. The combined record retains 23 agent attempts and all three failures, rather than reporting a perfect first-attempt run. See `comparison.json`, `comparison.md`, and `results.jsonl`.

The six-case continuation completed q22, q24, q25, q27, and q28; q30 failed during relevance grading with `GeminiException` and no numeric provider status. One diagnostic rerun of q30 succeeded by refusing at the guardrail, without reproducing the grading error. Its underlying cause remains unidentified. A successful alternate path is not evidence that the failed grading path has been fixed. No application fix or provider-outage diagnosis is claimed.

Execution success does not imply answer correctness. In particular, an in-domain but underspecified comparison can receive a misleading out-of-domain refusal. Partial draft relevance judgments and model variability limit strategy comparisons. All citation identities on non-abstaining agent answers resolved as valid; claim support is still unassessed.

## Smoke interpretation

Both normal-answer requests and the streamed response were cache hits. The stream emitted a final cached result, with no fresh text-generation timing. The agent was uncached and took about 6.906 s. See `api-smoke.json`; these are individual observations, not p95 estimates. Earlier fresh-generation smoke evidence remains in the parent validation report.

## Deferred by the user

Human label/answer review is deferred. Do not approve labels automatically, claim correctness/faithfulness/citation-support scores, choose final quality thresholds from unreviewed labels, or run the held-out set as final acceptance yet. A review worksheet remains available at `evals/local/REVIEW_WORKSHEET.md`. No held-out generation or retrieval was run in this follow-up.

Real browser automation, a new PDF ingestion run, and an actual Telegram delivery were not performed; renderer and ingestion unit tests do not substitute for those journeys. The existing 4,800-request controlled/load matrix was not repeated because no performance-related application code changed. Token pricing and complete failed-call usage remain unknown.

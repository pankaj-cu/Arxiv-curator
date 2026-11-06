# Human label review

All 30 records are drafts, not human-approved ground truth. Open the local frozen `corpus.jsonl`, find each referenced evidence ID, verify every expected fact, search the remaining corpus for other relevant passages, and add their grades. For absent questions, verify the stated limitation against the corpus. Record your reviewer name and set `review_status` to `approved` only after this check. Keep held-out questions out of tuning.

A run with `--include-draft` is provisional. Missing judged passages make recall incomplete; reports count unjudged retrieved results explicitly. No official quality claim should be based on the provisional report.

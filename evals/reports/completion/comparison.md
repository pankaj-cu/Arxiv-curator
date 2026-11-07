# Provisional strategy comparison

All labels require human review. Failures are retained; repeated questions use their latest attempt for final ranking metrics.

| Strategy | Questions | Failed attempts / attempts | MRR@10 | Recall@10 | nDCG@10 |
| --- | --- | --- | --- | --- | --- |
| agentic | 20 | 3 / 23 | 0.141 | 0.562 | 0.239 |
| bm25 | 20 | 0 / 20 | 0.306 | 0.531 | 0.353 |
| hybrid | 20 | 0 / 20 | 0.141 | 0.562 | 0.239 |

Partial relevance judgments can penalize useful unjudged passages. Compare denominators before comparing strategies. Human correctness, faithfulness, citation support, and abstention scores remain unknown. Dollar cost is unknown without configured token rates and complete usage.

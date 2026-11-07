# Provisional strategy comparison

Relevance labels remain draft/partial; the user separately confirmed a qualitative answer review, without per-answer numerical judgments. Failures are retained; repeated questions use their latest attempt for final ranking metrics.

| Strategy | Questions | Failed attempts / attempts | MRR@10 | Recall@10 | nDCG@10 |
| --- | --- | --- | --- | --- | --- |
| agentic | 10 | 0 / 10 | 0.121 | 0.750 | 0.271 |
| bm25 | 10 | 1 / 11 | 0.299 | 0.750 | 0.380 |
| hybrid | 10 | 1 / 11 | 0.121 | 0.750 | 0.271 |

Partial relevance judgments can penalize useful unjudged passages. Compare denominators before comparing strategies. Human correctness, faithfulness, citation support, and abstention scores remain unknown. Dollar cost is unknown without configured token rates and complete usage.

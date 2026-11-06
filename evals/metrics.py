"""Dependency-free retrieval metrics, with explicit empty-label handling."""

import math


def retrieval_metrics(ranked: list[str], relevance: dict[str, int], k: int) -> dict:
    if k < 1:
        raise ValueError("k must be positive")
    if any(g not in (0, 1, 2) for g in relevance.values()):
        raise ValueError("grades must be 0, 1 or 2")
    relevant = {key for key, grade in relevance.items() if grade > 0}
    ranked = list(dict.fromkeys(ranked))[:k]
    if not relevant:
        return {"mrr": None, "recall": None, "ndcg": None, "unjudged": sum(x not in relevance for x in ranked)}
    grades = [relevance.get(key, 0) for key in ranked]
    ideal = sorted(relevance.values(), reverse=True)[:k]

    def dcg(values):
        return sum((2**grade - 1) / math.log2(i + 2) for i, grade in enumerate(values))

    return {
        "mrr": next((1 / (i + 1) for i, grade in enumerate(grades) if grade > 0), 0.0),
        "recall": len(set(ranked) & relevant) / len(relevant),
        "ndcg": dcg(grades) / dcg(ideal),
        "unjudged": sum(x not in relevance for x in ranked),
    }


def percentile(values: list[float], p: float):
    if not values:
        return None
    ordered = sorted(values)
    pos = (len(ordered) - 1) * p
    lo, hi = math.floor(pos), math.ceil(pos)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)

"""Ranking metrics for binary source-level relevance judgments."""
import math
from collections.abc import Sequence, Set

def metric_values(retrieved: Sequence[str], relevant: Set[str], k: int) -> dict[str, float]:
    if k < 1:
        raise ValueError("k must be positive")
    top=list(retrieved[:k])
    hits=[1 if doc in relevant else 0 for doc in top]
    precision=sum(hits)/k
    recall=sum(hits)/len(relevant) if relevant else 0.0
    dcg=sum(hit/math.log2(rank+2) for rank,hit in enumerate(hits))
    ideal=sum(1/math.log2(rank+2) for rank in range(min(k,len(relevant))))
    ndcg=dcg/ideal if ideal else 0.0
    # Reciprocal rank must use the same cutoff as the other metrics. The old
    # implementation searched the full ranking and mislabeled that value as
    # MRR@1/MRR@3 in evaluation reports.
    mrr=next((1/(rank+1) for rank,doc in enumerate(top) if doc in relevant),0.0)
    return {"precision":precision,"recall":recall,"hit":float(any(hits)),"ndcg":ndcg,"mrr":mrr}

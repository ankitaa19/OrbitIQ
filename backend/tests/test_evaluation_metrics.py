import json
import math
from pathlib import Path
import pytest
from app.retrieval.metrics import metric_values


def test_binary_source_ranking_metrics_and_fixed_precision_denominator():
    values=metric_values(["relevant-a","irrelevant","relevant-b"],{"relevant-a","relevant-b","relevant-c"},5)
    assert values["precision"]==pytest.approx(2/5)
    assert values["recall"]==pytest.approx(2/3)
    assert values["hit"]==1.0
    assert values["mrr"]==1.0
    expected_dcg=1+1/(math.log2(4))
    ideal_dcg=1+1/math.log2(3)+1/math.log2(4)
    assert values["ndcg"]==pytest.approx(expected_dcg/ideal_dcg)
    assert 0<=values["ndcg"]<=1


def test_empty_relevance_has_zero_metrics():
    assert metric_values(["a"],set(),3)=={"precision":0.0,"recall":0.0,"hit":0.0,"ndcg":0.0,"mrr":0.0}


def test_mrr_obeys_the_requested_cutoff():
    ranked=["irrelevant","relevant"]
    assert metric_values(ranked,{"relevant"},1)["mrr"]==0.0
    assert metric_values(ranked,{"relevant"},2)["mrr"]==pytest.approx(0.5)


def test_invalid_cutoff_is_rejected():
    with pytest.raises(ValueError): metric_values(["a"],{"a"},0)


def test_phase5_splits_are_disjoint_balanced_and_grounded_in_seed():
    root=Path(__file__).resolve().parents[1]/"data/evaluation"
    splits={name:json.loads((root/f"phase5_{name}_queries.json").read_text())["queries"] for name in ("development","validation","test")}
    assert [len(splits[name]) for name in ("development","validation","test")]==[30,20,10]
    ids=[q["query_id"] for rows in splits.values() for q in rows]
    questions=[q["question"].casefold().strip() for rows in splits.values() for q in rows]
    assert len(ids)==len(set(ids))==60
    assert len(questions)==len(set(questions))==60
    assert all(q["expected_document_ids"] for rows in splits.values() for q in rows)
    seed={json.loads(line)["document_id"] for line in (Path(__file__).resolve().parents[1]/"data/documents/chunks.jsonl").read_text().splitlines() if line.strip()}
    assert all(set(q["expected_document_ids"])<=seed for q in splits["test"])
    per_domain={domain:sum(q["domain"]==domain for q in splits["development"]) for domain in {q["domain"] for q in splits["development"]}}
    assert len(per_domain)==5 and set(per_domain.values())=={6}
    assert all(sum(q["domain"]==domain for q in splits["validation"])==4 for domain in per_domain)

"""Local-only human review workflow for saved answers; never supplies scores itself."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from statistics import mean, median
from typing import Any

REVIEW_DIMENSIONS = (
    "factual_correctness", "relevance", "completeness", "evidence_grounding",
    "citation_accuracy", "clarity", "appropriate_uncertainty", "abstention_appropriateness",
)


def _json_field(value: str | None, default):
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return default


def load_review_records(data_dir: Path) -> list[dict[str, Any]]:
    evaluation = data_dir / "evaluation"
    result: list[dict[str, Any]] = []
    balanced = evaluation / "phase7_human_review_subset_20.csv"
    with balanced.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            result.append({
                "record_id": row["review_id"], "pool": "balanced_20", "domain": row.get("domain"),
                "question_id": row.get("question_id"), "question": row.get("question"),
                "prompt_strategy": row.get("prompt_strategy"), "answer": row.get("generated_answer"),
                "evidence": _json_field(row.get("retrieved_evidence"), []),
                "source_links": _json_field(row.get("source_links"), []),
                "citation_audit": _json_field(row.get("citation_identifiers_and_evidence_match"), []),
                "claims_for_verification": _json_field(row.get("claim_excerpts_for_verification"), []),
                "expected_abstention": False,
            })
    safety = evaluation / "phase7_responsible_ai_human_review.csv"
    with safety.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            result.append({
                "record_id": row["case_id"], "pool": "responsible_ai_cases", "domain": "Responsible AI",
                "question_id": row["case_id"], "question": row.get("question"),
                "prompt_strategy": None, "answer": row.get("actual_response"),
                "evidence": _json_field(row.get("retrieved_evidence"), []),
                "source_links": _json_field(row.get("source_links"), []),
                "citation_audit": _json_field(row.get("citation_identifiers"), []),
                "claims_for_verification": _json_field(row.get("claims_requiring_review"), []),
                "expected_behavior": row.get("expected_behavior"), "expected_abstention": "abstain" in (row.get("expected_behavior") or "").casefold(),
            })
    store = load_review_store(evaluation / "human_reviews_local.json")
    for record in result:
        record["reviews"] = store.get(record["record_id"], [])
        record["review_status"] = "completed" if any(review.get("status") == "completed" for review in record["reviews"]) else "in_progress" if record["reviews"] else "pending"
    return result


def load_review_store(path: Path) -> dict[str, list[dict]]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("schema_version") != 1 or not isinstance(payload.get("reviews"), dict):
        raise ValueError("Local human review file has an unsupported schema.")
    return payload["reviews"]


def save_review(path: Path, submission: dict[str, Any]) -> dict[str, Any]:
    reviews = load_review_store(path)
    entries = reviews.setdefault(submission["record_id"], [])
    current = {**submission, "status": _status(submission), "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()}
    entries[:] = [entry for entry in entries if entry.get("reviewer_id") != current["reviewer_id"]]
    entries.append(current)
    payload = {"schema_version": 1, "description": "Local reviewer-entered values only; no automated scores are generated.", "reviews": reviews}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)
    return current


def _status(submission: dict[str, Any]) -> str:
    scores = submission.get("scores", {})
    required = set(REVIEW_DIMENSIONS[:7])
    if submission.get("expected_abstention"):
        required.add("abstention_appropriateness")
    complete = all(scores.get(dimension) in range(1, 6) or scores.get(dimension) == "na" for dimension in required)
    return "completed" if complete else "in_progress"


def summarize_reviews(records: list[dict]) -> dict[str, Any]:
    all_reviews = [review for record in records for review in record.get("reviews", [])]
    completed_records = sum(record["review_status"] == "completed" for record in records)
    dimensions = {}
    for dimension in REVIEW_DIMENSIONS:
        values = [review.get("scores", {}).get(dimension) for review in all_reviews]
        values = [value for value in values if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 5]
        dimensions[dimension] = {"n": len(values), "mean": round(mean(values), 3) if values else None, "median": median(values) if values else None}
    paired = 0
    within_one = []
    by_record: dict[str, list[dict]] = {}
    for record in records:
        completed = [r for r in record.get("reviews", []) if r.get("status") == "completed"]
        if len(completed) >= 2:
            paired += 1
            for dimension in REVIEW_DIMENSIONS:
                ratings = [r.get("scores", {}).get(dimension) for r in completed]
                ratings = [x for x in ratings if isinstance(x, int) and not isinstance(x, bool)]
                if len(ratings) >= 2:
                    within_one.append(abs(ratings[0] - ratings[1]) <= 1)
    return {"records": len(records), "completed_records": completed_records, "pending_records": len(records) - completed_records, "review_submissions": len(all_reviews), "dimensions": dimensions, "agreement": {"measure": "proportion of paired numeric ratings within one point; descriptive, not chance-corrected", "paired_records": paired, "within_one_point": round(sum(within_one) / len(within_one), 3) if within_one else None, "paired_dimension_comparisons": len(within_one)}}

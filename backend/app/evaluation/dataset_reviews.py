"""Local review stores for training candidates and the independent eval set."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _load_store(path: Path, dataset_id: str) -> dict:
    if not path.exists():
        return {"schema_version": 1, "dataset_id": dataset_id, "reviews": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or data.get("dataset_id") != dataset_id or not isinstance(data.get("reviews"), dict):
        raise ValueError("Review file has an unsupported schema or dataset ID.")
    return data


def _latest(store: dict) -> dict[str, dict]:
    result = {}
    for record_id, history in store["reviews"].items():
        if isinstance(history, list) and history:
            result[record_id] = history[-1]
    return result


def _persist(path: Path, dataset_id: str, record_id: str, submission: dict, status: str) -> dict:
    store = _load_store(path, dataset_id)
    history = store["reviews"].setdefault(record_id, [])
    entry = {**submission, "review_status": status, "updated_at": datetime.now(timezone.utc).isoformat()}
    history.append(entry)
    store["description"] = "Reviewer-entered decisions only. No automatic approval is performed."
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(store, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)
    return entry


def load_training_bundle(data_dir: Path) -> tuple[dict, list[dict], dict[str, dict]]:
    root = data_dir / "training" / "phase8-v3"
    manifest = json.loads((root / "training_manifest.json").read_text(encoding="utf-8"))
    rows = _read_jsonl(root / "training_candidates.jsonl")
    store = _load_store(root / "training_reviews_local.json", manifest["dataset_id"])
    latest = _latest(store)
    return manifest, rows, latest


def training_review_payload(data_dir: Path) -> dict:
    manifest, rows, latest = load_training_bundle(data_dir)
    records = []
    for row in rows:
        review = latest.get(row["record_id"])
        records.append({**row, "dataset_id": manifest["dataset_id"], "review": review, "review_status": review["review_status"] if review else "pending"})
    excluded = manifest.get("excluded_records", [])
    counts = {"total": len(rows), "train": 0, "validation": 0, "pending": 0, "approved": 0, "rejected": 0, "corrected_pending_reapproval": 0, "excluded": len(excluded), "hard_negative_candidates": sum(len(row["negative_candidates"]) for row in rows), "hard_negatives_pending": 0, "hard_negatives_approved_irrelevant": 0, "hard_negatives_excluded_false_negative": 0}
    for row in records:
        if row["split"] in counts:
            counts[row["split"]] += 1
        if row["review_status"] == "pending":
            counts["pending"] += 1
        elif row["review_status"] == "corrected_pending_reapproval":
            counts["pending"] += 1
            counts["corrected_pending_reapproval"] += 1
        elif row["review_status"] in ("approved", "rejected"):
            counts[row["review_status"]] += 1
        reviewed = {item["chunk_id"]: item for item in (row.get("review") or {}).get("negative_reviews", [])}
        for negative in row["negative_candidates"]:
            decision = reviewed.get(negative["chunk_id"])
            if decision is None or decision.get("is_irrelevant") is None:
                counts["hard_negatives_pending"] += 1
            elif decision["is_irrelevant"]:
                counts["hard_negatives_approved_irrelevant"] += 1
            else:
                counts["hard_negatives_excluded_false_negative"] += 1
    review_store_path = data_dir / "training" / "phase8-v3" / "training_reviews_local.json"
    return {"dataset_id": manifest["dataset_id"], "dataset_sha256": manifest["candidate_jsonl_sha256"], "manifest": manifest, "records": records, "counts": counts, "excluded_records": excluded, "review_store_path": str(review_store_path)}


def save_training_review(data_dir: Path, candidate: dict, previous: dict | None, submission: dict) -> dict:
    negative_ids = {row["chunk_id"] for row in candidate["negative_candidates"]}
    received = {row["chunk_id"] for row in submission["negative_reviews"]}
    if negative_ids != received:
        raise ValueError("Review every hard-negative candidate exactly once before submitting.")
    decision = submission["decision"]
    if decision == "approve":
        if submission["scientifically_accurate"] is not True or submission["positive_answers_question"] is not True or submission["positive_sufficient_evidence"] is not True or submission["question_ambiguous"] is not False:
            raise ValueError("Approval requires accurate, answerable, sufficient evidence and a non-ambiguous question.")
        if any(row["is_irrelevant"] is None for row in submission["negative_reviews"]) or not any(row["is_irrelevant"] is True for row in submission["negative_reviews"]):
            raise ValueError("Review every negative and retain at least one genuinely irrelevant negative.")
        has_prior_correction=bool(previous and previous["review_status"]=="corrected_pending_reapproval")
        if has_prior_correction:
            if previous.get("reviewer_id")==submission["reviewer_id"]:
                raise ValueError("A corrected record must be approved by a different reviewer.")
            for field in ("corrected_question","corrected_positive_passage"):
                if submission.get(field) and submission[field]!=previous.get(field):
                    raise ValueError("A second reviewer cannot change corrections while approving; submit a new correction first.")
                submission[field]=previous.get(field,"")
        elif submission.get("corrected_question") or submission.get("corrected_positive_passage"):
            raise ValueError("Save corrections first, then approve the corrected record in a separate review.")
        status = "approved"
    elif decision == "correct":
        if not (submission.get("corrected_question", "").strip() or submission.get("corrected_positive_passage", "").strip()):
            raise ValueError("Provide a corrected question or passage, or reject the record.")
        if submission["question_ambiguous"] is True and not submission.get("corrected_question", "").strip():
            raise ValueError("A corrected record with an ambiguous question needs a replacement question.")
        status = "corrected_pending_reapproval"
    else:
        status = "rejected"
    root = data_dir / "training" / "phase8-v3"
    return _persist(root / "training_reviews_local.json", candidate["dataset_id"], submission["record_id"], submission, status)


def load_heldout_bundle(data_dir: Path) -> tuple[dict, list[dict], dict[str, dict]]:
    root = data_dir / "evaluation" / "phase8-independent-v2"
    manifest = json.loads((root / "evaluation_manifest.json").read_text(encoding="utf-8"))
    rows = _read_jsonl(root / "evaluation_candidates.jsonl")
    store = _load_store(root / "evaluation_reviews_local.json", manifest["dataset_id"])
    return manifest, rows, _latest(store)


def heldout_review_payload(data_dir: Path) -> dict:
    manifest, rows, latest = load_heldout_bundle(data_dir)
    records = [{**row, "dataset_id": manifest["dataset_id"], "review": latest.get(row["record_id"]), "review_status": latest[row["record_id"]]["review_status"] if row["record_id"] in latest else "pending"} for row in rows]
    counts = {"total": len(rows), "pending": 0, "reviewed": 0, "rejected": 0, "corrected_pending_reapproval": 0, "retrieval_ranking": 0, "abstention": 0}
    by_type = {}
    for row in records:
        counts[row["subset"]] += 1
        counts[row["review_status"]] += 1
        by_type[row["question_type"]] = by_type.get(row["question_type"], 0) + 1
    return {"dataset_id": manifest["dataset_id"], "dataset_sha256": manifest["candidate_jsonl_sha256"], "manifest": manifest, "records": records, "counts": counts, "counts_by_type": by_type, "review_store_path": str(data_dir / "evaluation" / "phase8-independent-v2" / "evaluation_reviews_local.json")}


def save_heldout_review(data_dir: Path, candidate: dict, previous: dict | None, submission: dict) -> dict:
    candidate_ids = {row["chunk_id"] for row in candidate["candidate_passages"]}
    received = {row["chunk_id"] for row in submission["relevance_reviews"]}
    if candidate_ids != received:
        raise ValueError("Review every candidate passage exactly once; for abstention cases there are no passages to label.")
    if submission["decision"] == "approve":
        if submission["question_clear"] is not True or submission["expected_behavior_correct"] is not True:
            raise ValueError("Approval requires confirming the question and expected behavior.")
        if candidate["answerable"] and not any(row["relevant"] is True for row in submission["relevance_reviews"]):
            raise ValueError("Answerable retrieval questions need at least one reviewer-confirmed relevant passage.")
        if any(row["relevant"] is None for row in submission["relevance_reviews"]):
            raise ValueError("Every candidate relevance judgment must be reviewed.")
        has_prior_correction=bool(previous and previous["review_status"]=="corrected_pending_reapproval")
        if has_prior_correction:
            if previous.get("reviewer_id")==submission["reviewer_id"]:
                raise ValueError("A corrected evaluation question must be approved by a different reviewer.")
            if submission.get("corrected_question") and submission["corrected_question"]!=previous.get("corrected_question"):
                raise ValueError("A second reviewer cannot change the correction while approving it.")
            submission["corrected_question"]=previous.get("corrected_question","")
        elif submission.get("corrected_question"):
            raise ValueError("Save a corrected question first, then approve it in a separate review.")
        status = "reviewed"
    elif submission["decision"] == "correct":
        if not submission.get("corrected_question", "").strip():
            raise ValueError("Provide the corrected question or reject this benchmark case.")
        status = "corrected_pending_reapproval"
    else:
        status = "rejected"
    root = data_dir / "evaluation" / "phase8-independent-v2"
    return _persist(root / "evaluation_reviews_local.json", candidate["dataset_id"], submission["record_id"], submission, status)


def gate_summary(data_dir: Path) -> dict:
    from app.evaluation.dataset_protocol import validate_training_dataset
    _, training, train_latest = load_training_bundle(data_dir)
    train_approved = sum(row["split"] == "train" and train_latest.get(row["record_id"], {}).get("review_status") == "approved" for row in training)
    validation_approved = sum(row["split"] == "validation" and train_latest.get(row["record_id"], {}).get("review_status") == "approved" for row in training)
    training_blockers = []
    if train_approved < 20:
        training_blockers.append(f"Need at least 20 approved training pairs; currently {train_approved}.")
    if validation_approved < 5:
        training_blockers.append(f"Need at least 5 approved source-grouped validation pairs; currently {validation_approved}.")
    protocol_errors=validate_training_dataset(data_dir)
    if protocol_errors:
        training_blockers.append("Dataset split protocol validation failed: " + "; ".join(protocol_errors[:5]))
    manifest, eval_rows, eval_latest = load_heldout_bundle(data_dir)
    reviewed = [row for row in eval_rows if eval_latest.get(row["record_id"], {}).get("review_status") == "reviewed"]
    counts_by_type = {}
    for row in reviewed:
        counts_by_type[row["question_type"]] = counts_by_type.get(row["question_type"], 0) + 1
    release_blockers = []
    if not 40 <= len(eval_rows) <= 60:
        release_blockers.append(f"Candidate benchmark must contain 40-60 independent cases; currently {len(eval_rows)}.")
    if len(reviewed) != len(eval_rows):
        release_blockers.append(f"All independent benchmark cases require human review; {len(reviewed)}/{len(eval_rows)} reviewed.")
    for required, minimum in (("straightforward_factual", 5), ("conceptual", 8), ("paraphrase", 5), ("difficult_retrieval", 5), ("ambiguous", 5), ("unanswerable", 5), ("out_of_domain", 5)):
        if counts_by_type.get(required, 0) < minimum:
            release_blockers.append(f"Need at least {minimum} reviewed {required} cases; currently {counts_by_type.get(required, 0)}.")
    return {"exploratory_training": {"ready": not training_blockers, "approved_train_pairs": train_approved, "approved_validation_pairs": validation_approved, "protocol_errors":protocol_errors,"blockers": training_blockers}, "final_release_evaluation": {"ready": not release_blockers, "reviewed_independent_cases": len(reviewed), "counts_by_type": counts_by_type, "required_heldout_sources": manifest.get("source_group_count"), "blockers": release_blockers}}


def export_bundle(payload: dict, file_format: str) -> tuple[str, str]:
    if file_format == "json":
        return json.dumps(payload, indent=2, ensure_ascii=False) + "\n", "application/json"
    output = io.StringIO(newline="")
    records = payload["records"]
    if payload["dataset_id"].startswith("orbitiq-phase8-training"):
        fields = ["dataset_id","record_id","domain","question","positive_passage","positive_chunk_id","positive_source_url","positive_document_id","negative_candidates","split","provenance","review_status","review"]
    else:
        fields = ["dataset_id","record_id","domain","question","question_type","subset","question_group_id","expected_answer","expected_behavior","candidate_passages","relevance_judgments","split","provenance","review_status","review"]
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for record in records:
        writer.writerow({key: json.dumps(record.get(key), ensure_ascii=False) if isinstance(record.get(key), (list, dict)) else (record.get("query", "") if key == "question" and "query" in record else record.get(key, "")) for key in fields})
    return output.getvalue(), "text/csv; charset=utf-8"


def parse_import(content: str, file_format: str) -> list[dict]:
    if file_format == "json":
        value = json.loads(content)
        if isinstance(value, dict):
            if isinstance(value.get("records"), list):
                value = [row.get("review") for row in value["records"] if isinstance(row, dict) and row.get("review")]
            else:
                value = value.get("reviews")
        if not isinstance(value, list):
            raise ValueError("JSON import must contain a list or a reviews list.")
        result = [_clean_import(row) for row in value if isinstance(row, dict)]
        ids = [row.get("record_id") for row in result]
        if len(ids) != len(set(ids)):
            raise ValueError("Import contains duplicate review record IDs.")
        return result
    reader = csv.DictReader(io.StringIO(content))
    reviews = []
    for row in reader:
        raw = row.get("review_json")
        if raw:
            reviews.append(_clean_import(json.loads(raw)))
            continue
        if row.get("review"):
            reviews.append(_clean_import(json.loads(row["review"])))
    if not reviews:
        raise ValueError("CSV must include a review_json column exported by OrbitIQ.")
    ids = [row.get("record_id") for row in reviews]
    if len(ids) != len(set(ids)):
        raise ValueError("Import contains duplicate review record IDs.")
    return reviews


def _clean_import(review: dict) -> dict:
    allowed = {"record_id","reviewer_id","scientifically_accurate","positive_answers_question","positive_sufficient_evidence","question_ambiguous","decision","negative_reviews","corrected_question","corrected_positive_passage","comments","question_clear","expected_behavior_correct","relevance_reviews"}
    return {key: value for key, value in review.items() if key in allowed}


def digest_records(records: list[dict]) -> str:
    return hashlib.sha256(json.dumps(records, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

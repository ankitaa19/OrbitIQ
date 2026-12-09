#!/usr/bin/env python3
"""Prepare source-grouped, review-pending contrastive training candidates.

This does not call a model or train weights. Training remains gated until a
human verifies every query-to-passage alignment and hard-negative label.
"""
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.knowledge import load_chunks

EVAL = ROOT / "backend/data/evaluation"
OUT = ROOT / "backend/data/training/phase8"
DOMAIN_MAP = {
    "Satellites and Spacecraft": "Satellites and spacecraft", "Satellites and spacecraft": "Satellites and spacecraft",
    "Orbital Mechanics": "Orbital mechanics", "Orbital mechanics": "Orbital mechanics",
    "Space Missions and Exploration": "Missions and exploration", "Missions and exploration": "Missions and exploration",
    "Earth Observation and Space Applications": "Earth observation", "Earth observation": "Earth observation",
    "Space Environment and Astronomy": "Space environment", "Space environment": "Space environment", "Astronomy": "Astronomy",
}
STOP = {"a", "an", "and", "are", "as", "at", "be", "by", "does", "for", "from", "how", "in", "is", "it", "of", "on", "or", "the", "to", "what", "when", "where", "which", "why", "with"}


def tokens(value):
    return [word for word in re.findall(r"[a-z0-9]+", value.casefold()) if len(word) > 1 and word not in STOP]


def shingles(value):
    words = tokens(value)
    return set(zip(words, words[1:], words[2:], words[3:]))


def near_duplicate(left, right):
    if SequenceMatcher(None, left.casefold(), right.casefold()).ratio() >= 0.82:
        return True
    a, b = shingles(left), shingles(right)
    return bool(a and b and len(a & b) / len(a | b) >= 0.45)


def hash_split(source_id, domain):
    digest = int(hashlib.sha256(f"phase8-v1:{domain}:{source_id}".encode()).hexdigest()[:8], 16) % 10
    return "test" if digest >= 8 else "validation" if digest >= 6 else "train"


def main():
    chunks = load_chunks(ROOT / "backend/data")
    by_document = defaultdict(list)
    for chunk in chunks:
        by_document[chunk["document_id"]].append(chunk)
    heldout = [row["question"] for split in ("validation", "test") for row in json.loads((EVAL / f"phase5_{split}_queries.json").read_text())["queries"]]
    candidates = []
    excluded = []
    dev = json.loads((EVAL / "phase5_development_queries.json").read_text())["queries"]
    seed_faqs = json.loads((ROOT / "backend/data/faqs/faqs.json").read_text(encoding="utf-8"))
    source_rows = [(row["question"], row.get("domain", ""), row["expected_document_ids"], "development_query", row["query_id"], row["question"], "author_curated_source_label_pending_passage_review") for row in dev]
    source_rows += [(row["question"], row.get("category", ""), [row["source_id"]], "reviewed_seed_faq", row["faq_id"], row["question"] + " " + row["answer"], "seed_FAQ_reviewed_source_link_pending_passage_review") for row in seed_faqs]

    for question, raw_domain, doc_ids, provenance, origin_id, selection_text, review_status in source_rows:
        duplicate = next((other for other in heldout if near_duplicate(question, other)), None)
        if duplicate:
            excluded.append({"origin_id": origin_id, "question": question, "reason": "near_duplicate_of_existing_validation_or_test_question", "matching_question": duplicate})
            continue
        domain = DOMAIN_MAP.get(raw_domain, raw_domain)
        for document_id in doc_ids:
            passages = by_document.get(document_id, [])
            if not passages:
                excluded.append({"origin_id": origin_id, "question": question, "reason": "labeled_source_missing_from_search_corpus", "document_id": document_id})
                continue
            q_terms = set(tokens(selection_text))
            positive = max(passages, key=lambda row: (len(q_terms & set(tokens(row["chunk_text"]))), len(row["chunk_text"])))
            overlap = len(q_terms & set(tokens(positive["chunk_text"]))) / max(1, len(q_terms))
            same_domain = [row for row in chunks if row["document_id"] != document_id and (DOMAIN_MAP.get(row.get("category", ""), row.get("category", "")) == domain)]
            negative_candidates = sorted(same_domain, key=lambda row: (-len(set(tokens(question)) & set(tokens(row["chunk_text"]))), row["chunk_id"]))[:2]
            candidates.append({
                "pair_id": f"{provenance}:{origin_id}:{document_id}", "query": question, "domain": domain,
                "positive_document_id": document_id, "positive_chunk_id": positive["chunk_id"], "positive_passage": positive["chunk_text"],
                "positive_source_url": positive["source_url"], "positive_term_overlap": round(overlap, 4),
                "positive_verification_status": "pending_human_passage_alignment_review", "negative_candidates": [
                    {"chunk_id": row["chunk_id"], "document_id": row["document_id"], "passage": row["chunk_text"], "source_url": row["source_url"], "label_status": "candidate_not_verified_as_negative"}
                    for row in negative_candidates
                ],
                "negative_verification_status": "pending_human_false_negative_review", "source_group": document_id,
                "split": hash_split(document_id, domain), "provenance": provenance, "origin_id": origin_id,
                "query_review_status": review_status, "training_eligible": False,
            })

    ids = [row["pair_id"] for row in candidates]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate candidate pair IDs detected.")
    for row in candidates:
        for split_name in ("validation", "test"):
            if row["split"] == "train" and any(near_duplicate(row["query"], q["question"]) for q in json.loads((EVAL / f"phase5_{split_name}_queries.json").read_text())["queries"]):
                raise ValueError(f"Held-out query leakage detected for {row['pair_id']}.")
    source_splits = defaultdict(set)
    for row in candidates:
        source_splits[row["source_group"]].add(row["split"])
    leakage = {source: sorted(splits) for source, splits in source_splits.items() if len(splits) > 1}
    if leakage:
        raise ValueError(f"Source-group split leakage: {leakage}")

    candidates.sort(key=lambda row: row["pair_id"])
    data_bytes = "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in candidates).encode()
    pair_sha = hashlib.sha256(data_bytes).hexdigest()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "training_candidates.jsonl").write_bytes(data_bytes)
    review_fields = ["pair_id", "split", "domain", "query", "positive_chunk_id", "positive_source_url", "positive_passage", "positive_term_overlap", "positive_relevant_1to5", "positive_review_status", "negative_chunk_ids", "negative_passages", "negative_review_status", "reviewer", "notes"]
    with (OUT / "training_review_worksheet.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=review_fields)
        writer.writeheader()
        for row in candidates:
            writer.writerow({"pair_id": row["pair_id"], "split": row["split"], "domain": row["domain"], "query": row["query"], "positive_chunk_id": row["positive_chunk_id"], "positive_source_url": row["positive_source_url"], "positive_passage": row["positive_passage"], "positive_term_overlap": row["positive_term_overlap"], "positive_relevant_1to5": "", "positive_review_status": "pending", "negative_chunk_ids": json.dumps([n["chunk_id"] for n in row["negative_candidates"]]), "negative_passages": json.dumps(row["negative_candidates"], ensure_ascii=False), "negative_review_status": "pending", "reviewer": "", "notes": "Confirm the passage directly answers the query. Reject any negative that is also relevant."})

    existing_test = json.loads((EVAL / "phase5_test_queries.json").read_text())["queries"]
    status_counts = Counter(row["query_review_status"] for row in candidates)
    manifest = {
        "schema_version": 1, "dataset_id": "orbitiq-phase8-source-grouped-candidates-v1",
        "source_artifacts_unchanged": ["phase5_development_queries.json", "phase5_validation_queries.json", "phase5_test_queries.json", "faqs.json"],
        "candidate_count": len(candidates), "query_count": len({row["query"] for row in candidates}),
        "rows_by_split": dict(Counter(row["split"] for row in candidates)),
        "positive_source_groups_by_split": {split: sorted({row["source_group"] for row in candidates if row["split"] == split}) for split in ("train", "validation", "test")},
        "source_group_leakage": leakage, "excluded_near_duplicates": excluded,
        "domain_counts": dict(Counter(row["domain"] for row in candidates)), "query_provenance_counts": dict(Counter(row["provenance"] for row in candidates)),
        "query_review_status_counts": dict(status_counts), "positive_passage_alignment_reviews_pending": len(candidates),
        "hard_negative_labels_pending": sum(len(row["negative_candidates"]) for row in candidates),
        "existing_heldout_questions_count": len(existing_test), "new_independently_reviewed_heldout_questions": 0,
        "candidate_jsonl_sha256": pair_sha, "candidate_data_is_human_verified": False,
        "training_gate_passed": False,
        "training_gate_blockers": ["Every candidate positive passage requires direct human relevance confirmation.", "Every hard negative requires review to exclude false negatives.", "No new independently reviewed 40-60 query held-out benchmark is available; original held-out questions remain untouched."],
        "quality_notes": ["Questions and passages are selected from existing project artifacts; no scientific claims were generated.", "Source-level relevance labels do not establish passage-level alignment.", "Four-token shingle and sequence similarity checks are heuristic and cannot identify every semantic paraphrase.", "The original validation and test artifacts are not changed or used for gradient updates."],
    }
    (OUT / "training_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: manifest[key] for key in ("candidate_count", "rows_by_split", "domain_counts", "query_provenance_counts", "excluded_near_duplicates", "training_gate_passed", "training_gate_blockers", "candidate_jsonl_sha256")}, indent=2))


if __name__ == "__main__":
    main()

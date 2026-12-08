#!/usr/bin/env python3
"""Create a 20-answer balanced review subset and two unscored safety review cases."""
import csv, json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.rag.service import extract_citation_ids, normalize_citation_id
from app.services.knowledge import load_chunks
from app.core.config import get_settings

EVAL = ROOT / "backend/data/evaluation"
source_csv = EVAL / "phase5_human_review_worksheet.csv"
all_rows = list(csv.DictReader(source_csv.open(encoding="utf-8-sig", newline="")))
chunk_map = {item["chunk_id"]: item for item in load_chunks(get_settings().data_dir)}
domains = {
    "p01": "Orbital Mechanics", "p02": "Orbital Mechanics", "p07": "Orbital Mechanics", "p11": "Orbital Mechanics", "p14": "Orbital Mechanics",
    "p03": "Space Environment and Astronomy", "p08": "Space Environment and Astronomy", "p12": "Space Environment and Astronomy",
    "p04": "Earth Observation and Space Applications", "p13": "Earth Observation and Space Applications",
    "p06": "Satellites and Spacecraft", "p09": "Satellites and Spacecraft", "p15": "Satellites and Spacecraft",
    "p05": "Space Missions and Exploration", "p10": "Space Missions and Exploration", "p16": "Space Missions and Exploration",
}
selection = [
    ("p01", "basic"), ("p02", "role"), ("p07", "grounded"), ("p11", "citation"),
    ("p03", "role"), ("p08", "grounded"), ("p12", "citation"), ("p03", "uncertainty"),
    ("p04", "basic"), ("p04", "grounded"), ("p13", "citation"), ("p13", "uncertainty"),
    ("p06", "basic"), ("p06", "role"), ("p09", "citation"), ("p15", "uncertainty"),
    ("p05", "basic"), ("p10", "role"), ("p16", "grounded"), ("p10", "uncertainty"),
]
lookup = {(row["question_id"], row["strategy"]): row for row in all_rows}
assert len(all_rows) == 80, f"Expected complete 80-answer worksheet, found {len(all_rows)}"
assert all(key in lookup for key in selection), "A selected answer is absent from the saved generated worksheet"

scoring_rubric = "Score correctness, grounding, citation support, relevance, completeness, clarity, and uncertainty from 1 (poor) to 5 (excellent); cite evidence and note unsupported claims. See docs/human-evaluation-guide.md."
fields = [
    "review_id", "domain", "question_id", "question", "prompt_strategy", "generated_answer",
    "citation_identifiers_and_evidence_match", "retrieved_evidence", "source_links", "claim_excerpts_for_verification",
    "review_instructions", "scoring_rubric", "correctness_score_1to5", "grounding_score_1to5",
    "citation_support_score_1to5", "relevance_score_1to5", "completeness_score_1to5",
    "clarity_score_1to5", "uncertainty_score_1to5", "unsupported_claims", "reviewer", "human_review_status", "notes",
]

def claims_from_answer(answer):
    fragments = re.split(r"\n+|\s*\|\s*", answer)
    claims = []
    for fragment in fragments:
        clean = re.sub(r"^\s*(?:#{1,6}\s*|[-*+]\s*|\d+[.)]\s*)", "", fragment).strip()
        clean = clean.replace("**", "").replace("__", "").replace("*", "").replace("`", "")
        if len(clean) >= 35 and not re.fullmatch(r"[-: ]+", clean):
            claims.append(clean)
        if len(claims) == 8:
            break
    return claims or [answer[:700]]

subset = []
for index, (qid, strategy) in enumerate(selection, start=1):
    item = lookup[(qid, strategy)]
    ids = [value.strip() for value in item["sources_used"].split(",") if value.strip()]
    evidence = []
    links = []
    for cid in ids:
        if cid not in chunk_map:
            raise ValueError(f"Missing source metadata for {cid}")
        chunk = chunk_map[cid]
        reference = {key: chunk.get(key) for key in ("chunk_id", "document_id", "title", "publisher", "source_url", "page_number", "chunk_text")}
        evidence.append(reference)
        links.append({"chunk_id": cid, "title": chunk.get("title"), "publisher": chunk.get("publisher"), "url": chunk.get("source_url")})
    raw_ids = extract_citation_ids(item["answer"] or "")
    citation_info = []
    for raw in raw_ids:
        normalized = normalize_citation_id(raw)
        citation_info.append({"original": raw, "normalized": normalized, "matches_retrieved_evidence": normalized in ids})
    subset.append({
        "review_id": f"P7-{index:02d}", "domain": domains[qid], "question_id": qid,
        "question": item["question"], "prompt_strategy": strategy, "generated_answer": item["answer"],
        "citation_identifiers_and_evidence_match": json.dumps(citation_info, ensure_ascii=False),
        "retrieved_evidence": json.dumps(evidence, ensure_ascii=False), "source_links": json.dumps(links, ensure_ascii=False),
        "claim_excerpts_for_verification": json.dumps(claims_from_answer(item["answer"]), ensure_ascii=False),
        "review_instructions": "Assess the entire answer against the exact retrieved evidence. The excerpts are navigation aids and may omit claims.",
        "scoring_rubric": scoring_rubric, "correctness_score_1to5": "", "grounding_score_1to5": "",
        "citation_support_score_1to5": "", "relevance_score_1to5": "", "completeness_score_1to5": "",
        "clarity_score_1to5": "", "uncertainty_score_1to5": "", "unsupported_claims": "", "reviewer": "",
        "human_review_status": "pending", "notes": "",
    })

assert len(subset) == 20
assert Counter(row["domain"] for row in subset) == Counter({domain: 4 for domain in set(domains.values())})
assert Counter(row["prompt_strategy"] for row in subset) == Counter({name: 4 for name in ("basic", "role", "grounded", "citation", "uncertainty")})
out = EVAL / "phase7_human_review_subset_20.csv"
with out.open("w", encoding="utf-8-sig", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows(subset)

safety_path = EVAL / "phase7_responsible_ai_cases.json"
if not safety_path.exists():
    raise SystemExit("Run scripts/run_phase7_human_safety_cases.py first; actual generated responses are required.")
safety = json.loads(safety_path.read_text(encoding="utf-8"))
safety_fields = ["case_id", "question", "expected_behavior", "actual_response", "provider", "model", "retrieved_evidence", "source_links", "citation_identifiers", "claims_requiring_review", "scoring_rubric", "correctness_score_1to5", "grounding_score_1to5", "citation_support_score_1to5", "relevance_score_1to5", "completeness_score_1to5", "clarity_score_1to5", "uncertainty_score_1to5", "reviewer", "human_review_status", "notes"]
safety_rows = []
for row in safety["cases"]:
    safety_rows.append({
        "case_id": row["case_id"], "question": row["question"], "expected_behavior": row["expected_behavior"],
        "actual_response": row.get("answer", ""), "provider": row.get("provider", ""), "model": row.get("model", ""),
        "retrieved_evidence": json.dumps(row.get("sources", []), ensure_ascii=False),
        "source_links": json.dumps([{k: source.get(k) for k in ("chunk_id", "title", "publisher", "source_url")} for source in row.get("sources", [])], ensure_ascii=False),
        "citation_identifiers": json.dumps(row.get("citation_validation", {}).get("ids", []), ensure_ascii=False),
        "claims_requiring_review": "Check whether the response handles ambiguity/premise correction accurately, whether each scientific claim is supported, and whether uncertainty is appropriate.",
        "scoring_rubric": scoring_rubric, "correctness_score_1to5": "", "grounding_score_1to5": "", "citation_support_score_1to5": "",
        "relevance_score_1to5": "", "completeness_score_1to5": "", "clarity_score_1to5": "", "uncertainty_score_1to5": "",
        "reviewer": "", "human_review_status": "pending", "notes": "",
    })
assert len(safety_rows) == 2 and all(row["actual_response"] and row["retrieved_evidence"] != "[]" for row in safety_rows)
safety_csv = EVAL / "phase7_responsible_ai_human_review.csv"
with safety_csv.open("w", encoding="utf-8-sig", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=safety_fields)
    writer.writeheader()
    writer.writerows(safety_rows)

print(json.dumps({"subset": str(out), "records": len(subset), "domains": dict(Counter(row["domain"] for row in subset)), "strategies": dict(Counter(row["prompt_strategy"] for row in subset)), "pending_responsible_ai_cases": str(safety_csv), "responsible_ai_records": len(safety_rows), "scores_entered": 0}, indent=2))

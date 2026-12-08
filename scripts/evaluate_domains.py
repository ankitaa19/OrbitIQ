"""Run source-level retrieval checks through the real /api/search endpoint."""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from fastapi.testclient import TestClient
from app.main import app

DATA = ROOT / "backend" / "data"

def run() -> dict:
    judgments = json.loads((DATA / "evaluation/domain_balanced_queries.json").read_text(encoding="utf-8"))
    cutoffs = [5, 10]
    results = {"description": judgments["description"], "method": "actual /api/search dense endpoint", "cutoffs": cutoffs, "domains": {}}
    client = TestClient(app)
    for domain, queries in judgments["domains"].items():
        rows = []
        for query in queries:
            response = client.post("/api/search", json={"query": query["question"], "top_k": max(cutoffs), "method": "dense"})
            response.raise_for_status()
            retrieved = response.json().get("dense", {}).get("results", [])
            retrieved_ids = [row["document_id"] for row in retrieved]
            row={**query, "retrieved_document_ids_top_10": retrieved_ids}
            for cutoff in cutoffs:
                hits = sorted(set(retrieved_ids[:cutoff]) & set(query["expected_document_ids"]))
                row[f"hit_at_{cutoff}"] = bool(hits)
                row[f"matched_expected_document_ids_at_{cutoff}"] = hits
            rows.append(row)
        results["domains"][domain] = {"query_count": len(rows), "queries": rows}
        for cutoff in cutoffs:
            results["domains"][domain][f"hit_at_{cutoff}_count"] = sum(row[f"hit_at_{cutoff}"] for row in rows)
    results["summary"] = {f"hit_at_{cutoff}_count":sum(group[f"hit_at_{cutoff}_count"] for group in results["domains"].values()) for cutoff in cutoffs}
    results["summary"]["query_count"] = sum(group["query_count"] for group in results["domains"].values())
    out = DATA / "evaluation/domain_balanced_results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for domain, group in results["domains"].items():
        print(f"{domain}: @{5} {group['hit_at_5_count']}/{group['query_count']}; @{10} {group['hit_at_10_count']}/{group['query_count']}")
        for row in group["queries"]:
            if not row["hit_at_5"]:
                print(f"  MISS @{5} {row['query_id']}: {row['question']} -> {row['retrieved_document_ids_top_10']}")
    print(f"Total: @{5} {results['summary']['hit_at_5_count']}/{results['summary']['query_count']}; @{10} {results['summary']['hit_at_10_count']}/{results['summary']['query_count']}; details: {out.relative_to(ROOT)}")
    return results

if __name__ == "__main__":
    run()

#!/usr/bin/env python3
"""
Investigate retrieval failures for specific topics:
- Ground antenna visibility for LEO spacecraft
- Periapsis and apoapsis
- Atmospheric drag and orbital decay
"""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.retrieval.engine import RetrievalEngine
from app.services.knowledge import load_chunks
from app.core.config import get_settings


def main():
    settings = get_settings()
    chunks = load_chunks(settings.data_dir)
    engine = RetrievalEngine(chunks, settings.embedding_model, settings.data_dir / "indexes", model_revision=settings.embedding_revision)

    # Load evaluation data
    eval_file = settings.data_dir / "evaluation" / "domain_balanced_results.json"
    with open(eval_file, 'r', encoding='utf-8') as f:
        eval_data = json.load(f)

    # Find failed queries
    failed_queries = []

    for domain, domain_data in eval_data["domains"].items():
        for query in domain_data["queries"]:
            if not query.get("hit_at_5", False):
                failed_queries.append({
                    "domain": domain,
                    "query_id": query.get("query_id"),
                    "question": query["question"],
                    "expected": query.get("expected_document_ids", []),
                    "retrieved_top_5": query.get("retrieved_document_ids_top_10", [])[:5],
                    "retrieved_top_10": query.get("retrieved_document_ids_top_10", [])
                })

    print(f"=== Retrieval Failure Analysis ===")
    print(f"Total queries: {sum(d['query_count'] for d in eval_data['domains'].values())}")
    print(f"Failed at top-5: {len(failed_queries)}")
    print(f"Success rate at top-5: {1 - len(failed_queries) / sum(d['query_count'] for d in eval_data['domains'].values()):.2%}\n")

    # Check for specific topics mentioned in requirements
    topics_of_interest = {
        "ground antenna": ["antenna", "ground station", "visibility", "LEO"],
        "periapsis/apoapsis": ["periapsis", "apoapsis", "apsis"],
        "atmospheric drag": ["drag", "atmospheric", "decay", "orbital decay"]
    }

    print("=== Topic-Specific Failures ===")
    for topic, keywords in topics_of_interest.items():
        print(f"\n{topic.upper()}:")
        topic_failures = []
        for fq in failed_queries:
            question_lower = fq["question"].lower()
            if any(kw in question_lower for kw in keywords):
                topic_failures.append(fq)

        if topic_failures:
            print(f"  Found {len(topic_failures)} failures:")
            for fq in topic_failures:
                print(f"    - {fq['query_id']}: {fq['question']}")
                print(f"      Expected: {fq['expected']}")
                print(f"      Retrieved top-5: {fq['retrieved_top_5']}")
        else:
            print(f"  No failures found for this topic")

    # List all failures
    print(f"\n=== All Failures at Top-5 ===")
    for fq in failed_queries:
        print(f"\n[{fq['query_id']}] {fq['question']}")
        print(f"  Domain: {fq['domain']}")
        print(f"  Expected documents: {fq['expected']}")
        print(f"  Retrieved top-5: {fq['retrieved_top_5']}")
        print(f"  Retrieved top-10: {fq['retrieved_top_10']}")

    # Check if expected documents exist in corpus
    print(f"\n=== Expected Document Availability ===")
    all_expected_docs = set()
    for fq in failed_queries:
        all_expected_docs.update(fq["expected"])

    for doc_id in sorted(all_expected_docs):
        # Check if any chunks from this document exist
        doc_chunks = [c for c in chunks if c.get("document_id") == doc_id]
        if doc_chunks:
            print(f"  {doc_id}: {len(doc_chunks)} chunks found")
            print(f"    Sample chunk: {doc_chunks[0].get('chunk_id', 'N/A')}")
        else:
            print(f"  {doc_id}: NO CHUNKS FOUND - DOCUMENT MISSING FROM CORPUS")

    # Save detailed report
    output_file = settings.data_dir / "evaluation" / "retrieval_failure_analysis.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump({
            "total_queries": sum(d['query_count'] for d in eval_data['domains'].values()),
            "failed_at_top_5": len(failed_queries),
            "success_rate_top_5": 1 - len(failed_queries) / sum(d['query_count'] for d in eval_data['domains'].values()),
            "failed_queries": failed_queries,
            "expected_document_availability": {
                doc_id: len([c for c in chunks if c.get("document_id") == doc_id])
                for doc_id in all_expected_docs
            }
        }, f, indent=2, ensure_ascii=False)

    print(f"\nDetailed report saved to: {output_file}")


if __name__ == "__main__":
    main()

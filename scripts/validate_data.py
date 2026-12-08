"""Validate both corpora and write reproducible source and quality reports."""
import json
import sys
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.knowledge import load_chunks, load_faqs

DATA = ROOT / "backend" / "data"
DOMAIN_NAMES = {
    "Satellites and Spacecraft": "Satellites and Spacecraft",
    "Orbital Mechanics": "Orbital Mechanics",
    "Space Missions and Exploration": "Space Missions and Exploration",
    "Earth Observation and Space Applications": "Earth Observation and Space Applications",
    "Space Environment and Astronomy": "Space Environment and Astronomy",
    "Space environment and astronomy": "Space Environment and Astronomy",
    "Satellites and spacecraft": "Satellites and Spacecraft",
    "Orbital mechanics": "Orbital Mechanics",
    "Missions and exploration": "Space Missions and Exploration",
    "Earth observation": "Earth Observation and Space Applications",
    "Space environment": "Space Environment and Astronomy",
    "Astronomy": "Space Environment and Astronomy",
}

def run() -> dict:
    seed = [json.loads(line) for line in (DATA / "documents/chunks.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    chunks = load_chunks(DATA)
    generated = [row for row in chunks if row.get("source_approved") is True]
    faqs = load_faqs(DATA)
    manifest = json.loads((DATA / "documents/source_manifest.json").read_text(encoding="utf-8"))
    manifest_ids = [row["document_id"] for row in manifest]
    assert len(manifest_ids) == len(set(manifest_ids)), "duplicate manifest document IDs"
    assert len({row["chunk_id"] for row in chunks}) == len(chunks), "duplicate chunk IDs"
    assert len({row["faq_id"] for row in faqs}) == len(faqs), "duplicate FAQ IDs"

    chunks_by_doc = {}
    for chunk in chunks:
        required = ("document_id", "chunk_id", "chunk_text", "title", "category", "publisher", "source_url", "retrieval_date", "page_number", "license")
        assert all(key in chunk for key in required), f"missing chunk metadata: {chunk.get('chunk_id')}"
        assert chunk["chunk_text"].strip(), f"empty chunk: {chunk['chunk_id']}"
        assert chunk["source_url"].startswith("https://"), f"invalid source URL: {chunk['chunk_id']}"
        assert chunk["publisher"].strip(), f"missing publisher: {chunk['chunk_id']}"
        date.fromisoformat(chunk["retrieval_date"])
        chunks_by_doc.setdefault(chunk["document_id"], []).append(chunk)

    content_keys = [(row["source_url"], " ".join(unicodedata.normalize("NFKC", row["chunk_text"]).casefold().split())) for row in chunks]
    assert len(content_keys) == len(set(content_keys)), "duplicate normalized content for a source URL"
    internal_faq_sources = {"orbitiq-live-tracking-limitation": "docs/responsible-ai.md#live-satellite-tracking"}
    for faq in faqs:
        if faq["source_id"] in internal_faq_sources:
            assert faq["source_url"] == internal_faq_sources[faq["source_id"]], f"internal FAQ source mismatch: {faq['faq_id']}"
        else:
            assert faq["source_id"] in chunks_by_doc, f"invalid FAQ source: {faq['faq_id']}"
            assert faq["source_url"].startswith("https://"), f"invalid FAQ URL: {faq['faq_id']}"

    manifest_by_doc = {row["document_id"]: row for row in manifest}
    seed_doc_ids = {row["document_id"] for row in seed}
    generated_doc_ids = {row["document_id"] for row in generated}
    source_rows = []
    faq_mismatches = []
    for doc_id, doc_chunks in sorted(chunks_by_doc.items()):
        representative = doc_chunks[0]
        source = manifest_by_doc.get(doc_id, {})
        urls = {row["source_url"] for row in doc_chunks}
        assert len(urls) == 1, f"document ID maps to multiple URLs: {doc_id}"
        source_url = next(iter(urls))
        source_rows.append({
            "document_id": doc_id,
            "title": source.get("title", representative["title"]),
            "category": representative["category"],
            "subject_domain": source.get("subject_domain", representative["category"]),
            "coverage_domain": source.get("coverage_domain", DOMAIN_NAMES.get(representative["category"], "Uncategorized")),
            "publisher": representative["publisher"],
            "source_url": source_url,
            "retrieval_date": max(row["retrieval_date"] for row in doc_chunks),
            "publication_date": source.get("publication_date"),
            "license": representative["license"],
            "corpus": "seed and approved generated" if doc_id in seed_doc_ids and doc_id in generated_doc_ids else ("reviewed seed" if doc_id in seed_doc_ids else "approved generated"),
            "generated_chunk_count": sum(row.get("source_approved") is True for row in doc_chunks),
            "seed_chunk_count": sum(row.get("source_approved") is not True for row in doc_chunks),
            "access_status": source.get("access_status", "seed source retained; current accessibility not rechecked"),
            "rights_review": source.get("rights_review", "Reviewed seed summary retained; source terms should be checked before new ingestion."),
        })
    source_by_doc = {row["document_id"]: row for row in source_rows}
    for faq in faqs:
        if faq["source_id"] in internal_faq_sources:
            continue
        if faq["source_url"] != source_by_doc[faq["source_id"]]["source_url"]:
            faq_mismatches.append(faq["faq_id"])

    generated_sources = [source for source in source_rows if source["corpus"] == "approved generated"]
    publisher_docs = Counter(row["publisher"] for row in source_rows)
    generated_publisher_docs = Counter(row["publisher"] for row in generated_sources)
    domain_docs = Counter(row["coverage_domain"] for row in source_rows)
    generated_domain_docs = Counter(row["coverage_domain"] for row in generated_sources)
    domain_chunks = Counter()
    for row in source_rows:
        domain_chunks[row["coverage_domain"]] += row["generated_chunk_count"] + row["seed_chunk_count"]
    domain_faqs = Counter(DOMAIN_NAMES.get(row["category"], row["category"]) for row in faqs)
    if "Limitations" in domain_faqs:
        domain_faqs["Product limitations"] = domain_faqs.pop("Limitations")
    faq_categories = Counter(row["category"] for row in faqs)
    short_chunks = [row["chunk_id"] for row in chunks if len(row["chunk_text"]) < 200]
    long_chunks = [row["chunk_id"] for row in chunks if len(row["chunk_text"]) > 1800]
    chunk_lengths = sorted(len(row["chunk_text"]) for row in chunks)
    assert not long_chunks, f"oversized chunks: {long_chunks[:5]}"
    approved_manifest = [row for row in manifest if row.get("allow_ingest") is True]
    no_chunks = sorted(set(row["document_id"] for row in approved_manifest) - generated_doc_ids)
    assert not no_chunks, f"approved sources produced no chunks: {no_chunks}"
    assert len({row["source_url"] for row in source_rows}) == len(source_rows), "multiple document IDs share a source URL"

    source_payload = {
        "retrieval_date": date.today().isoformat(),
        "source_count": len(source_rows),
        "seed_source_count": len(seed_doc_ids),
        "generated_source_count": len(generated_doc_ids),
        "sources": source_rows,
        "not_ingested_candidates": [row for row in manifest if row.get("allow_ingest") is not True],
    }
    (DATA / "documents/sources.json").write_text(json.dumps(source_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    excluded = [row for row in manifest if str(row.get("eligibility_status", "")).startswith("excluded-")]
    inaccessible = [row for row in manifest if row.get("access_status", "").endswith("content-not-found")]
    seed_only = [row for row in manifest if row.get("eligibility_status") == "retained-seed-only-not-selected"]
    retrieval_file = DATA / "evaluation/domain_balanced_results.json"
    retrieval = json.loads(retrieval_file.read_text(encoding="utf-8")) if retrieval_file.exists() else None
    lines = [
        "# OrbitIQ data quality report", "", f"Generated on {date.today().isoformat()} by `scripts/validate_data.py`.", "",
        "## Corpus counts", "",
        f"- Reviewed seed: {len(seed)} chunks across {len(seed_doc_ids)} source documents.",
        f"- Approved generated: {len(generated)} chunks across {len(generated_doc_ids)} source documents.",
        f"- Total searchable: {len(chunks)} chunks across {len(source_rows)} source documents and {len({row['source_url'] for row in source_rows})} distinct URLs.",
        f"- FAQs: {len([row for row in faqs if row.get('provenance') is None])} reviewed seed + {len([row for row in faqs if row.get('provenance')])} AI-assisted, source-grounded Phase 3 FAQs = {len(faqs)}.",
        f"- Chunk lengths: min {chunk_lengths[0]}, median {chunk_lengths[len(chunks)//2]}, max {chunk_lengths[-1]} characters; {len(short_chunks)} under 200 characters; 0 over 1,800.",
        "", "## Source documents by publisher", "",
    ]
    lines.extend(f"- {publisher}: {count} documents" for publisher, count in sorted(publisher_docs.items()))
    lines += ["", "Newly ingested Phase 3 documents by publisher", ""]
    lines.extend(f"- {publisher}: {count} documents" for publisher, count in sorted(generated_publisher_docs.items()))
    lines += ["", "## Coverage by knowledge domain", "", "| Domain | New documents | All documents | Searchable chunks | FAQs | Hit@5 | Hit@10 |", "|---|---:|---:|---:|---:|---:|---:|"]
    for domain in ("Satellites and Spacecraft", "Orbital Mechanics", "Space Missions and Exploration", "Earth Observation and Space Applications", "Space Environment and Astronomy"):
        evaluation = retrieval.get("domains", {}).get(domain, {}) if retrieval else {}
        hit5 = f"{evaluation['hit_at_5_count']}/{evaluation['query_count']}" if evaluation else "—"
        hit10 = f"{evaluation['hit_at_10_count']}/{evaluation['query_count']}" if evaluation else "—"
        lines.append(f"| {domain} | {generated_domain_docs[domain]} | {domain_docs[domain]} | {domain_chunks[domain]} | {domain_faqs[domain]} | {hit5} | {hit10} |")
    lines.append(f"| Product limitations | 0 | 0 | 0 | {domain_faqs['Product limitations']} | — | — |")
    lines += ["", "## Source documents by knowledge domain", ""]
    lines.extend(f"- {domain}: {count} documents" for domain, count in sorted(domain_docs.items()))
    lines += ["", "## FAQ distribution by knowledge domain", ""]
    lines.extend(f"- {domain}: {count} FAQs" for domain, count in sorted(domain_faqs.items()))
    lines += ["", "Category labels", ""]
    lines.extend(f"- {category}: {count} FAQs" for category, count in sorted(faq_categories.items()))
    lines += ["", "## Source review outcomes", "",
        f"- Explicitly approved and ingested: {len(approved_manifest)} source documents.",
        f"- Excluded after source/rights review: {len(excluded)} candidates.",
        f"- Inaccessible or not-found candidate pages: {len(inaccessible)}.",
        f"- Existing manifest entries retained as seed-only and not re-ingested: {len(seed_only)}.",
        "- NASA/NOAA reuse guidance was reviewed at publisher level; media and caption elements were removed, one explicitly reprinted copyrighted page was excluded, and sources with uncleared reuse terms were not ingested. ESA sources remain represented only by the original reviewed summaries.",
        "", "## Validation notes", "",
        "- Chunk IDs, metadata, URLs, retrieval dates, duplicate normalized content, source approvals, and FAQ source document references are validated by the script.",
        f"- Seed FAQ URL/document mismatch retained without changing reviewed seed data: {', '.join(faq_mismatches) if faq_mismatches else 'none'}.",
        "- Phase 3 FAQs are AI-assisted and source-grounded; human review is pending. Automated text similarity is not treated as proof of factual support.",
        "- Domain retrieval results are in `backend/data/evaluation/domain_balanced_results.json`; the 50 expected-source judgments are author-curated and not independent or panel verified.",
        (f"- Dense API source-level retrieval hits: @{5} {retrieval['summary']['hit_at_5_count']}/{retrieval['summary']['query_count']}; @{10} {retrieval['summary']['hit_at_10_count']}/{retrieval['summary']['query_count']}. Misses remain recorded in the result JSON." if retrieval else "- Run `scripts/evaluate_domains.py` to produce top-5/top-10 source-level retrieval checks."),
        "- Counts report distinct source documents/URLs separately from chunk counts.", "",
    ]
    report = "\n".join(lines)
    (ROOT / "docs/data-quality-report.md").write_text(report, encoding="utf-8")
    print(f"Validated {len(seed)} reviewed seed + {len(generated)} approved generated chunks ({len(chunks)} searchable), {len(source_rows)} source documents, {len(faqs)} FAQs; {len(excluded)} rejected/excluded, {len(inaccessible)} inaccessible; report: docs/data-quality-report.md")
    if faq_mismatches:
        print("Existing seed FAQ citation mismatch(s): " + ", ".join(faq_mismatches))
    return {"seed_chunks":len(seed),"generated_chunks":len(generated),"total_chunks":len(chunks),"source_documents":len(source_rows),"faqs":len(faqs),"inaccessible":len(inaccessible),"excluded":len(excluded)}

if __name__ == "__main__":
    run()

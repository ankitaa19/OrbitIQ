# OrbitIQ dataset

## Corpus layers

The knowledge base has four distinct content layers:

1. `backend/data/documents/chunks.jsonl` is the reviewed seed corpus. It remains unchanged: 23 chunks across 17 source documents.
2. `backend/data/processed/generated_chunks.jsonl` is the approved HTML text expansion: 171 chunks across 25 source documents. Each row retains its document ID, title, category, domain, publisher, source URL, retrieval date, publication date when available, page number, and reuse note.
3. `backend/data/faqs/faqs.json` contains 20 reviewed seed FAQs.
4. `backend/data/faqs/generated_faqs.json` contains 110 AI-assisted, source-grounded FAQs. Human review is pending; each entry records provenance, verification status, supporting document ID, primary source ID and URL, and difficulty.

The searchable combined set is **194 chunks across 42 distinct document IDs and 42 distinct source URLs**. FAQ total is **130**. Chunk counts are not source-document counts.

## Coverage

The latest reproducible counts are written by `scripts/validate_data.py` to `docs/data-quality-report.md`. They are also included here for convenience:

| Domain | Documents | Searchable chunks | FAQs |
|---|---:|---:|---:|
| Satellites and Spacecraft | 7 | 67 | 25 |
| Orbital Mechanics | 7 | 26 | 27 |
| Space Missions and Exploration | 7 | 38 | 23 |
| Earth Observation and Space Applications | 7 | 34 | 21 |
| Space Environment and Astronomy | 14 | 29 | 33 |
| Product limitations | 0 | 0 | 1 |

The higher document count in the final domain includes reviewed seed material about astronomy and planets. Chunk and FAQ counts remain balanced across domains.

## Publisher distribution

The 42 source documents are attributed to NASA Science (30), NASA (5), NOAA/NWS Space Weather Prediction Center (2), NASA eClips (1), NASA Earthdata (1), GPS.gov (1), ESA (1), and the European Space Agency (1). The ESA entries are existing reviewed seed summaries; no ESA page text was added in Phase 3.

## Retrieval judgments

`backend/data/evaluation/domain_balanced_queries.json` contains 50 authored checks, 10 per domain, with expected relevant source document IDs. The current dense API run retrieved an expected source in 47/50 cases at top 5 and 50/50 at top 10. Three top-5 misses (one satellite and two orbital mechanics questions) remain recorded in `backend/data/evaluation/domain_balanced_results.json`. Run `python scripts/evaluate_domains.py` from the repository root to reproduce the run. These judgments are useful regression checks but are not independently or panel validated and must not be presented as general retrieval accuracy.

## Known quality notes

- Four investigated NASA Basics of Space Flight candidate paths returned a not-found page and were excluded.
- Two ESA pages were not ingested because redistribution terms were not cleared. A NASA page explicitly stated its body was reprinted from a copyrighted encyclopedia and was excluded, and one multimedia page did not provide sufficiently clean text. One older Earthdata source URL redirected to a different document. The NASA eClips PDF remains represented by the reviewed summary only because its producer's full-text reuse terms were not cleared.
- Targeted seed correction: FAQ `faq-005` now references OrbitIQ's own live tracking limitation documentation (`docs/responsible-ai.md#live-satellite-tracking`), because it describes a product limitation rather than a NASA claim. All other reviewed seed FAQ records remain unchanged.
- Source-level relevance judgments and FAQ answers were authored for this project. Automated validation checks attribution and references but cannot prove every claim is fully supported.

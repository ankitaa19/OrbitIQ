# OrbitIQ data quality report

Generated on 2026-12-08 by `scripts/validate_data.py`.

## Corpus counts

- Reviewed seed: 23 chunks across 17 source documents.
- Approved generated: 171 chunks across 25 source documents.
- Total searchable: 194 chunks across 42 source documents and 42 distinct URLs.
- FAQs: 20 reviewed seed + 110 AI-assisted, source-grounded Phase 3 FAQs = 130.
- Chunk lengths: min 228, median 1795, max 1799 characters; 0 under 200 characters; 0 over 1,800.

## Source documents by publisher

- ESA: 1 documents
- European Space Agency: 1 documents
- GPS.gov: 1 documents
- NASA: 5 documents
- NASA Earthdata: 1 documents
- NASA Science: 30 documents
- NASA eClips: 1 documents
- NOAA / NWS Space Weather Prediction Center: 2 documents

Newly ingested Phase 3 documents by publisher

- NASA: 3 documents
- NASA Science: 20 documents
- NOAA / NWS Space Weather Prediction Center: 2 documents

## Coverage by knowledge domain

| Domain | New documents | All documents | Searchable chunks | FAQs | Hit@5 | Hit@10 |
|---|---:|---:|---:|---:|---:|---:|
| Satellites and Spacecraft | 6 | 7 | 67 | 25 | 9/10 | 10/10 |
| Orbital Mechanics | 4 | 7 | 26 | 27 | 8/10 | 10/10 |
| Space Missions and Exploration | 5 | 7 | 38 | 23 | 10/10 | 10/10 |
| Earth Observation and Space Applications | 5 | 7 | 34 | 21 | 10/10 | 10/10 |
| Space Environment and Astronomy | 5 | 14 | 29 | 33 | 10/10 | 10/10 |
| Product limitations | 0 | 0 | 0 | 1 | — | — |

## Source documents by knowledge domain

- Earth Observation and Space Applications: 7 documents
- Orbital Mechanics: 7 documents
- Satellites and Spacecraft: 7 documents
- Space Environment and Astronomy: 14 documents
- Space Missions and Exploration: 7 documents

## FAQ distribution by knowledge domain

- Earth Observation and Space Applications: 21 FAQs
- Orbital Mechanics: 27 FAQs
- Product limitations: 1 FAQs
- Satellites and Spacecraft: 25 FAQs
- Space Environment and Astronomy: 33 FAQs
- Space Missions and Exploration: 23 FAQs

Category labels

- Astronomy: 6 FAQs
- Earth observation: 21 FAQs
- Limitations: 1 FAQs
- Missions and exploration: 23 FAQs
- Orbital mechanics: 27 FAQs
- Satellites and spacecraft: 25 FAQs
- Space environment: 3 FAQs
- Space environment and astronomy: 24 FAQs

## Source review outcomes

- Explicitly approved and ingested: 25 source documents.
- Excluded after source/rights review: 10 candidates.
- Inaccessible or not-found candidate pages: 4.
- Existing manifest entries retained as seed-only and not re-ingested: 13.
- NASA/NOAA reuse guidance was reviewed at publisher level; media and caption elements were removed, one explicitly reprinted copyrighted page was excluded, and sources with uncleared reuse terms were not ingested. ESA sources remain represented only by the original reviewed summaries.

## Validation notes

- Chunk IDs, metadata, URLs, retrieval dates, duplicate normalized content, source approvals, and FAQ source document references are validated by the script.
- Seed FAQ URL/document mismatch retained without changing reviewed seed data: none.
- Phase 3 FAQs are AI-assisted and source-grounded; human review is pending. Automated text similarity is not treated as proof of factual support.
- Domain retrieval results are in `backend/data/evaluation/domain_balanced_results.json`; the 50 expected-source judgments are author-curated and not independent or panel verified.
- Dense API source-level retrieval hits: @5 47/50; @10 50/50. Misses remain recorded in the result JSON.
- Counts report distinct source documents/URLs separately from chunk counts.

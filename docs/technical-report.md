# Technical project report

> **Earlier technical overview:** use the current [Phase 6 independent audit](phase6-independent-audit-report.md) and [final academic report](final-academic-report.md) for verified current evaluation statistics and submission status.

## Problem and objectives

Space science questions can use varied wording and require evidence. OrbitIQ demonstrates how semantic retrieval can complement lexical search and how an LLM can be constrained by retrieved source material. It is an educational prototype, not an operational satellite service.

## Background

TF-IDF weights terms according to their frequency within a document and rarity across the collection. It is a useful sparse lexical baseline but can miss paraphrases. A sentence-transformer maps text to a dense vector so semantically similar expressions may be close even when their surface words differ. Normalizing vectors and taking their inner product yields cosine similarity. OrbitIQ uses FAISS `IndexFlatIP`, an exact inner-product index over normalized float32 embeddings. The `.faiss` index and JSON metadata sidecar are written under `backend/data/indexes/`; the configured immutable model revision and complete searchable chunk metadata/content are fingerprinted. Missing, corrupt, revision-mismatched, or dataset-mismatched artifacts are rebuilt.

## Dataset and preprocessing

The reviewed seed remains at 23 chunks across 17 documents and 20 FAQs, except for the targeted correction to `faq-005`'s product-limitation citation. Phase 3 adds 171 approved HTML chunks across 25 verified source documents and 110 AI-assisted, source-grounded FAQs (human review pending), for 194 searchable chunks across 42 documents and 130 FAQs. NASA, NASA Science, and NOAA/NWS SWPC page text was selected after accessibility, attribution, and reuse review. The two ESA source documents remain represented by seed summaries only; a third-party encyclopedia reprint, a multimedia page with insufficient clean text, a redirected page, and four not-found candidate paths were not ingested. Source-specific metadata includes title, publisher, URL, retrieval date, publication date when exposed by the page, domain, and reuse note. `load_chunks` validates every generated row against the exact approval registry before merging it with the seed. Chunk IDs are unique, and normalized duplicate content from the same URL is skipped. The FAISS fingerprint follows the combined searchable set and the pinned embedding revision.

The HTML cleaner removes navigation, page chrome, and multimedia/caption elements. PDF extraction and page-number preservation remain supported by the pipeline; no new PDF was ingested. The NASA eClips PDF candidate was retained as seed-summary-only because its producer's full-text reuse terms were not cleared. The generated corpus is HTML.

## Retrieval and RAG

Both retrieval approaches rank the same chunk collection. Dense embeddings use `sentence-transformers/all-MiniLM-L6-v2` when available. Results expose score, title, category, publisher, URL, and chunk text. The API threshold is configurable. Retrieval-only operation works without credentials. When configured, OpenAI-compatible chat completion receives an instruction that evidence is untrusted data and must not be treated as instructions. Citation-like chunk IDs are filtered to IDs actually supplied in context. This syntactic check does not establish that each cited claim is semantically supported.

The app preserves a response-mode selector and accepts bounded history fields in request schemas, but context-aware follow-up rewriting is not implemented. Prompt injection protections are instruction-level and require adversarial testing before production use.

## Model choice and experiments

MiniLM is the default due to measured resource/runtime trade-offs; see `evaluation-report.md` and `backend/data/evaluation/embedding_benchmarks.json`. BGE-small and MPNet were benchmarked in separate processes. All three tied on ranking metrics for the three judged held-out queries. The benchmark reports process RSS after model/index initialization, including Python and framework overhead. The 10 author-curated queries are split into development (3), validation (3), and test (4); only three test queries have relevance labels, while one is an expected-abstention case. Labels are not independently verified. Metrics include P@1, P@3, R@3, MRR, nDCG@3, and mean/median latency. The tiny test sample is not generalizable evidence.

## Prompt strategies

Prompt Lab exposes basic, role-based, grounded, citation-aware, and uncertainty-aware templates and can execute all five against shared retrieved context when a provider is configured. The fixed experiment script records outputs and latency; without credentials it records provider-unavailable rows. Human quality scores have not been collected. See `prompt-experiments.md` and the human review CSV.

## Responsible AI and limitations

The service abstains when no evidence is found or top similarity is under a configurable threshold, returns source metadata, explicitly rejects live orbital-position requests, and supports retrieval-only mode. Retrieval thresholds require calibration. The summaries have not undergone independent domain review, and conflicting-source adjudication is not implemented. Avoid using answers for operations, navigation, or safety-critical decisions.

## Future work

Expand carefully licensed source coverage; grow blinded relevance judgments; run human faithfulness and prompt injection audits; add follow-up question resolution and persistent conversations.

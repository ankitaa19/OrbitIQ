# OrbitIQ: Evidence-Grounded Space Science Question Answering

## 1. Title page

**Project:** OrbitIQ — Evidence-Grounded Space Science Question Answering  
**Case study:** 09 — AI FAQ Search with Dense Embeddings  
**Student:** [Student name]  
**Institution / department:** [Institution]  
**Programme / course:** [Programme]  
**Supervisor:** [Supervisor]  
**Submission date:** [Date]

## 2. Abstract

OrbitIQ is an educational space-science question-answering prototype. It combines an attributed knowledge base, TF-IDF lexical retrieval, pretrained dense sentence embeddings, FAISS similarity search, reciprocal-rank fusion (RRF), and optional grounded language-model generation. FastAPI coordinates retrieval and generation; a seven-section Next.js interface presents evidence and system limitations. The searchable corpus contains 194 chunks from 42 source documents. A source-level retrieval evaluation divides 60 questions into development (30), validation (20), and newly authored held-out test (10). On the held-out set, dense retrieval achieved Hit@5 0.70 and MRR 0.545, hybrid RRF achieved 0.60 and 0.458, and TF-IDF achieved 0.40 and 0.350. These small author-curated judgments are descriptive, not independent scientific validation. A historical citation audit corrected parser artifacts: 87 of 87 genuine stored citation identifiers matched retrieved evidence after normalization, but stored candidate metadata covers only 32 of 80 generated answers. Identifier validity does not establish factual claim support. Human answer-quality review remains pending.

## 3. Introduction

Space-science questions require precise concepts and reliable sources. General text generation can produce plausible unsupported statements. OrbitIQ demonstrates a retrieval-first design that exposes evidence, constrains citation identifiers to retrieved passages, and abstains on current satellite-location requests because it has no live telemetry feed.

## 4. Problem statement

Build a locally runnable educational assistant that retrieves relevant space-science knowledge, can generate answers grounded in retrieved passages, and communicates limits when evidence, live data, or a cloud provider is unavailable.

## 5. Objectives

1. Curate, preprocess, and validate source-attributed space-science content.
2. Implement and compare lexical, dense, and hybrid retrieval.
3. Connect retrieval to grounded generation and retrieval-only fallback.
4. Present answers, sources, evaluation artifacts, and limitations in a usable frontend.
5. Audit reproducibility, citations, and safety behavior.
6. Prepare transparent academic documentation and human-review materials.

## 6. Scope

OrbitIQ covers educational space and satellite knowledge. It does not provide live satellite positions, operational telemetry, navigation guidance, mission control, model training, or fine-tuning. The evaluation is too small and author-curated to support broad scientific accuracy claims.

## 7. Existing approaches

Lexical retrieval such as TF-IDF is efficient and performs well when query words overlap source wording. Dense sentence embeddings compare semantic representations and can retrieve paraphrases with different vocabulary. Hybrid rank fusion combines rankings. RAG adds selected retrieved text to a language-model prompt so answers can be inspected against evidence. These methods are implemented and compared in OrbitIQ; none guarantees factual correctness.

## 8. Proposed solution

The application loads the reviewed seed set and explicitly approved generated content, validates metadata and IDs, fingerprints the searchable corpus and embedding revision, and builds a persistent FAISS index. At query time it applies safety checks, retrieves evidence through the selected method, and either returns evidence directly or requests a grounded answer from a configured provider. Citations are validated against retrieved chunk IDs. The UI presents sources and supports retrieval comparison and saved evaluation views.

## 9. System architecture

```mermaid
flowchart LR
  U[User] --> F[Next.js UI]
  F -->|HTTP JSON| A[FastAPI]
  A --> V[Validation and safety]
  V --> R[RetrievalEngine]
  R --> L[TF-IDF]
  R --> D[Sentence embeddings + FAISS]
  L --> H[RRF hybrid]
  D --> H
  H --> E[Evidence selection]
  E --> G[Optional LLM provider]
  E --> O[Retrieval-only fallback]
  G --> C[Citation ID validation]
  C --> F
  O --> F
  K[Seed + approved generated chunks] --> R
```

```mermaid
flowchart TD
  Q[Question + bounded history] --> S{Live-position or safety request?}
  S -->|Yes| A[Deterministic abstention]
  S -->|No| R[Retrieve candidate chunks]
  R --> T{Evidence threshold met?}
  T -->|No| B[Insufficient-evidence response]
  T -->|Yes| C[Select evidence within context budget]
  C --> P{Provider available?}
  P -->|No| F[Retrieval-only fallback]
  P -->|Yes| G[Grounded generation]
  G --> I[Normalize and validate citation IDs]
  A --> O[Return answer, sources, status]
  B --> O
  F --> O
  I --> O
```

The frontend runs at `http://localhost:3000`; the backend runs at `http://localhost:8000`. See [`architecture.md`](architecture.md).

## 10. Dataset collection

The searchable corpus contains 23 reviewed seed chunks and 171 approved generated chunks (194 total) across 42 source documents. Generated content includes reviewed NASA, NASA Science, and NOAA/NWS Space Weather pages. Seed and generated records remain distinct. Rejected or inaccessible candidate sources are recorded and excluded. Source records preserve publisher, source URL, document ID, retrieval date, and page metadata where available. The FAQ dataset contains 20 reviewed seed entries and 110 AI-assisted source-grounded entries (130 total); human FAQ review is pending. Refer to [`dataset.md`](dataset.md) and `backend/data/documents/sources.json`.

## 11. Data preprocessing

The ingestion pipeline fetches only explicitly approved manifest entries, extracts HTML or PDF text, removes boilerplate, chunks with overlap, and writes a generated JSONL file and approval registry. Validation checks metadata, IDs, source attribution, approval status, and duplicate records. The knowledge loader combines validated generated chunks with the unchanged seed data. The index fingerprint changes when corpus content or the model revision changes.

## 12. Deep learning and neural network concepts

A transformer neural network produces contextual token representations, and a sentence-embedding model maps text to fixed-size vectors. OrbitIQ uses these pretrained representations for inference. It does not train a neural network, fine-tune weights, or claim a novel learned model. The AI engineering contribution is in corpus processing, retrieval, indexing, orchestration, validation, and evaluation.

## 13. Embedding model selection

OrbitIQ configures `sentence-transformers/all-MiniLM-L6-v2` at a pinned model revision. The selected checkpoint was chosen for its compact footprint and measured latency in the project’s small exploratory comparison; candidates tied on ranking metrics in that comparison. The revision is recorded in index metadata and fingerprinting. Initial startup may download model weights; TF-IDF remains available if dense retrieval cannot load.

## 14. FAISS indexing

Embeddings are normalized and stored in `faiss.IndexFlatIP`, so inner product is cosine similarity for normalized vectors. The persistent index has a metadata sidecar and a fingerprint covering searchable data and embedding revision. Missing, corrupt, dataset-stale, or revision-mismatched artifacts trigger rebuilding. FAISS persistence and rebuild behavior are covered by `backend/tests/test_faiss.py`.

## 15. Sparse, dense, and hybrid retrieval

TF-IDF provides sparse lexical ranking. Dense retrieval searches normalized sentence vectors through FAISS. Hybrid mode applies unweighted chunk-level reciprocal-rank fusion with rank constant `k=60`, then source-level evaluation deduplicates documents. API `/api/ask` uses dense retrieval as its default. Retrieval Explorer offers TF-IDF, dense, hybrid RRF, and side-by-side lexical/dense methods. Evidence metadata is preserved in results.

## 16. RAG architecture

The API resolves eligible conversational follow-ups, selects evidence under configured thresholds and context budgets, labels retrieved text as untrusted prompt content, and invokes the selected provider if available. Answer modes include beginner, standard, and technical. If no provider is configured, the system can return retrieval-only evidence. Generated citation candidates are checked against the evidence IDs. The current interface displays returned answer text and source cards; Markdown and LaTeX are not typeset by a dedicated renderer, which remains a presentation limitation.

## 17. LLM provider integration

Groq, Gemini, and OpenAI providers are supported behind a backend abstraction. Calls use backend environment configuration, timeouts, bounded retries, and concurrency controls. Provider errors are surfaced and do not become fabricated answers. The final recorded live browser request used Groq `openai/gpt-oss-20b`; it returned HTTP 200, provider latency 1,853.73 ms, and citation IDs normalized to retrieved source `orb-003`. Direct API artifacts separately preserve a pre-fix parser response and a post-fix response. No billing setting was changed and credentials were not written to reports.

## 18. Prompt engineering strategies

The five strategies are basic, role, grounded, citation-focused, and uncertainty-focused. The historical experiment contains 20 questions × 5 strategies = 100 cases: 80 actual Groq generations, 10 live-data safety abstentions, 10 insufficient-evidence abstentions, zero failures, and zero unattempted cases. Strategies shared frozen evidence for each question and consistent generation settings; outcomes record model, prompt/evidence, tokens, latency, and citation metadata. Parser changes affect citation extraction/validation metrics, not the generated answers. No strategy is declared superior without human quality review.

## 19. Frontend implementation

The seven sections are Overview, Ask OrbitIQ, Explore Knowledge, Retrieval Explorer, Evaluation Dashboard, Prompt Lab, and About & Responsible AI. The UI supports response styles, evidence links, provider/model and usage details, retrieval selection, saved comparisons, and evaluation limitations. Final Playwright screenshot capture rendered all seven sections at desktop and 390px width, with no horizontal overflow, browser console errors, page errors, or failed API requests. The response text is currently rendered as text rather than rich Markdown/LaTeX; citations appear inline and supporting evidence is shown as source cards.

## 20. Evaluation methodology

The 50 existing author-created expected-source questions were partitioned within domain into development (6/domain; 30 total) and validation (4/domain; 20 total). Ten newly authored questions form held-out test. Their expected document IDs were checked against seed source IDs. Labels are source-level and authored by the project team, not independent expert judgments. The held-out set is small and has possible semantic overlap with a few original questions. Metrics include fixed-denominator precision@k, recall@k, hit@k, binary nDCG, MRR, and latency. Chunk-level values are inferred proxies from source labels, not human chunk relevance labels.

## 21. Experimental results

The complete held-out comparison is recorded in `backend/data/evaluation/retrieval_comprehensive_results.json` and ablations in `retrieval_ablation_results.json`. The 80 prompt generations are preserved in the Groq experiment artifact. Phase 6 live verification preserves four complete response artifacts (pre-fix and post-fix direct API, plus two successful frontend captures; the earlier frontend record is `phase6_live_frontend_smoke_prior.json`). Two further frontend capture attempts received successful API responses before the harness failed and did not persist them. Six actual Phase 6 cloud requests were therefore made (two direct and four frontend). The four preserved responses total 7,016 input and 1,751 output tokens; missing usage for the two failed-capture responses is not estimated. The latest frontend call used 1,754 input and 460 output tokens.

The recorded frontend answer was: “A geostationary orbit is a circular orbit that lies in Earth’s equatorial plane and has a period equal to the planet’s sidereal rotation (about 23 h 56 min). It is located roughly 35,786 km above the surface. Because the satellite’s orbital period matches the Earth’s rotation and its orbit is aligned with the equator, the satellite appears to hover over a single point on Earth’s surface, i.e., it stays above one longitude.” The response cited `[orb-003]`, which matched retrieved evidence; this identifier check does not substitute for claim-level human review.

## 22. Retrieval comparison

| Split | Method | MRR | Hit@5 | nDCG@5 | P@5 | R@5 |
|---|---|---:|---:|---:|---:|---:|
| Development (30) | TF-IDF | 0.803 | 0.967 | 0.844 | 0.193 | 0.967 |
| Development (30) | Dense | 0.818 | 1.000 | 0.864 | 0.200 | 1.000 |
| Development (30) | Hybrid RRF | 0.829 | 1.000 | 0.872 | 0.200 | 1.000 |
| Validation (20) | TF-IDF | 0.699 | 0.950 | 0.761 | 0.190 | 0.950 |
| Validation (20) | Dense | 0.821 | 0.900 | 0.828 | 0.180 | 0.900 |
| Validation (20) | Hybrid RRF | 0.817 | 0.900 | 0.832 | 0.180 | 0.900 |
| Held-out (10) | TF-IDF | 0.350 | 0.400 | 0.350 | 0.080 | 0.400 |
| Held-out (10) | Dense | **0.545** | **0.700** | **0.582** | **0.140** | **0.700** |
| Held-out (10) | Hybrid RRF | 0.458 | 0.600 | 0.493 | 0.120 | 0.600 |

Dense performed best on the held-out set; this small test does not prove general superiority. The prior hybrid Hit@5 discrepancy came from different candidate pools, not an RRF or relevance-label defect: pool 5 yielded 0.50, pool 10/20/50 yielded 0.60 at metric cutoff 5. No held-out tuning was performed.

## 23. Citation reliability analysis

The original Phase 4 artifact remains unchanged (SHA-256 recorded in `phase5_citation_metrics.json`). Candidate-level reconciliation found 92 stored strings: 71 exact evidence-ID matches (77.17%), 87 matches after dash/whitespace normalization (94.57%), and five LaTeX false candidates. Corrected denominator is 87; all 87 match retrieved evidence, with zero remaining genuine invalid identifiers. Stored citation candidate metadata exists for 32/80 generated answers (40%); 48 answers have no stored candidate metadata. Separately, corrected extraction from sanitized answer text finds at least one evidence-matching citation in 47/80 answers and none in 33/80; this is not raw provider output. Unicode variants were retained and normalized. The sanitized answer text is a separate representation and was not used to shrink the original denominator. Citation validity is not factual correctness or claim-level evidence support.

## 24. Responsible AI

The executed automated safeguard script recorded 8 passes, 0 failures, and 2 cases pending human judgment (ambiguous question and misleading premise). Historical live probes separately include prompt-injection, credential-disclosure, and fabricated-citation generations plus retrieval-only abstentions for weak evidence. Live-position requests deterministically abstain. Retrieved content is treated as untrusted, provider keys are backend-only, and citations are limited to retrieved IDs. Tests are narrow: they do not prove complete injection resistance, hallucination prevention, or guaranteed security. Human judgments remain pending.

## 25. Software testing

Final verification on 2026-12-08:

- Backend pytest: **73 passed**, 3 dependency deprecation warnings.
- Data validation: **23 reviewed seed + 171 approved generated = 194 searchable chunks**, 42 documents, 130 FAQs; 10 rejected/excluded and 4 inaccessible source candidates.
- FAISS persistence/rebuild, citation parsing, retrieval metrics/splits, provider, and experiment persistence tests are included in the backend suite.
- Responsible AI execution: **8 automated passes, 0 failures, 2 human-review pending**.
- TypeScript: `npm run typecheck` passed.
- Production build: `npm run build` passed.
- Playwright: **15/15 passed**. One stale assertion expecting prior dashboard labels was replaced by assertions against actual held-out values; no tests were removed or weakened.
- npm production dependency audit: zero vulnerabilities. `pip-audit`: no known vulnerabilities.
- Credential-pattern scan: zero hits outside local env files, which were excluded from scanning output; no credential values were printed.

## 26. Limitations

The corpus remains modest and partly AI-assisted. Retrieval judgments are author-curated; the held-out set has only ten questions. Claim-level citation support, factual correctness, answer completeness, clarity, FAQ quality, and prompt quality have not been independently human-scored. The UI does not typeset Markdown or LaTeX. Provider availability is account-dependent. No live tracking exists. The workspace has no `.git` metadata and no root license file, so tracked-file/commit state and license selection cannot be verified; no GitHub push was made. Source attribution is documented, but the project owner must choose an applicable project license before public redistribution.

## 27. Future scope

Expand the corpus with independently reviewed material; obtain independent source- and chunk-level relevance judgments; conduct blinded multi-reviewer answer assessment; evaluate claim-level support and inter-rater agreement; test more injection, multilingual, and out-of-domain cases; and repeat retrieval comparisons on larger external benchmarks. Add a safe rich-text/math renderer only after security and citation-display behavior are evaluated.

## 28. Conclusion

OrbitIQ demonstrates an integrated educational RAG prototype with approved-source ingestion, persistent dense indexing, lexical and hybrid retrieval, optional provider generation, evidence display, and explicit abstention. Dense retrieval led the current small held-out comparison. The citation audit corrected parser and denominator issues while preserving Phase 4 evidence. Engineering and automated regression checks pass, but independent human answer evaluation remains necessary before scientific answer quality can be considered validated.

## 29. References

1. N. Reimers and I. Gurevych, “Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks,” EMNLP-IJCNLP 2019. [ACL Anthology](https://aclanthology.org/D19-1410/), DOI: 10.18653/v1/D19-1410.
2. A. Vaswani et al., “Attention Is All You Need,” 2017. [arXiv](https://arxiv.org/abs/1706.03762).
3. M. Douze et al., “The Faiss library,” 2024. [arXiv](https://arxiv.org/abs/2401.08281); [official documentation](https://faiss.ai/).
4. Sentence Transformers, [all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2).
5. NASA Earth Observatory, [Remote Sensing](https://science.nasa.gov/earth/earth-observatory/remote-sensing/).
6. Project source records: `backend/data/documents/sources.json`, including publisher, URL, retrieval date, and reuse notes.

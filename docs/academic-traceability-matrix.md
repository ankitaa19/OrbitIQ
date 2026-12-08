# Academic Requirement Traceability Matrix

| Academic requirement | OrbitIQ implementation | Evidence / verification | Status and scope |
|---|---|---|---|
| Define a domain problem | Evidence-grounded space and satellite Q&A with explicit limits on live telemetry | `README.md`, `docs/project-summary.md`, source manifest | Implemented as educational prototype |
| Apply AI to the problem | Semantic retrieval, lexical retrieval, RRF comparison, and grounded language generation | `backend/app/retrieval/engine.py`, `backend/app/rag/service.py`, API tests | Retrieval is active; generation depends on configured provider |
| Collect and preprocess data | Reviewed seed records plus separately approved generated sources; metadata and validation checks | `docs/dataset.md`, `scripts/validate_data.py`, `backend/data/documents/` | Counts are source-derived; rejected/inaccessible sources excluded |
| Select and implement models | `all-MiniLM-L6-v2` embeddings with pinned revision; FAISS inner-product index; configured Groq model for live smoke | index metadata, `docs/llm-providers.md`, `backend/data/evaluation/` | Pretrained inference; no model training or fine-tuning |
| Train/test/evaluate | Author-curated source-level development/validation/test retrieval judgments; historical prompt experiment audit | `retrieval_comprehensive_results.json`, `retrieval_ablation_results.json`, citation reconciliation | 30/20/10 split; small, author-curated labels are not independent scientific evidence |
| Build/deploy prototype | FastAPI backend and Next.js seven-section frontend with CORS, health, retrieval and generation APIs | `backend/app/main.py`, `frontend/components/Dashboard.tsx`, Playwright suite | Local prototype, localhost:3000 and :8000 |
| Responsible AI | Live-position abstention, evidence thresholds, citation allow-list, prompt-injection probes, key disclosure probe | `docs/responsible-ai.md`, `phase5_live_checks.json`, test suite | Automated probes are narrow; human review and broader robustness remain open |
| Document/report | Dataset, architecture, RAG, evaluation, provider, prompt, academic report, demo and viva docs | `docs/` | Human quality judgments remain pending |

## Subject mapping

- **Deep learning / neural networks:** use of a pretrained transformer sentence-embedding model for inference; no training, fine-tuning, or claim of novel neural-network learning.
- **AI engineering:** data validation, vector indexing, lexical and dense search, rank fusion, API orchestration, observability, and recovery.
- **LLM engineering:** provider abstraction, grounded context construction, citation filtering, timeouts/retries, deterministic abstentions, and retrieval-only fallback.
- **Prompt engineering:** five strategies compared using frozen per-question evidence, with saved outcomes and human-review fields left blank.

## Reproducibility and limits

The split manifest and evaluator output record provenance, query counts, relevance unit, and metric definitions. The held-out set has ten questions, and labels were authored by the project author; results are descriptive and do not establish general scientific performance. Human answer evaluation remains unscored. No external human review is claimed.

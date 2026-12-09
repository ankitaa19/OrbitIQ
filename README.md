# OrbitIQ

OrbitIQ is an educational space and satellite knowledge assistant. It uses FastAPI, sentence-transformer embeddings, a persistent FAISS inner-product index, a TF-IDF baseline, and a Next.js frontend.

## Implementation status and actual data

The searchable dataset contains **194 chunks**: 23 reviewed seed chunks and 171 approved generated chunks across 42 source documents and distinct URLs. The FAQ collection contains 20 reviewed seed entries and 110 AI-assisted, source-grounded FAQs (130 total); human review is pending. FAQ `faq-005` has a documented targeted correction to use OrbitIQ's own limitation documentation. Fifty manually authored retrieval questions (10 per Phase 3 domain) are evaluated through the real dense `/api/search` endpoint. They retrieved an expected source in 47/50 cases at top 5 and 50/50 at top 10; source-level judgments are author-curated, not independently or panel validated.

The generated corpus contains cleaned text from verified NASA, NASA Science, and NOAA/NWS Space Weather Prediction Center pages. Each source records its title, publisher, URL, retrieval date, publication date when available, subject and coverage domains, access status, and reuse review. ESA summaries remain in the seed set, but ESA page text was not ingested because reuse terms were not cleared. A NASA page containing a third-party encyclopedia reprint and four inaccessible candidate pages were also excluded. See `backend/data/documents/sources.json` and `docs/data-quality-report.md`.

## Run locally

Python 3.12 is the intended version; this workspace run used Python 3.15.2. Node.js 20+ is required.

```sh
cp .env.example backend/.env  # optional: local backend configuration
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In another terminal:

```sh
cd frontend
npm install
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Open http://localhost:3000. Interactive API docs: http://localhost:8000/docs. Set `ORBITIQ_DATA_DIR` if your chosen working directory does not resolve `backend/data`.

## Configuration

Backend settings load `backend/.env` independent of the working directory. By default `ORBITIQ_LLM_PROVIDER=none`; retrieval-only answers work without cloud credentials. For Groq, set `ORBITIQ_LLM_PROVIDER=groq`, `ORBITIQ_LLM_MODEL=openai/gpt-oss-20b`, and `GROQ_API_KEY`. The project uses the official `groq` SDK; model availability is checked against the authenticated account. Groq usage limits vary by account and model, and model calls may be billable. Confirm the account is on a non-billable tier before running live experiments. Gemini uses Google's current major-version `google-genai` SDK and Interactions API. For OpenAI set `ORBITIQ_LLM_PROVIDER=openai`, `ORBITIQ_LLM_MODEL`, and `OPENAI_API_KEY`. Provider calls have bounded timeouts, concurrency, and transient retries. Keys remain server-side. See `docs/llm-providers.md`.

The default embedding model is `sentence-transformers/all-MiniLM-L6-v2`, pinned by `ORBITIQ_EMBEDDING_REVISION` to a model commit. The revision is part of the FAISS fingerprint and persisted metadata. Its first use downloads the model. TF-IDF remains available if that download fails. FAISS artifacts are generated beneath `backend/data/indexes/` and ignored by Git.

Generated answers in Ask OrbitIQ and Prompt Lab use a safe Markdown renderer with GitHub-style tables/lists and KaTeX math. Raw HTML is not enabled. Inline citation IDs link only when they match the retrieved evidence; an ID match does not by itself establish factual claim support. The 20-answer balanced manual review subset is `backend/data/evaluation/phase7_human_review_subset_20.csv`; the complete 80-answer worksheet remains `phase5_human_review_worksheet.csv`. Two actual responsible-AI cases await manual scoring in `phase7_responsible_ai_human_review.csv`.

## FAISS and reproducibility

On backend startup, the validated combined seed/generated chunks are encoded with normalized embeddings and stored in `faiss.IndexFlatIP`. The index and a JSON chunk metadata sidecar are persisted. The pinned embedding revision and searchable dataset are in the fingerprint; missing, corrupt, revision-mismatched, or stale index files trigger a rebuild. Dense API searches use the FAISS index.

```sh
python scripts/validate_data.py
python scripts/ingest_sources.py
python scripts/evaluate.py
python scripts/benchmark_embeddings.py --include-mpnet
python scripts/evaluate_prompts.py
```

The prompt runner writes separate `prompt_experiments-{provider}.json` artifacts, preserving earlier provider results. It freezes evidence per case, saves each case incrementally, and waits 20 seconds between generations by default. By default it prepares the case set and makes no LLM calls; only pass `--provider-usage-confirmed-free` after verifying the account will not incur paid use. Groq's account-specific rate headers and retry counts are recorded per result. Do not use the flag on a paid account without authorization.

New source rows default to `allow_ingest: false`; the 25 Phase 3 sources currently enabled were checked for accessibility, title, publisher, and reuse guidance. To add a source, enter its metadata and rights review in `backend/data/documents/source_manifest.json`, then explicitly enable it. The pipeline fetches approved rows only, removes navigation and media/caption boilerplate, extracts HTML or PDF text, chunks with overlap, and preserves page metadata when available. It writes the generated JSONL and a separate approval registry; the loader checks every generated record against that registry and combines it with the unchanged seed. Duplicate IDs and unapproved chunks are rejected.

Reproduce the current data build from the repository root:

```sh
python scripts/ingest_sources.py
python scripts/build_generated_faqs.py
python scripts/validate_data.py
python scripts/evaluate_domains.py
```

Restart the backend after ingestion so it loads the combined corpus and rebuilds FAISS when the dataset fingerprint changes. The processed approved chunks and registry are included in the workspace; FAISS binaries remain regenerable local artifacts. The validator regenerates `backend/data/documents/sources.json` and `docs/data-quality-report.md`. The domain evaluator records both hits and misses in `backend/data/evaluation/domain_balanced_results.json`.

Benchmark measurements are in `backend/data/evaluation/embedding_benchmarks.json`; split-aware sparse, dense, and hybrid metrics are in `retrieval_comprehensive_results.json`, with top-k and deduplication ablations in `retrieval_ablation_results.json`. The Phase 5 split contains 30 development, 20 validation, and 10 newly authored held-out test queries; source-level labels are author-curated, and ten test queries do not support broad scientific conclusions. The test comparison found dense retrieval ahead of the current equal-weight RRF on this small held-out set, so no test-set tuning was performed. Corrected historical citation identifier metrics are stored in `phase5_citation_metrics.json`; factual claim support remains distinct and requires human review. The 80-row RAG answer review worksheet is prepared but unscored.

## Tests

```sh
cd backend && python -m pytest -q
cd ../frontend && npm run typecheck && npm run build
npm run test:e2e
```

Playwright uses Chromium and starts both services. Install the browser once with `npx playwright install chromium`.

## Pages

The sidebar contains Overview, Ask OrbitIQ, Explore Knowledge, Retrieval Explorer, Evaluation Dashboard, Prompt Lab, and About & Responsible AI. Retrieval Explorer can call TF-IDF, FAISS dense, or production RRF hybrid retrieval, and can compare TF-IDF with dense retrieval. Prompt Lab retains the original five-strategy comparison and adds source-backed few-shot and validated structured single-run strategies. The Evaluation Dashboard reports actual runtime model architecture and the training quality gate, and provides a local reviewer interface for the prepared 20-answer subset and two responsible-AI cases. API and provider failures appear as explicit states.

Phase 8 preserves the original candidate datasets and adds a corrected v3 set (116 pairs: 101 train, 15 validation) plus an AI-screened exploratory subset (87 pairs: 73 train, 14 validation). One local human review already exists; remaining reviews and the 50-case held-out benchmark remain pending. A real local MiniLM triplet-loss experiment ran for three epochs, but the fine-tuned checkpoint is exploratory only: held-out retrieval results were weaker on MRR@5 and nDCG@5, so pretrained MiniLM remains the production default. See the [Phase 8 measured results and limitations](docs/phase8-technical-enhancements.md) and [review guide](docs/phase8-review-guide.md). Historical datasets and evaluation artifacts are preserved.

See the [Phase 8 final completion report](docs/phase8-final-completion-report.md) for exact test results, artifact locations, local startup commands, and remaining review gates.

## Limitations

- The corpus remains modest and author-curated. The 50 relevance judgments are source-level checks, not an independent evaluation panel.
- Some sources were inaccessible, redirected, or excluded after rights review. These outcomes are recorded in the manifest and report. Recheck page-level reuse notices before reuse outside this project.
- Prompt output quality requires human review; there are no fabricated scores or LLM-as-judge claims.
- Gemini live generation was attempted after loading `backend/.env`; Google returned HTTP 403 because this project is not eligible for Gemini API free-tier access. No billing settings were changed. See `backend/data/evaluation/gemini_live_smoke.json` and `docs/phase4-live-status.md`.
- Groq is configured locally with `openai/gpt-oss-20b`. Five answerable smoke questions, the deterministic ISS abstention, all 80 eligible prompt generations, and a live frontend check succeeded on the user-confirmed Free plan. Ten additional experiment cases were deterministic abstentions (live tracking or insufficient evidence); no provider failures or retries occurred. Human quality and claim-support scores remain pending. See `backend/data/evaluation/groq_live_smoke.json`, `backend/data/evaluation/prompt_experiments-groq.json`, and `docs/phase4-groq-status.md`.
- No live satellite positions, telemetry, or tracking are integrated.
- Educational use only; not for navigation or spacecraft operations.

## Documentation

See `docs/` for architecture, technical methods, evaluation, prompt review, setup/API notes, academic report, traceability matrix, human-evaluation guide, demonstration script, and [50 viva questions](docs/orbitiq-viva-questions.md). The [Phase 6 independent audit](docs/phase6-independent-audit-report.md) records final verification and remaining limitations.

![OrbitIQ Overview](docs/screenshots/overview.png)

Browse all seven section captures in [`docs/screenshots/`](docs/screenshots/README.md). Updated Phase 7 screenshots were captured at desktop and checked at a 390px mobile viewport with no horizontal overflow.

The latest Phase 8 captures, including the live architecture and unrated human-review panels, are in [`docs/screenshots/phase8/`](docs/screenshots/phase8/README.md). Candidate review CSV/JSON files can be downloaded from the corresponding Export buttons; local review submissions are git-ignored and never uploaded.

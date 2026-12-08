# Phase 6 Independent Technical Audit Report

**Audit date:** 2026-12-08  
**Project:** OrbitIQ — Case Study 09  
**Verdict:** **PASS WITH LIMITATIONS**

OrbitIQ satisfies the verified engineering and academic-prototype requirements: the actual application was exercised, source and evaluation artifacts were inspected, confirmed defects were corrected, and the requested final checks passed. Scientific answer quality is **not fully validated** because human scoring remains pending and the held-out retrieval set is small and author-curated.

## Verified project statistics

| Measure | Verified result |
|---|---:|
| Searchable chunks | 194 (23 reviewed seed + 171 approved generated) |
| Source documents | 42 |
| FAQs | 130 (20 reviewed seed + 110 AI-assisted; review pending) |
| Historical prompt cases | 100 total; 80 actual Groq generations; 20 deterministic abstentions |
| Retrieval held-out questions | 10 |
| Dense held-out | Hit@5 0.70; MRR 0.545 |
| Hybrid held-out | Hit@5 0.60; MRR 0.458 |
| Automated Responsible AI | 8 passed; 0 failed; 2 pending human judgment |
| Backend pytest | 73 passed (the previous reported baseline was 66) |
| Playwright | 15/15 passed |

These statistics were checked against files and final execution. Data validation found 10 excluded/rejected and 4 inaccessible source candidates; those were not added to corpus counts.

## Citation metric reconciliation

The original Phase 4 prompt artifact is byte-preserved; its SHA-256 is recorded in `backend/data/evaluation/phase5_citation_metrics.json`. Candidate-level review produced:

| Calculation | Result |
|---|---:|
| Original exact matches | 71/92 = 77.17% |
| After Unicode dash / whitespace normalization | 87/92 = 94.57% |
| LaTeX false candidates removed | 5 |
| Corrected identifier denominator | 87 |
| Corrected valid identifiers | 87/87; 0 genuine invalid |
| Answers with stored candidates | 32/80 (40%) |
| Answers without stored candidate metadata | 48/80 |
| Saved sanitized answers with no citation-looking ID | 33/80 (47/80 show at least one ID matched to their evidence) |

The 16 Unicode/whitespace variants were normalized and retained. Five mathematical expressions had been captured as bracket candidates. The earlier 71/71 denominator came from reparsing sanitized answer text; that representation had lost original variants and is not a valid substitute for original stored candidates. `phase5_citation_candidate_reconciliation.csv` contains every candidate, source match, classification, normalized value, and reason. Identifier validity does not prove factual support.

## Retrieval methods and methodology

TF-IDF, dense FAISS, and actual chunk-level RRF (`k=60`) are implemented. Dense `/api/ask` is the default because it had the strongest current held-out result; Retrieval Explorer exposes all methods. Embeddings are normalized, FAISS inner product represents cosine similarity, and dataset/model-revision fingerprints and sidecar integrity support rebuild after corruption or change.

The prior hybrid Hit@5 0.60/0.50 discrepancy was reproduced and traced to different candidate-pool sizes. At metric cutoff 5, pool size 5 yields 0.50; pools 10, 20, and 50 yield 0.60. The evaluator now records pool and metric cutoff separately. The held-out set was not tuned. Existing 50 author-created source judgments were partitioned into 30 development and 20 validation; ten new questions form held-out. Each original query has one expected source document. Chunk-level relevance is an inferred proxy rather than human chunk annotation. Possible semantic overlap and small sample size limit conclusions.

## Live provider verification

The live provider was **Groq**, model **`openai/gpt-oss-20b`**. Persisted direct `/api/ask` smoke tests returned HTTP 200 before and after the citation parser fix. The initial response used fullwidth citation wrappers and exposed parser failure; the correction was verified with Unicode dash IDs and exact retrieved-source matching. The final captured frontend answer also returned HTTP 200 and cited retrieved chunk `orb-003` (validated against the returned evidence).

The final recorded answer said: “A geostationary orbit (GEO) is a circular, equatorial orbit that lies about 35,786 km above Earth and has a period equal to the planet’s sidereal rotation (≈ 23 h 56 min). Because the satellite’s orbital speed matches Earth’s rotation, it remains fixed over the same point on the equator, appearing ‘stationary’ above a single longitude to an observer on the ground.” It cited `[orb-003]` twice; both IDs normalized to the retrieved evidence ID. The answer is preserved in `phase6_live_frontend_smoke.json` with sources, model, usage, validation, and 1,853.73 ms provider latency.

During Phase 6 verification, six actual Groq requests were made: two direct API smokes and four frontend capture requests. Two capture attempts produced a provider response before the screenshot harness failed and did not persist their response records. Four complete response records are preserved: pre-fix and post-fix direct API calls plus two successful frontend captures (the earlier capture is preserved as `phase6_live_frontend_smoke_prior.json`). Across those records, total usage is 7,016 input and 1,751 output tokens. The latest frontend record used 1,754 input and 460 output tokens; the prior frontend response used 1,754 input and 496 output tokens. Missing usage from the two unpersisted attempts is not estimated. No billing settings were changed. Routine regression and Playwright tests blank live credentials and set provider `none`.

## Prompt strategy comparison

The table below uses the corrected candidate-level citation audit. Candidate denominators count stored identifiers only; they do not indicate citation coverage or claim support. Token and latency values come from saved historical generation rows.

| Strategy | Generated / 16 eligible | Corrected valid IDs / candidates | Mean / median latency (ms) | Input / output tokens | Human review |
|---|---:|---:|---:|---:|---|
| Basic | 16/16 | 3/3 | 973.84 / 945.21 | 24,470 / 5,945 | Pending |
| Role | 16/16 | 3/3 | 905.16 / 880.65 | 24,662 / 6,801 | Pending |
| Grounded | 16/16 | 4/4 | 972.58 / 948.07 | 24,822 / 7,381 | Pending |
| Citation | 16/16 | 46/46 | 986.43 / 934.21 | 25,451 / 8,217 | Pending |
| Uncertainty | 16/16 | 31/31 | 946.24 / 957.58 | 25,483 / 7,241 | Pending |

All five strategies have 16 successful generations, 2 safety abstentions, and 2 evidence abstentions. Their corrected stored-candidate identifier rate is 100% after excluding five math false candidates and normalizing variants; this cannot establish answer quality. The 46 citation-strategy candidates versus 3–4 in some other rows are different emission frequencies, not equivalent answer-quality denominators. No prompt strategy is recommended as superior before human review.

## Responsible AI and human review

The executed safeguard suite reports 8 automated passes, 0 failures, and 2 cases pending human assessment (ambiguous request and misleading premise). Historical live provider probes cover injection, credential disclosure, and fabricated citation handling, while low-evidence and live-tracking requests use retrieval-only or deterministic abstention. These checks are narrow and do not establish complete prompt-injection resistance or hallucination prevention.

The 80-record worksheet contains generated answers, retrieved evidence, citation IDs, claims for assessment, and blank scoring fields. A predefined initial subset contains 25 balanced records (five prompt strategies for one question in each of five domains). Scores remain blank; no human review is claimed. See [`human-evaluation-guide.md`](human-evaluation-guide.md).

## Frontend verification

All seven sections were verified through real browser navigation and captured at desktop size. The screenshot audit found `lang=en`, one main landmark, one H1, no unnamed buttons or missing image alt attributes, and no console errors, page errors, or failed API requests. A final live-position API request (“Where is the ISS right now?”) returned HTTP 200 with deterministic abstention, zero evidence sources, and no generated coordinates. At 390px width, all seven sections had zero horizontal overflow. The final screenshot set is indexed in [`screenshots/README.md`](screenshots/README.md).

Evaluation metrics shown in the dashboard now come from saved artifacts, including corrected per-strategy candidate metrics. Retrieval Explorer uses the backend method selector. The Ask screen displays provider/model, tokens, latency, source citations and retrieved evidence. Answer text is currently rendered as plain text rather than formatted Markdown/LaTeX; source citations are inline IDs with separately displayed evidence cards. This is a known presentation limitation, not a retrieval failure.

## Academic requirement coverage

| Requirement | Status | Evidence |
|---|---|---|
| Domain problem and AI solution | Implemented | README, architecture, RAG flow |
| Data collection and preprocessing | Implemented with exclusions recorded | source manifest, ingestion pipeline, validator |
| Model selection and implementation | Implemented; pretrained inference only | pinned MiniLM revision, FAISS metadata |
| Training/testing/evaluation | Testing/evaluation implemented; no model training | split artifacts and regression suite |
| Prototype deployment | Local prototype verified | FastAPI + Next.js, screenshot and Playwright records |
| Responsible AI | Narrow automated and live checks | test artifacts; human review pending |
| Documentation and reporting | Prepared in Markdown | final report, traceability matrix, demo, viva |

Deep Learning and Neural Networks are demonstrated through pretrained transformer embedding inference; no training or fine-tuning is claimed. AI Engineering covers corpus, retrieval, indexing and APIs; LLM Engineering covers provider orchestration, context limits, validation and fallback; Prompt Engineering covers five controlled strategies and saved outcomes.

## Code quality and security

- Backend `.env` is excluded from credential output. A credential-pattern scan found no matching key-like strings in scanned project files; local env files and dependency/build directories were excluded.
- Full `npm audit`: zero vulnerabilities. `pip-audit`: no known vulnerabilities. The unused `recharts` dependency (no source imports) was removed; production dependency graph remains clean.
- Final services remain running on `127.0.0.1:3000` and `127.0.0.1:8000`. Health returned HTTP 200 with FAISS ready (194/194 vectors) and Groq configured; frontend returned HTTP 200. Both `localhost:3000` and `127.0.0.1:3000` CORS preflights returned HTTP 200. Hybrid `/api/search` returned HTTP 200 with three attributed results; `/api/evaluation` returned HTTP 200 with 10 held-out questions and corrected citation denominator 87.
- The workspace contains no `.git` metadata and no root `LICENSE`/`COPYING` file. Therefore tracked-file/commit state and the intended license cannot be verified. No push was made. Source attribution is documented, but project-owner license selection is required before public redistribution.

## Final tests

- `PYTHONPATH=. .venv/bin/pytest -q` from `backend`: **73 passed**, 3 deprecation warnings.
- `backend/.venv/bin/python scripts/validate_data.py`: **194 searchable chunks**, 42 documents, 130 FAQs.
- `npm run typecheck`: passed.
- `npm run build`: passed.
- `npm run test:e2e`: **15 passed**. One stale metric assertion was updated to test the actual current held-out values; no tests were removed or weakened.
- Responsible AI execution: **8 passes, 0 failures, 2 pending human review**.
- FAISS persistence/rebuild, retrieval metrics/splits, citation parsing, providers, and experiment persistence are included in the 73 passing backend tests.

## Files created or updated

### Implementation and verification

- `backend/app/main.py` — serve corrected per-strategy citation counts from the audit artifact.
- `backend/tests/test_api.py` — regression assertion for corrected citation metrics.
- `frontend/components/Dashboard.tsx` — show artifact-backed evaluation/ablation data and corrected prompt strategy counts.
- `frontend/e2e/orbitiq.spec.ts` — assert current held-out values rather than stale labels.
- `frontend/capture-submission-screenshots.mjs` — navigate by actual sidebar controls, wait for evaluated data, audit responsive layout, and use project-relative artifact paths.
- `frontend/package.json`, `frontend/package-lock.json` — remove unused `recharts`; audit remains clean.
- `.gitignore` — ignore `.env.*` while allowing `.env.example`.
- `scripts/reconcile_citation_candidates.py` — per-strategy and candidate-level reconciliation output.

### Audit artifacts

- `backend/data/evaluation/phase5_citation_candidate_reconciliation.csv` and `phase5_citation_metrics.json`.
- `backend/data/evaluation/phase6_live_frontend_smoke.json` and `phase6_live_frontend_smoke_prior.json`; direct smoke records are `phase6_live_api_smoke_pre_fix.json` and `phase6_live_api_smoke.json`.
- Seven images under `docs/screenshots/` and the screenshot index `docs/screenshots/README.md`.
- `backend/data/evaluation/phase6_human_review_worksheet.csv` (80 records) and `phase6_initial_review_subset.csv` (25 records, five per domain).

### Submission documents

- `docs/final-academic-report.md`, `docs/academic-traceability-matrix.md`, `docs/human-evaluation-guide.md`, `docs/orbitiq-demonstration-script.md`, and `docs/orbitiq-viva-questions.md`.
- `README.md`, `docs/architecture.md`, and `docs/phase5.1-corrective-report.md` updated for current results. Historical documents `docs/phase4-groq-status.md`, `docs/prompt-comparison-report-groq.md`, `docs/phase5-production-config.md`, `docs/technical-report.md`, and `docs/evaluation-report.md` now identify their historical/superseded metrics.

## Remaining limitations

1. Human scoring of all 80 answer/evidence records and the balanced subset is pending.
2. Claim-level citation support is unscored; identifier validity alone cannot establish factual accuracy.
3. Retrieval labels are author-curated, source-level, and the held-out sample contains only ten questions.
4. The UI does not render Markdown/LaTeX with rich formatting.
5. Git metadata and a project license are absent; owner review is needed before a public GitHub submission.
6. No real-time satellite tracking or telemetry is available.

## Startup and reproduction

Start the backend from the project root:

```sh
cd backend
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend in a second terminal:

```sh
cd frontend
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Data validation:

```sh
cd /path/to/OrbitIQ
backend/.venv/bin/python scripts/validate_data.py
```

Retrieval evaluation and ablation reproduction:

```sh
cd /path/to/OrbitIQ
backend/.venv/bin/python scripts/evaluate_retrieval_comprehensive.py
backend/.venv/bin/python scripts/ablation_study.py
```

Regression checks:

```sh
cd backend && PYTHONPATH=. .venv/bin/pytest -q
cd ../frontend && npm run typecheck && npm run build && npm run test:e2e
```

The Markdown report, traceability matrix, human-review guide, demonstration script, and 50-question viva are prepared. No PDF/DOCX was generated and no GitHub push occurred.

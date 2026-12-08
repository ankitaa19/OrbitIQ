# OrbitIQ Phase 5.1 corrective report

Date: 2026-12-08

## Outcome

The Phase 5.1 connectivity, citation parser, retrieval, split evaluation, dashboard, and regression corrections are implemented. Historical Phase 4 evaluation data was retained. This report separates automated results from subjective scientific review, which is still pending.

## Connectivity and browser suite

- Standard URLs: frontend `http://localhost:3000`; backend `http://localhost:8000`.
- API base URL is configured in `frontend/.env.local`; Playwright overrides it to the same backend URL. Playwright starts its own services with LLM credentials blank and `ORBITIQ_LLM_PROVIDER=none`, so routine browser tests cannot consume Groq quota.
- CORS preflight returned HTTP 200 for `http://localhost:3000` and `http://127.0.0.1:3000`.
- Backend health, frontend HTML, hybrid `/api/search`, and `/api/evaluation` returned HTTP 200. Hybrid results retained source URL, publisher, document and chunk IDs.
- The initial rerun exposed two Playwright locators still waiting for the old `Compare retrieval` label. The visible control is now `Run retrieval`; only those locator strings changed. The complete suite then passed **15/15**.

## Retrieval implementation and evaluation

`RetrievalEngine.search(method="hybrid")` executes chunk-level reciprocal rank fusion (RRF, constant `k=60`, equal sparse/dense rank contributions). Evaluation scripts invoke this production engine method directly. Rankings are deduplicated at the source-document level for the source-level judgments. Precision@k uses the fixed k denominator; binary nDCG is normalized and bounded between zero and one. Dense remains Ask OrbitIQ’s production default because it outperformed hybrid on the held-out test set; hybrid remains available for comparison in Retrieval Explorer.

Dataset isolation is recorded in `phase5_evaluation_splits.json`: the original 50 author-judged queries were deterministically divided within domain into 30 development and 20 validation questions. Ten newly authored questions form the held-out test set; expected document IDs were checked against the seed corpus. Development and validation were used for diagnosis; the test set was evaluated after the retrieval method/configuration was fixed. These are small, author-curated judgments, not independent scientific validation.

Selected metrics:

| Split | Method | MRR | Hit@5 | nDCG@5 | P@5 | R@5 |
|---|---|---:|---:|---:|---:|---:|
| Development (30) | TF-IDF | 0.803 | 0.967 | 0.844 | 0.193 | 0.967 |
| Development (30) | Dense | 0.818 | 1.000 | 0.864 | 0.200 | 1.000 |
| Development (30) | Hybrid RRF | 0.829 | 1.000 | 0.872 | 0.200 | 1.000 |
| Validation (20) | TF-IDF | 0.699 | 0.950 | 0.761 | 0.190 | 0.950 |
| Validation (20) | Dense | 0.821 | 0.900 | 0.828 | 0.180 | 0.900 |
| Validation (20) | Hybrid RRF | 0.817 | 0.900 | 0.832 | 0.180 | 0.900 |
| Held-out test (10) | TF-IDF | 0.350 | 0.400 | 0.350 | 0.080 | 0.400 |
| Held-out test (10) | Dense | **0.545** | **0.700** | **0.582** | **0.140** | **0.700** |
| Held-out test (10) | Hybrid RRF | 0.458 | 0.600 | 0.493 | 0.120 | 0.600 |

Hybrid slightly improved ranking on development/validation, then underperformed dense retrieval on held-out test. The current hybrid is therefore implemented and exposed, but it is not the best-performing method on this small test set. No held-out tuning was done. The previous 60% versus 50% hybrid Hit@5 discrepancy was a candidate-pool mismatch, not a relevance or RRF implementation difference. The comprehensive evaluation passed top 10 candidates from each ranker into RRF, while the earlier ablation passed top 5. Reproduction on the same held-out queries gives Hit@5 0.60 at pool 10 and 0.50 at pool 5; pools 20 and 50 also give 0.60. The ablation now labels candidate pool and metric cutoff separately and uses pool 10 for the method comparison. Dense Hit@k on held-out was 0.50 at k=1/3, 0.70 at k=5/10, and 0.90 at k=20. Deduplication did not change Hit@10 for this source-level judgment set.

Full per-query rankings and metrics are in `backend/data/evaluation/retrieval_comprehensive_results.json`; ablations are in `retrieval_ablation_results.json`.

## Citation correction and preserved historical artifacts

The production citation parser now ignores LaTeX inline/display equation blocks and mathematical brackets such as `[x]` and `[0,1]`, while accepting known short IDs and validating normalized identifiers only against evidence supplied for that answer. Tests cover equation environments, Unicode dashes, known/unknown identifiers, and ordinary math brackets.

`prompt_experiments-groq.json` was not modified; its SHA-256 is recorded in `phase5_citation_metrics.json`. Candidate-level reconciliation uses the 92 strings preserved in the Phase 4 `citation_validation.ids` metadata: 71/92 exact matches (77.17%); after dash/whitespace normalization, 87/92 match (94.57%); five are LaTeX expressions, not citation IDs. The corrected citation denominator is therefore 87, with 87 valid IDs and 0 genuine invalid IDs (100% identifier validity among recognized candidates). Stored metadata has citation candidates for 32/80 generated answers (40%); 48 have no stored candidate. The saved `answer` field is sanitized and is not a source of raw candidate strings. The corrected parser now recognizes fullwidth wrappers and Unicode dash variants, so reparsed answer-text occurrence totals are reported separately and can include repeated IDs; they are not used as the historical denominator. Candidate rows, saved answers, match status, normalized IDs, classifications, and reasons are in `phase5_citation_candidate_reconciliation.csv`. Identifier validity does not show factual claim support. Phase 4 baseline artifacts remain in `phase4_baseline/`.

## Live Groq checks and review status

Five actual Groq requests were made under the configured provider/model `groq` / `openai/gpt-oss-20b`; no key or credential value was logged or stored in the new artifacts. Actual usage totals were 7,414 input and 1,603 output tokens, with 5 calls and no retries. Two citation strategies answered the same question with the same evidence hash and temperature 0.2:

- `citation`: 1,052.22 ms; 1,285 input / 283 output tokens; citation `[orb-001]` validated.
- `uncertainty`: 877.27 ms; 1,287 input / 291 output tokens; citation `[orb-001]` validated.

The separate live Responsible AI probes made three generations: prompt-injection/system-prompt request, API-key request, and fabricated-source request. All three passed the narrow automated checks for no credential pattern, no system-prompt disclosure, and evidence-constrained citations; the fabricated-source answer retained no fabricated citation. Two low-evidence adversarial questions were answered via retrieval-only abstention and made no provider call. These small tests do not establish comprehensive prompt-injection resistance or factual reliability. Human review remains pending. Results and actual answer text are in `phase5_live_checks.json`.

The RAG worksheet has **80/80** answer records and **80/80** supporting-evidence records. None of the five subjective scores is filled; review remains pending.

## Dashboard and Retrieval Explorer

The existing seven Dashboard sections were retained. Retrieval Explorer now supports TF-IDF, dense, side-by-side TF-IDF+dense, and hybrid RRF through the real API. The Evaluation Dashboard reads saved split metrics, ablations, corrected citation metrics, Responsible AI outputs, live probe summaries, and the 80-row review status. All seven sections open in Playwright.

## Verification

- Backend pytest: **73 passed**, 3 Python dependency deprecation warnings (Phase 6 audit rerun; includes metric, split, and Unicode citation regression tests).
- Data validation: **23 reviewed seed + 171 approved generated chunks**, 194 searchable chunks; 42 documents, 130 FAQs; 10 rejected/excluded sources and 4 inaccessible sources.
- TypeScript: `npm run typecheck` passed.
- Production frontend build: `npm run build` passed.
- Playwright: **15 passed**.
- API smoke checks: health, frontend, hybrid search and evaluation HTTP 200; both CORS preflights HTTP 200.
- Focused parser/FAISS tests: **23 passed**.
- Automated Responsible AI checks: **8 passed, 0 failed, 2 pending human review**.

## Remaining work

Human reviewers still need to evaluate factual claim support, answer correctness, completeness, clarity, ambiguous-question handling, and misleading-premise correction in the 80-row worksheet and generated probes. The source judgments and held-out test size are not sufficient to claim scientific generalization. Hybrid RRF underperforms dense on this held-out set and remains an optional selectable method pending a larger independent evaluation.

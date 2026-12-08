# OrbitIQ Phase 7 — Final Technical Polish

**Date:** 2026-12-08  
**Status:** Technical polish complete; human evaluation remains pending.

## Changes

- Added shared, secure Markdown and KaTeX rendering for Ask OrbitIQ, live Prompt Lab answers, saved experiment answers, and prompt comparisons. Markdown features include headings, emphasis, lists, GFM tables, code, inline/display math, and scientific Unicode and sub/superscript notation. Raw HTML parsing is disabled and KaTeX trust is off.
- Normalized Unicode dash variants in citation IDs. Only citations matching retrieved source IDs become links; unmatched IDs remain unlinked and marked unverified. The interface explains that ID validity does not prove claim support and that citation-free answers are not thereby grounded.
- Prepared a domain/strategy-balanced subset of 20 actual answers, retaining the original 80-answer worksheet. Added the two actual responsible-AI cases to a separate manual-review CSV. Score fields remain blank.
- Updated FAQ loading feedback and saved experiment loading/evidence display. Added match metadata presentation and stable source anchors.
- Corrected citation transformation registration after a browser exception revealed the Unified plugin API had been used incorrectly.

## Verification

- Backend: **74 passed**, 3 dependency deprecation warnings. Run from `backend` with `PYTHONPATH=. ./.venv/bin/pytest -q`.
- Playwright: **16 passed**, including API unavailable, 422, 502, malformed JSON, successful provider mock, stale-result clearing, all seven sections, and Markdown/LaTeX, citation-link, raw-HTML, and source-anchor checks.
- TypeScript: `npm run typecheck` passed.
- Production build: `npm run build` passed.
- Data validation: 23 reviewed seed + 171 approved generated chunks = 194 searchable chunks; 42 source documents; 130 FAQs; 10 excluded and 4 inaccessible candidates.
- Dependency audit: `npm audit --audit-level=low` reported **0 vulnerabilities** after pinning KaTeX resolution to the direct patched version.
- Browser capture audit: seven desktop screenshots captured; no browser console/page errors or failed API requests. At 390px, all seven pages had no horizontal overflow. The Prompt Lab capture contains a saved actual generated answer with TeX equations, and capture ran without a provider call.
- Services left running on the requested ports. `/api/health` returned HTTP 200 with 194 chunks and a persisted FAISS index; a localhost:3000 CORS preflight returned HTTP 200. CORS is configured for localhost and 127.0.0.1 frontend origins.
- The new renderer’s E2E fixture checks headings, bold/italic, ordered lists, tables, inline code, inline and display equations, H₂O/m² notation, Unicode citation normalization, source hrefs, unmatched citation labels, and that raw HTML does not create an image/script.

## Manual review files

- Balanced 20-answer review: `backend/data/evaluation/phase7_human_review_subset_20.csv` (four answers per domain and four per prompt strategy).
- Complete existing answer review worksheet retained: `backend/data/evaluation/phase5_human_review_worksheet.csv` (80 generated answer/evidence records).
- Two pending responsible-AI reviews: `backend/data/evaluation/phase7_responsible_ai_human_review.csv` and the source response/evidence artifact `backend/data/evaluation/phase7_responsible_ai_cases.json`.
- Guide: `docs/human-evaluation-guide.md`.

No human scores were added. Historical evaluation metrics and experiment artifacts were not changed.

## Screenshots

- [Overview](screenshots/overview.png)
- [Ask OrbitIQ](screenshots/ask-orbitiq.png)
- [Explore Knowledge](screenshots/explore-knowledge.png)
- [Retrieval Explorer](screenshots/retrieval-explorer.png)
- [Evaluation Dashboard](screenshots/evaluation-dashboard.png)
- [Prompt Lab with rendered saved answer and equations](screenshots/prompt-lab.png)
- [About & Responsible AI](screenshots/about-responsible-ai.png)

## Remaining limitations

- A valid citation ID is only a source-identifier match. Scientific claim support, answer correctness, and the two responsible-AI cases require human review.
- Ask OrbitIQ screenshot is captured in its idle state to avoid consuming provider quota. The renderer itself is verified by E2E, while Prompt Lab displays a saved actual generated equation-bearing answer.
- The local Python environment is Python 3.15.2, while project setup recommends Python 3.12; pytest emits three dependency deprecation warnings.

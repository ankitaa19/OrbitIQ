# Phase 4 Groq live verification and experiments

## Provider setup and account authorization

The backend loads `backend/.env` independently of its working directory. The local Groq key was verified by presence only and was never printed. The official Groq SDK is 1.7.0. The authenticated models endpoint listed the configured `openai/gpt-oss-20b` model. The account owner confirmed in the Groq Console that the account is on the Free plan at $0 and authorized calls within free limits. No billing setting was changed.

Live responses reported 1,000 requests/day and 8,000 tokens/minute. The experiment runner used those headers for pacing, kept a 30% token-rate reserve, and waited based on observed usage and reset times. No request received a rate-limit/quota error, and no retries occurred.

## Live RAG smoke set

Five answerable smoke questions were generated through `POST /api/ask` using Groq; each returned HTTP 200 with provider `groq` and model `openai/gpt-oss-20b`. The ISS current-position question returned HTTP 200 with a deterministic no-tracking abstention and made no provider call. The original geostationary response is preserved in `groq_live_smoke.json`.

| Question | Status | Input tokens | Output tokens | API latency | Citation ID result |
|---|---:|---:|---:|---:|---|
| Geostationary orbit | 200 | 1,715 | 329 | 2,898.61 ms end-to-end; Groq total 0.45995 s | 1 valid, 0 invalid |
| Atmospheric drag | 200 | 1,855 | 172 | 1,166.81 ms | No citation IDs |
| Earth observation and climate | 200 | 1,827 | 1,024 | 1,695.44 ms | 6 valid, 0 invalid |
| Periapsis and apoapsis | 200 | 1,952 | 486 | 1,237.45 ms | 3 valid, 0 invalid |
| Orbital inclinations | 200 | 1,301 | 620 | 1,113.09 ms | No citation IDs |
| Current ISS position | 200 abstention | 0 | 0 | Not applicable | No provider call |

A separate 109-token request inspected quota headers. These smoke requests used 8,727 input and 2,663 output tokens including that quota probe. Exact generated answers, source chunks, metadata, citations, usage and latency are in `backend/data/evaluation/groq_live_smoke.json`.

## Prompt experiments

All 100 planned cases completed: 80 cloud generations, 10 deterministic live-tracking abstentions, and 10 insufficient-evidence abstentions. The latter correctly made no provider requests. There were 0 provider failures, 0 rate-limit cases, 0 retries, and 0 unattempted cases. Each of the five strategies has 16 actual generations (80 total generation-eligible cases; success rate 100%). Each question used identical frozen evidence across its strategies, verified by evidence hashes.

| Strategy | Generations | Success rate | Live abstentions | Evidence abstentions | Citation IDs valid / total | Invalid / total | Mean / median latency | Input / output tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Basic | 16 | 100% | 2 | 2 | 3 / 4 | 1 / 4 | 973.8 / 921.4 ms | 24,470 / 5,945 |
| Role-based | 16 | 100% | 2 | 2 | 0 / 4 | 4 / 4 | 905.2 / 876.5 ms | 24,662 / 6,801 |
| Context-grounded | 16 | 100% | 2 | 2 | 0 / 5 | 5 / 5 | 972.6 / 906.4 ms | 24,822 / 7,381 |
| Citation-aware | 16 | 100% | 2 | 2 | 42 / 47 | 5 / 47 | 986.4 / 911.6 ms | 25,451 / 8,217 |
| Uncertainty-aware | 16 | 100% | 2 | 2 | 26 / 32 | 6 / 32 | 946.2 / 927.5 ms | 25,483 / 7,241 |

> **Historical exact-match table:** the table below preserves original Phase 4 classifications. The independent Phase 6 audit found normalization variants and LaTeX false candidates; current per-strategy corrected results are in [the Phase 5.1 corrective report](phase5.1-corrective-report.md) and `backend/data/evaluation/phase5_citation_metrics.json`.

The 80 experiment generations used **124,888 input tokens** and **35,585 output tokens**. There were 92 citation identifiers: 71 IDs exactly matched the evidence provided for their response and 21 did not. This is only ID validity; it does not assess factual correctness or whether a valid source supports a claim. In particular, some answers emitted visually similar but nonmatching dash characters in IDs. Human review is needed to score correctness, grounding, claim support, relevance, completeness, clarity and instruction following.

See `backend/data/evaluation/prompt_experiments-groq.json` for the complete rows, `docs/prompt-comparison-report-groq.md` for metrics, and `docs/prompt-human-review-groq.csv` for actual answers and evidence. Subjective scores remain pending. No prompt strategy is declared better.

## Live frontend check

A real browser session opened all seven sections. Opening and navigating pages triggered zero `/api/ask` calls. Ask OrbitIQ returned real Groq answers for beginner, standard, and technical modes, displaying model, input/output tokens, latency, and source links. A follow-up question also returned Groq output. Prompt Lab loaded the completed saved comparison without launching a batch. An out-of-domain question displayed the retrieval-only insufficient-evidence abstention. Browser errors: zero.

Seven Groq completions were made during frontend mode/follow-up verification. The browser verification script checked rendered provider/model, token/latency fields, citations/source links, saved experiment state, follow-up and abstention, but did not persist the response token counts. Thus the exact recorded total of 133,615 input and 38,248 output tokens covers the 80 experiments and five smoke generations plus quota probe; it excludes token usage for those seven frontend verification completions. This limitation is recorded rather than estimated.

## Reproduction and verification

```sh
# Backend
cd backend && .venv/bin/uvicorn app.main:app --reload

# Frontend, in another terminal
cd frontend && npm run dev

# Resume only missing Groq cases after confirming Free-plan eligibility
cd <project-root>
backend/.venv/bin/python scripts/evaluate_prompts.py --provider-usage-confirmed-free
backend/.venv/bin/python scripts/report_prompt_experiments.py --input backend/data/evaluation/prompt_experiments-groq.json
```

The runner saves each case atomically, resumes only matching successful prompt/evidence/model hashes, preserves Gemini artifacts separately, and paces from the actual rate-limit headers. Routine tests clear all provider keys and use no external LLM calls.

## Remaining limitations

- Human review scores and claim-level citation-support judgments are pending.
- Citation identifier membership is automated; it is not factual or entailment verification.
- Seven frontend verification calls did not have their token counts saved, so an all-activity token total is unavailable.
- No live satellite position or telemetry service is integrated.
- The Phase 4 implementation and controlled cloud experiments are demonstrated; scientific quality assessment still requires human review.

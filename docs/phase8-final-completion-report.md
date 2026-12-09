# OrbitIQ Phase 8 final completion report

Date: 2026-12-10

## Outcome

The requested local fine-tuning and evaluation work was executed without external LLM calls. A three-epoch MiniLM triplet-loss experiment updated and saved a checkpoint, but the model-selection decision keeps pretrained MiniLM as the API default. The fine-tuned checkpoint is an AI-assisted exploratory artifact only. Human approval, independent passage relevance judgments, answer fact checking, and claim-level citation support remain pending. OrbitIQ is not represented as production-ready.

## Data and review

- Active corrected training dataset: 116 pairs (101 train, 15 validation), 232 negative candidates, 43 exclusions. All positive and negative passages are free of the reserved held-out documents; source groups are isolated across train and validation.
- AI-assisted recommendation: all 116 screened; 87 eligible (73 train, 14 validation), 29 excluded. Eligible JSONL SHA-256: `fbe38ad3ecc58c7b18cc8345b3afb8f67b1ddb44c32d80c5d40a8494e401289e`.
- Active v3 JSONL SHA-256: `759128460b99cfb286a4a5c58676854e57378d3a323d86c2d1194b99813f4b8b`. The earlier `0d4dc2…` report was an intermediate export before the passage-selector corrections.
- A preexisting reviewer-entered `ear-01` approval was preserved. Current v3 review status is 1 approved, 115 pending; 2 of 232 negative judgments recorded, 230 pending. The held-out v2 benchmark has 50 pending cases (35 ranking, 15 abstention), 127 original candidate passages; the local screen proposed 175 additional candidates. None of those relevance labels are human-approved.
- The separate AI screen assessed 20 existing balanced answer records and 2 responsible-AI cases. It assigned no subjective scores. Citation identifier check: 0 invalid IDs across saved references, 13 of 22 records cite evidence. Factual support remains unverified. The ambiguous-answer and misleading-premise risks are documented for human review.

## Actual model experiment

- Base model: `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.
- Apple M2 / MPS; 3 epochs; batch 4; learning rate `2e-5`; sequence length 128; seed 42; cosine triplet-margin loss 0.2; 73 triplets; 57 optimizer updates; duration 18.64 seconds.
- Training loss: `0.0644959 → 0.0263550 → 0.0184786`. Initial/final weight fingerprints differ. Checkpoint: `backend/data/models/phase8-v3-ai-assisted-minilm-triplet-v1/`, 91,588,801 bytes, 22,713,216 parameters, directory SHA-256 `c7d817dcad0e0bf0f7c637d1170edc52302431321e3f63c9981b6cee8f02c7d1`.
- Validation used 14 source-isolated cases. Both models: Hit@1 0.8571; Hit@3/@5 1.0; MRR@5 0.9286. The recorded selection decision was frozen before held-out evaluation.
- Held-out retrieval used the same 194-chunk corpus and 35 answerable questions. Pretrained: Hit@1/@3/@5 `0.7143/0.9429/0.9429`, MRR@5 `0.8048`, nDCG@5 `0.8398`. Fine-tuned: `0.6000/0.9143/0.9714`, MRR@5 `0.7462`, nDCG@5 `0.8029`. Fine-tuning lost on MRR/nDCG and top ranks; pretrained remains selected. The 15 provider-disabled abstention cases passed the deterministic API expectation checks.
- A metric cutoff defect was fixed: MRR is now truncated to the requested K. The saved held-out comparison was recomputed; validation metrics and selection artifacts record the cutoff correction.

## Verification

- Backend: 102 passed, 3 dependency deprecation warnings.
- Playwright: 20 passed. All seven sections open; retrieval, saved review workflows, HTTP errors, malformed JSON, and safe Markdown/math rendering are covered.
- TypeScript: passed. Production build: passed.
- Dataset validators: active v3 protocol returned no errors; historical v2 structurally valid (123 rows); v1 structural audit completed with 49 candidates and human release gate pending.
- npm audit: zero vulnerabilities (info/low/moderate/high/critical all zero).
- Screenshot/browser audit: all seven sections captured; mobile width 390px had no horizontal overflow; zero console errors, page errors, or failed requests.
- Current local service health: frontend `http://localhost:3020`; backend `http://localhost:8020`; `/api/health` ready with 194 chunks, 42 documents, 130 FAQs, 194 FAISS vectors, retrieval-only provider. CORS preflight from `http://localhost:3020` returned 200.

## Artifact locations

- Full methodology and academic rubric: [phase8-technical-enhancements.md](phase8-technical-enhancements.md)
- Local reviewer workflow: [phase8-review-guide.md](phase8-review-guide.md)
- Training run, curves, chart, selection decision, and held-out comparison: `backend/data/evaluation/phase8-ai-assisted-training-v1/`
- AI-assisted training screen: `backend/data/training/phase8-v3-ai-assisted/`
- AI-assisted held-out and answer-quality screens: `backend/data/evaluation/phase8-independent-v2-ai-assisted-review/`
- Seven section screenshots: `docs/screenshots/phase8/`
- Browser capture audit: `docs/screenshots/phase8/README.md`

## Limits and next steps

Do not use the AI-assisted screen as a substitute for human review. The independent release gate remains blocked pending training-pair/negative and held-out case/passage review. Claim-level evidence support and scientific correctness need human assessment. The checkpoint stays exploratory and the pretrained model serves the API. The live API does not instantiate the fine-tuned checkpoint because loading it in the async API/TestClient runtime caused a native PyTorch segmentation fault; offline comparison succeeds. No fine-tuning result establishes generalization from these small datasets.

To run the app locally:

```bash
cd /Users/ankitalokhande/Desktop/OrbitIQ/backend
ORBITIQ_LLM_PROVIDER=none PYTHONPATH=. .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8020
```

In another terminal:

```bash
cd /Users/ankitalokhande/Desktop/OrbitIQ/frontend
NEXT_PUBLIC_API_URL=http://localhost:8020/api npm run dev -- --hostname 127.0.0.1 --port 3020
```

No commit, push, deployment, external LLM request, or fine-tuning of held-out data was performed. Prior repository changes from the existing project remain in the working tree; review `git status --short` before staging. This report does not prescribe blanket staging.

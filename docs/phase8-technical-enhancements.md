# Phase 8 technical enhancements and measured results

## Current status

OrbitIQ now has an actual local MiniLM fine-tuning run and a separate AI-assisted exploratory dataset. This is an academic experiment, not a human-approved training release or production model promotion. The active API continues to use pretrained MiniLM. No provider calls were made for this Phase 8 work.

The runtime model-inspection endpoint (`GET /api/model/architecture`) reports the loaded Sentence Transformer revision, tokenizer and encoder configuration, pooling and normalization modules, parameter count, weight fingerprint, device, and FAISS dimensions. `/api/ready` separates process health from retrieval readiness; `/api/health` includes embedding and index status. Saved comparison evidence is exposed by `/api/model/comparison` and the Evaluation Dashboard.

## Datasets, provenance, and split controls

The original v1 training candidates and historical v2 candidates remain preserved. Historical v2 contains 123 records (106 train, 17 validation) and 246 proposed negative passages. Its earlier reserved-source negative leakage was corrected in the active v3 data.

Active v3 is `backend/data/training/phase8-v3/`: 116 records (101 train, 15 validation), 43 excluded records, and 232 regenerated hard-negative candidates. Its JSONL SHA-256 is `759128460b99cfb286a4a5c58676854e57378d3a323d86c2d1194b99813f4b8b`. V3 has zero reserved-held-out source documents in either positive or negative passages, and train/validation source groups are isolated across every passage. The v3 exclusion list contains 43 unique records: the 36 prior exclusions, two close-question duplicates, and five weak or misaligned candidates. `ear-01` and `ear-02` use revised Earth-observation passages that support their questions.

The separate AI-screened dataset is `backend/data/training/phase8-v3-ai-assisted/`. It examined all 116 candidates and recommended 87 for exploratory use (73 train, 14 validation); 29 were screened out. Its eligible JSONL SHA-256 is `fbe38ad3ecc58c7b18cc8345b3afb8f67b1ddb44c32d80c5d40a8494e401289e`. The screen used local MiniLM similarity, lexical signals, corpus metadata and split checks; this does not establish entailment, scientific accuracy, or human approval. The AI-assisted recommendation file explicitly marks human approval false.

The checksum previously reported as `0d4dc2…` came from an intermediate v3 export. The active checksum changed when the selector stopped emitting an unsupported source excerpt and the transit positive passage was corrected; the final manifest and JSONL now agree on `759128…f4b8b`. Earlier v1/v2 datasets and historical evaluation outputs were preserved.

The training protocol validates corpus metadata, positive and negative passage identity, reserved-source exclusion, group isolation, checksums, duplicate screening, and review provenance. `scripts/train_retriever.py --preflight` remains the human-approved release gate. The separate `--ai-assisted-exploratory --preflight` gate validates the AI-only recommendation dataset and its minimum split sizes without claiming approval. Held-out questions and labels are excluded from training and model selection.

One actual local human decision already exists in the ignored review store: reviewer-entered approval for `ear-01`, including its two negative judgments. It was preserved. The active v3 store has 1 approved and 115 pending records; 2 negative judgments are recorded and 230 remain pending. No other record has been human-reviewed as part of this work.

## Actual fine-tuning run

The training run used the locally cached `sentence-transformers/all-MiniLM-L6-v2`, immutable base revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, MPS on an Apple M2, batch size 4, 3 epochs, learning rate `2e-5`, sequence length 128, seed 42, cosine triplet-margin loss (margin 0.2), and AdamW. It used 73 AI-screened training records, 14 source-isolated validation records, and 73 triplets; there were 57 optimizer updates. No held-out examples were loaded.

Recorded training loss was 0.06450, 0.02636, and 0.01848 for epochs 1–3. Initial and final weight fingerprints differ, confirming optimizer updates. Duration was 18.64 seconds; process peak RSS was approximately 248 MB (this RSS figure does not include all unified/MPS memory). The saved checkpoint contains 22,713,216 parameters and is 91,588,801 bytes; checkpoint directory SHA-256 is `c7d817dcad0e0bf0f7c637d1170edc52302431321e3f63c9981b6cee8f02c7d1`. The local load/inference check produced a normalized 384-dimensional embedding. Environment and per-file hashes are recorded in `backend/data/evaluation/phase8-ai-assisted-training-v1/training_run.json`.

The training loss chart is `backend/data/evaluation/phase8-ai-assisted-training-v1/training_loss.svg`; epoch data is in `training_curves.json`. After correcting the cutoff bug, validation Hit@1 / MRR@1 was 0.8571 for both models; Hit@3 and @5 were 1.0; MRR@3 and @5 were 0.9286. Other metrics are in the run artifact. Selection remained frozen to the pretrained model because there was no measured validation gain and the dataset remains AI-screened and small.

## Frozen held-out comparison

After the selection decision was recorded, the two models were evaluated on the same 35 answerable questions, identical 194-chunk corpus and source-document relevance sets. The remaining 15 abstention cases were evaluated separately. These are AI-assisted candidate relevance judgments, not human labels. MRR is now computed within each requested cutoff; the report was recalculated after correcting an earlier cutoff bug in `metric_values`.

| Metric | Pretrained MiniLM | Fine-tuned candidate |
|---|---:|---:|
| Hit@1 / @3 / @5 | 0.7143 / 0.9429 / 0.9429 | 0.6000 / 0.9143 / 0.9714 |
| Precision@1 / @3 / @5 | 0.7143 / 0.3143 / 0.1886 | 0.6000 / 0.3048 / 0.1943 |
| Recall@1 / @3 / @5 | 0.7143 / 0.9429 / 0.9429 | 0.6000 / 0.9143 / 0.9714 |
| MRR@5 | 0.8048 | 0.7462 |
| nDCG@5 | 0.8398 | 0.8029 |
| Mean query embedding latency | 9.226 ms | 5.559 ms |
| Mean similarity-search latency | 0.090 ms | 0.047 ms |
| Parameters | 22,713,216 | 22,713,216 |

The fine-tuned candidate has slightly higher Hit/Recall@5 but lower first-rank accuracy, MRR@5, and nDCG@5. It is not promoted. The pretrained model remains the API default. The complete per-query report is `backend/data/evaluation/phase8-ai-assisted-training-v1/heldout_retrieval_comparison.json`. The live API intentionally does not instantiate the experimental checkpoint; a prior attempt to load it inside the async API/TestClient process triggered a native PyTorch segmentation fault. Offline evaluation loaded it successfully, so the Dashboard displays measured results while API search remains on the stable pretrained model.

## Held-out and answer-quality screening

The independent v2 candidate benchmark has 50 cases: 35 retrieval-ranking and 15 abstention, with 127 original proposed evidence passages. Its checksum is `19a276f4decb9e2e2e7bf68c7ae56d837f5530f854a1a851044c4db7b79bb6a1`. The local AI screen examined all 50 cases and all 127 passages, and proposed 175 additional corpus alternatives. All relevance judgments and all 50 human case decisions remain pending. An API-only, provider-disabled run passed the 15 deterministic abstention cases; this does not establish scientific appropriateness for every case.

The separate saved answer assessment covers 20 domain/strategy-balanced existing answers plus two responsible-AI examples. It makes no subjective rubric scores. Citation identifier checks found no invalid identifiers in these records and 13 records had citations; whether cited material factually supports each claim remains a human task. The two safety screens flagged that the ambiguous case may answer without clarification and that the misleading-premise case did not visibly correct its premise. All 22 reviews remain pending. The original 80-answer worksheet and all historical provider artifacts are preserved.

## Prompt outputs and evidence

The original five prompt strategies and saved experiments remain intact. Few-shot and structured options are additive. Structured output uses schema validation; citation identifier validation does not prove claim support. Claim-level lexical/semantic checks are screening signals only. The balanced review subset and two responsible-AI cases are available through the existing Evaluation Dashboard. Human ratings are blank unless a human enters them.

## Reproducibility and gates

From the repository root, the main commands are:

```bash
cd backend
PYTHONPATH=. .venv/bin/python ../scripts/prepare_phase8_ai_reviewed_training.py
PYTHONPATH=. .venv/bin/python ../scripts/train_retriever.py --ai-assisted-exploratory --preflight
PYTHONPATH=. .venv/bin/python ../scripts/train_retriever.py --ai-assisted-exploratory --device mps --epochs 3 --batch-size 4 --learning-rate 2e-5
PYTHONPATH=. .venv/bin/python ../scripts/evaluate_phase8_retriever_comparison.py
PYTHONPATH=. .venv/bin/pytest -q
```

The first two commands validate and prepare the exploratory dataset; the training command performs actual local optimization and overwrites that versioned checkpoint/run artifact if repeated. The independent release gate is still blocked pending human review of all used training labels and the 50 held-out cases. The AI screen, model run, retrieval benchmark, and local review decisions must not be described as independent human verification.

## Local application and verification

Frontend: `http://localhost:3020`; backend/API docs: `http://localhost:8020` and `/docs`. Playwright starts provider-disabled servers. The verified Mac Python environment is described by `backend/requirements-macos-arm64-py315.lock`; it is platform-specific.

The current automated verification run completed 102 backend tests and 20 Playwright tests. TypeScript validation, production build, v1/v2/v3 structural checks, screenshot audit, and npm security audit also passed; npm reported zero vulnerabilities. The seven section screenshots and mobile/console audit are in `docs/screenshots/phase8/`. Tests use no provider calls.

## Academic rubric status (not a grade)

| Criterion | Evidence | Status and limit |
|---|---|---|
| Problem definition and understanding | Scoped science-QA retrieval product, source-grounded responses, unavailable live-data handling | Implemented; source collection is modest and curated |
| Neural-network architecture and design | Runtime inspection of pretrained MiniLM and saved fine-tuned candidate | Integrated/inspected; architecture is not novel or custom-designed |
| Deep-learning model development and implementation | Actual triplet-loss optimization and changed checkpoint weights | Experiment implemented; candidate is not human-approved or production-selected |
| Model training, tuning, optimization | 3-epoch MPS run, loss curve and validation-only selection | Measured; tiny AI-screened dataset and small validation split limit conclusions |
| LLM selection and integration | Existing adapters, retrieval-only fallback and provider-safe tests | Implemented; no live provider call in this final phase |
| Prompt engineering and workflow | Five historical strategies, additive structured/few-shot paths, saved cases | Implemented; quality judgments still pending |
| Output validation, testing, performance evaluation | Citation ID checks, ranking metrics, human-review UI, regression coverage | Implemented with limits; factual grounding and scientific correctness need human evaluation |

No faculty mark is predicted. OrbitIQ is not represented as production-ready or independently validated. Human approval and scientific claim/citation review remain open.

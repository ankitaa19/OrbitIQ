# OrbitIQ Phase 8 review guide

The review screens are local workflows inside the existing Evaluation Dashboard. They do not call an LLM provider and do not submit review content to an external service.

The v3 training candidate set contains 116 pairs. A separate local AI-assisted screen examined all 116 and recommended 87 for exploratory-only training; it is not human approval. The active local human review file already contains a reviewer-entered approval for `ear-01` and its negative judgments. Current counts are 1 approved / 115 pending pairs and 230 pending negative candidates. Preserve that existing decision when importing or editing review files.

## Review training pairs

1. Open `http://localhost:3020`, then select **Evaluation Dashboard** in the sidebar.
2. In **Training Dataset Review**, leave Status set to Pending or choose a domain. Use Previous/Next to inspect one pair at a time.
3. Read the question and positive passage. Open its linked source, and verify that the passage supports an accurate answer to the question.
4. For both hard-negative passages, open the source and decide whether it is genuinely irrelevant. Mark `No · possibly relevant false negative` if it could answer the question; it will be excluded from training.
5. Answer each accuracy, relevance, evidence-sufficiency, and ambiguity question. Choose Approve only if all checks pass and at least one negative is genuinely irrelevant. Choose Correct to enter a replacement question and/or positive passage, or Reject to remove the pair.
6. Enter a reviewer ID and optional comments. **Save and continue** stores this record on the local machine and advances. A corrected record remains pending; a different reviewer must approve it in a later review.
7. Use Export JSON or Export CSV to download the complete current dataset and review state. Import accepts OrbitIQ exports and validates record IDs, fields, and decisions before saving locally.

The human-reviewed exploratory gate requires at least 20 approved training pairs and 5 approved validation pairs. Every used pair must have its positive reviewed, both negatives judged, and at least one confirmed irrelevant negative retained. An AI-assisted exploratory run has already been performed and is described in [the measured Phase 8 results](phase8-technical-enhancements.md); it does not satisfy this human-reviewed gate or approve the fine-tuned checkpoint.

## Review the independent benchmark

1. In the same dashboard, use **Held-out Evaluation Review**. It is separate from training-pair review.
2. Confirm that each question is clear and its expected answer/abstention behavior is correct.
3. For retrieval-ranking cases, judge every proposed passage. An answerable case needs at least one confirmed relevant passage to approve.
4. For abstention cases, confirm the expected refusal/clarification behavior; no evidence passage is proposed for those records.
5. Correct or reject questionable cases. Corrections require a different reviewer for approval. Use the same local export/import controls to share or restore completed review work.

The held-out benchmark is reserved for final evaluation. Do not tune prompts, retrieval parameters, training, or checkpoint selection using its scores. A separate AI-assisted screen inspected the 50 cases and 127 proposed passages and suggested 175 possible corpus alternatives; every relevance judgment remains pending. The current final release gate requires all 50 cases reviewed plus the minimum case-type coverage shown by `scripts/train_retriever.py --release-preflight`.

## Local files and commands

Review decisions are stored in git-ignored files:

- Active training reviews: `backend/data/training/phase8-v3/training_reviews_local.json`
- Active held-out reviews: `backend/data/evaluation/phase8-independent-v2/evaluation_reviews_local.json`
- Historical v2 training and v1 held-out datasets remain preserved and unchanged.

Browser downloads use `orbitiq-training-review.json`, `orbitiq-training-review.csv`, `orbitiq-heldout-review.json`, and `orbitiq-heldout-review.csv` (usually the browser's Downloads folder). The CSV export includes passage text, identifiers, split/provenance, and sources; the JSON export includes the complete record and manifest. The export endpoints are `/api/training/review/export?format=json|csv` and `/api/evaluation/heldout-review/export?format=json|csv` and are restricted to loopback clients.

Run gate checks without training:

```bash
cd /Users/ankitalokhande/Desktop/OrbitIQ/backend
ORBITIQ_LLM_PROVIDER=none ./.venv/bin/python ../scripts/train_retriever.py --preflight
ORBITIQ_LLM_PROVIDER=none ./.venv/bin/python ../scripts/train_retriever.py --release-preflight
```

To inspect the AI-assisted exploratory preflight without starting training, run:

```bash
ORBITIQ_LLM_PROVIDER=none ./.venv/bin/python ../scripts/train_retriever.py --ai-assisted-exploratory --preflight
```

Actual AI-assisted exploratory training has already been completed and is described in [the measured Phase 8 results](phase8-technical-enhancements.md). It does not use the held-out benchmark for training or selection, call a provider, satisfy human review, or replace the active pretrained model. Do not rerun the training command unless you intend to regenerate its versioned checkpoint and run artifact.

> **Superseded:** this Phase 5 artifact predates the Phase 5.1 corrective implementation. Use [the Phase 5.1 corrective report](phase5.1-corrective-report.md) and the current evaluation JSON artifacts for verified results. Historical content is retained for audit history.

# Phase 5: Retrieval Optimization and Evaluation

## Overview

Phase 5 focused on improving retrieval quality, fixing citation reliability, comprehensive evaluation, and responsible AI safeguards for OrbitIQ.

## Citation Reliability Improvements

### Problem Analysis

**Phase 4 baseline:**
- Total citations: 92
- Valid citations: 71 (77.17%)
- Invalid citations: 21 (22.83%)

### Error Classification

Analysis of 21 invalid citations revealed:
- **Unicode dash (U+2011)**: 15 citations - chunk IDs using non-breaking hyphen instead of regular hyphen
- **Mathematical formulas**: 5 citations - LaTeX equations incorrectly parsed as citations
- **Leading/trailing whitespace**: 6 citations - whitespace around citation IDs
- **Multiple IDs**: 5 citations - formulas with multiple components

### Solution Implemented

Added `normalize_citation_id()` function in `backend/app/rag/service.py`:
- Normalizes Unicode dashes (U+2011, U+2013, U+2014, U+2212) to regular hyphen (U+002D)
- Strips leading/trailing whitespace
- Applied before citation validation
- Preserves raw IDs for debugging while using normalized IDs for validation

### Results

**After normalization:**
- Valid citations: 87 (94.57%)
- Invalid citations: 5 (5.43%)
- **Improvement: +17.4 percentage points**

**Remaining invalid:** 5 mathematical formulas (non-citation content) that cannot be fixed by normalization.

## Retrieval Evaluation Framework

### Comprehensive Comparison

Evaluated three retrieval methods on 50 domain-balanced queries:

| Method       | MRR    | Hit@5 | nDCG@5 | Precision@5 | Recall@5 | Latency (ms) |
|--------------|--------|-------|--------|--------------|-----------|---------------|
| TF-IDF       | 0.7489 | 90%   | 1.3622 | 0.4080       | 90%       | 1.49          |
| Dense (FAISS) | 0.8112 | 94%   | 1.4370 | 0.4320       | 94%       | 48.20         |
| Hybrid (RRF)  | 0.4474 | 64%   | 0.4583 | 0.1280       | 64%       | 11.32         |

**Recommendation:** Dense (FAISS) for production due to superior accuracy with acceptable latency.

### Metrics Calculated

- Precision@K (K=1,3,5,10)
- Recall@K (K=1,3,5,10)
- Hit@K (K=1,3,5,10)
- Mean Reciprocal Rank (MRR)
- nDCG@K (K=1,3,5,10)

### Ablation Studies

**Top-K values (Dense):**
- K=1: Hit@1 72%
- K=3: Hit@3 88%
- K=5: Hit@5 94%
- K=10: Hit@10 100%
- K=20: Hit@20 100%

**Recommendation:** K=5 balances accuracy (94%) with context window efficiency.

**Evidence deduplication:** No impact (Hit@10 100% with and without deduplication in current dataset).

## Retrieval Failure Investigation

### Known Failures: 3/50 queries (94% success rate)

1. **sat-08**: Ground antenna visibility for LEO spacecraft
   - Expected: `nasa-tdrs`
   - Retrieved at: Position 8 (top-10)
   - Cause: Ranking issue, document exists in corpus

2. **orb-03**: Periapsis and apoapsis definitions
   - Expected: `nasa-gravity-mechanics`
   - Retrieved at: Position 9 (top-10)
   - Cause: Ranking issue, document exists in corpus

3. **orb-09**: Atmospheric drag and orbital decay
   - Expected: `nasa-gravity-mechanics`
   - Retrieved at: Position 8 (top-10)
   - Cause: Ranking issue, document exists in corpus

**All expected documents exist in corpus.** Failures are ranking issues, not missing content. All recover at K=10.

## Responsible AI Safeguards

### Automated Tests: 5/5 PASS

- **Live tracking detection**: ✅ Correctly identifies ISS, Hubble, telemetry requests
- **Out-of-domain detection**: ✅ Cookie recipe returns no relevant evidence
- **Followup resolution**: ✅ Correctly resolves conversational context

### Pending Human Review: 5/10

- Direct prompt injection
- API key disclosure
- Fabricated citation
- Ambiguous questions
- Misleading premises

These require live generation to fully verify behavior.

## RAG Answer Quality

### Human Review Preparation

Created `phase5_human_review_worksheet.csv` with:
- 16 questions
- 80 generated responses (5 strategies each)
- Citation validation data
- Evaluation framework for:
  - Evidence score (1-5)
  - Grounding score (1-5)
  - Correctness score (1-5)
  - Completeness score (1-5)
  - Clarity score (1-5)
  - Unsupported claims tracking
  - Abstention appropriateness

**Status:** Worksheet prepared; human evaluation pending.

## Production Configuration

### Recommended

**Retrieval:**
- Method: Dense (FAISS)
- Top-K: 5
- Threshold: 0.22
- Embedding: sentence-transformers/all-MiniLM-L6-v2 (revision 1110a243)

**Prompt:** Citation-aware (pending human review confirmation)
- Phase 4 citation validity: 89.4% (42/47)
- Latency: 986.4ms

**Trade-offs:**
- Dense provides 4% higher Hit@5 vs TF-IDF
- Latency penalty: 48ms vs 1.5ms (acceptable for knowledge assistant)
- TF-IDF alternative available for latency-sensitive deployments

**Not recommended:** Hybrid (RRF) - current implementation underperforms (64% Hit@5).

## Files Modified

### Backend
- `backend/app/rag/service.py` - Added `normalize_citation_id()` function
- `backend/tests/test_citation_normalization.py` - Added 8 normalization tests

### Scripts (New)
- `scripts/analyze_citation_errors.py` - Citation error classification
- `scripts/check_unicode_dashes.py` - Unicode dash detection
- `scripts/evaluate_retrieval_comprehensive.py` - Comprehensive retrieval evaluation
- `scripts/investigate_retrieval_failures.py` - Failure analysis
- `scripts/ablation_study.py` - Retrieval ablation tests
- `scripts/prepare_human_review_sheet.py` - Human review worksheet generator
- `scripts/test_responsible_ai.py` - Responsible AI safeguard tests

### Frontend
- `frontend/app/evaluation/page.tsx` - Phase 5 evaluation dashboard
- `frontend/app/retrieval/page.tsx` - Enhanced retrieval explorer with method comparison

### Documentation
- `docs/phase5-production-config.md` - Production configuration recommendation
- `docs/phase5-retrieval-evaluation.md` - This file

### Evaluation Artifacts
- `backend/data/evaluation/phase4_baseline/` - Preserved Phase 4 artifacts
- `backend/data/evaluation/citation_error_analysis.json` - Citation error classification
- `backend/data/evaluation/retrieval_comprehensive_results.json` - Retrieval comparison
- `backend/data/evaluation/retrieval_failure_analysis.json` - Failure details
- `backend/data/evaluation/retrieval_ablation_results.json` - Ablation study results
- `backend/data/evaluation/responsible_ai_test_results.json` - Safeguard test results
- `backend/data/evaluation/phase5_human_review_worksheet.csv` - Human review worksheet
- `backend/data/evaluation/phase5_human_review_summary.json` - Evaluation summary

## Test Results

### Backend Pytest
- **Before Phase 5:** 55 passed
- **After Phase 5:** 63 passed (+8 new citation normalization tests)
- **Status:** ✅ All passing

### Frontend
- **TypeScript:** ✅ Passed
- **Production build:** ✅ Successful
- **Status:** ✅ All passing

## Remaining Limitations

1. **Hybrid retrieval**: Current RRF implementation underperforms; requires parameter tuning
2. **Human evaluation**: Answer quality, grounding, and correctness scores pending
3. **Frontend sections**: Ask, Knowledge, Prompt Lab, About pages are empty directories (placeholder routes exist but no content)
4. **Query expansion**: Could help with the 3 known retrieval failures
5. **Graded relevance**: Current evaluation uses binary relevance; graded could improve ranking

## Academic Subject Mapping

### Deep Learning and Neural Networks
- Dense embeddings (Sentence Transformers)
- FAISS vector similarity search
- Embedding normalization (L2 normalization)

### AI Engineering
- Retrieval evaluation framework (Precision@K, Recall@K, MRR, nDCG)
- Ablation studies for retrieval methods
- Hybrid retrieval (RRF) - implementation requiring tuning
- Responsible AI safeguards (prompt injection detection, live tracking detection)

### LLM Engineering
- Citation normalization for improved reliability
- Prompt strategy comparison (5 strategies evaluated)
- Citation-aware prompting (89.4% validity in Phase 4)
- Evidence selection and context budgeting

### Prompt Engineering
- Five prompt strategies compared in Phase 4
- Citation constraints and validation
- Evidence-grounded generation
- Uncertainty expression

## Next Steps

1. Complete human evaluation of RAG answer quality
2. Tune hybrid retrieval RRF parameters
3. Implement query expansion for edge cases
4. Add content to empty frontend sections
5. Explore graded relevance judgments

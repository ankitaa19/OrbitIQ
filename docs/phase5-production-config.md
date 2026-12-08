# Phase 5 Production Configuration Recommendation

> **Historical recommendation, superseded by the Phase 6 audit.** The retrieval comparison used older split/metric artifacts, and prompt-strategy citation values below predate candidate normalization and LaTeX exclusion. Current retrieval results are in `retrieval_comprehensive_results.json`; corrected citation audit is in `phase5_citation_metrics.json`. Do not infer a superior prompt strategy from the historical values. The current small held-out comparison favors dense retrieval for the present prototype; human review is still required.

## Executive Summary

This historical configuration describes the Phase 5 recommendation at that time. It is retained for audit context and is superseded by the corrected split-aware results and citation audit linked above.

## Retrieval Configuration

### Recommended Method: Dense (FAISS) with Sentence Transformers

**Rationale:**
- **Superior accuracy**: MRR 0.8112 vs TF-IDF 0.7489
- **Higher hit rate**: Hit@5 94% vs TF-IDF 90%
- **Better ranking**: nDCG@5 1.4370 vs TF-IDF 1.3622
- **Complete coverage**: Hit@10 100% for all 50 evaluation queries

**Trade-offs:**
- **Latency**: 48.20ms mean vs TF-IDF 1.49ms
- **Acceptable**: 48ms latency is still well within acceptable response times for a knowledge assistant
- **User experience**: The accuracy improvement outweighs the latency cost

### Alternative: TF-IDF (for latency-sensitive deployments)

If sub-5ms latency is critical, TF-IDF provides:
- 1.49ms mean latency
- 90% Hit@5
- MRR 0.7489

However, this represents a 4% reduction in hit rate and lower overall ranking quality.

### Not Recommended: Hybrid (RRF)

Current Reciprocal Rank Fusion implementation underperforms:
- MRR 0.4474 (significantly worse than either method alone)
- Hit@5 64% (major degradation)
- **Action**: Requires RRF parameter tuning or weighted score combination before production use

## Citation Handling

### Normalization Strategy

**Implemented:**
- Unicode dash normalization (U+2011, U+2013, U+2014, U+2212 → U+002D)
- Trailing whitespace stripping
- Applied in `app/rag/service.py::normalize_citation_id()`

**Impact on Phase 4 data:**
- Original validity: 71/92 (77.17%)
- After normalization: 87/92 (94.57%)
- Fixable errors: 16/21 (76%)
- Remaining invalid: 5 mathematical formulas (non-citation content)

**Production behavior:**
- All citations are normalized before validation
- Normalized citations that match retrieved evidence are preserved
- Invalid citations are removed from the response

## Retrieval Parameters

### Top-K Recommendation: K=5

**Ablation results:**
- K=1: Hit@1 72%
- K=3: Hit@3 88%
- K=5: Hit@5 94%
- K=10: Hit@10 100%
- K=20: Hit@20 100%

**Rationale for K=5:**
- 94% hit rate balances accuracy with context window
- K=10 provides marginal gain (6%) at cost of larger context
- Context budget: 24,000 characters (configurable via `llm_context_char_budget`)

### Evidence Threshold

**Current**: 0.22 (from `settings.retrieval_threshold`)
**Strong threshold**: 0.45 (from `settings.retrieval_strong_threshold`)

**Recommendation:** Keep current threshold. Lower threshold ensures answers for borderline queries rather than excessive abstention.

## Prompt Strategy

### Historical prompt-strategy recommendation (pre-correction; not adopted)

**Based on Phase 4 data:**
- Highest citation validity: 89.4% (42/47)
- Latency: 986.4ms (comparable to other strategies)
- Well-suited for educational use case where source attribution is critical

**Caveat:** Human evaluation of answer quality, grounding, and correctness is pending. Final recommendation should await human review scores.

### Strategy performance summary (Phase 4):
- **Basic**: 75% citation validity, 973.8ms latency
- **Role-based**: 0% citation validity, 905.2ms latency
- **Context-grounded**: 0% citation validity, 972.6ms latency
- **Citation-aware**: 89.4% citation validity, 986.4ms latency
- **Uncertainty-aware**: 81.2% citation validity, 946.2ms latency

## Known Retrieval Failures

### 3/50 queries fail at top-5 (94% success rate)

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

**Mitigation:** All failures recover at K=10. Consider K=10 for critical queries or implement query expansion.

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

**Recommendation:** These require live generation to fully verify. Add to human review checklist.

## Resource Requirements

### Hardware (Current: Apple M2, 8GB RAM)

**Embedding model**: `sentence-transformers/all-MiniLM-L6-v2`
- Model size: ~120MB
- FAISS index: ~384 vectors × 384 dimensions
- Memory usage: Acceptable within 8GB

**Recommendation:** Current configuration is suitable for M2 with 8GB RAM. No changes needed.

## Final Configuration

```python
# backend/app/core/config.py
embedding_model = "sentence-transformers/all-MiniLM-L6-v2"
embedding_revision = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
retrieval_threshold = 0.22
retrieval_strong_threshold = 0.45
llm_context_char_budget = 24000
llm_context_token_budget = 6000

# Production retrieval method
# Use dense (FAISS) in app/retrieval/engine.py
# Method: "dense" (default in /api/search and /api/ask)

# Production prompt strategy
# Use "citation-aware" pending human review confirmation
# Fallback to "basic" if citation issues arise
```

## Limitations and Future Work

1. **Hybrid retrieval**: Current RRF implementation underperforms; requires tuning
2. **Top-K tuning**: K=5 recommended but K=10 could be tested for edge cases
3. **Query expansion**: Could help with the 3 known retrieval failures
4. **Human evaluation**: Answer quality, grounding, and correctness scores pending
5. **Graded relevance**: Current evaluation uses binary relevance; graded could improve ranking

## Monitoring Recommendations

- Track citation validity rate in production
- Monitor retrieval latency (alert if >100ms)
- Track abstention rate (target: <5% for in-domain queries)
- Log failed queries for periodic review

# Prompt experiment comparison

Provider: `groq`; model: `openai/gpt-oss-20b`.

Status: `completed`. Planned cases: 100; recorded cases: 100; actual provider requests: 80; successful generations: 80; retries: 0; live-tracking abstentions: 10; insufficient-evidence abstentions: 10; failed/unavailable: 0; not attempted: 0.

Generation success rate denominator: successful cloud generations divided by cases that were non-live and met the retrieval evidence threshold. Of 100 planned cases, 10 were live-tracking abstentions, 10 were insufficient-evidence abstentions, and 80 were generation-eligible provider cases. The generation success rate denominator is 80. Questions below the retrieval threshold are not provider requests. Citation-ID validity denominator is all citation IDs emitted by generated responses; this measures exact ID membership in that request’s evidence only.

> **Historical parser note:** these strategy table values use the original exact-match candidate extraction. The corrected Phase 6 candidate-level audit retains and normalizes Unicode variants, excludes five math false candidates, and reports per-strategy corrected denominators in `backend/data/evaluation/phase5_citation_metrics.json`. No strategy superiority is inferred from the historical exact-match table.

Citation identifier validity does not establish factual correctness or claim-level evidence support. A valid chunk ID can still fail to support a statement. Scientific correctness, grounding, citation support, and answer quality remain pending manual review.

| Strategy | Planned | Successful / eligible | Success rate | Live abstention | Evidence abstention | Failed | Valid IDs / all IDs (valid rate) | Invalid IDs / all IDs (invalid rate) | Mean latency ms | Median latency ms | Input tokens | Output tokens | Human review |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| basic | 20 | 16 / 16 | 100.0% | 2 | 2 | 0 (+0 not attempted) | 3 / 4 (75.0%) | 1 / 4 (25.0%) | 973.8 | 921.4 | 24470 | 5945 | pending |
| citation | 20 | 16 / 16 | 100.0% | 2 | 2 | 0 (+0 not attempted) | 42 / 47 (89.4%) | 5 / 47 (10.6%) | 986.4 | 911.6 | 25451 | 8217 | pending |
| grounded | 20 | 16 / 16 | 100.0% | 2 | 2 | 0 (+0 not attempted) | 0 / 5 (0.0%) | 5 / 5 (100.0%) | 972.6 | 906.4 | 24822 | 7381 | pending |
| role | 20 | 16 / 16 | 100.0% | 2 | 2 | 0 (+0 not attempted) | 0 / 4 (0.0%) | 4 / 4 (100.0%) | 905.2 | 876.5 | 24662 | 6801 | pending |
| uncertainty | 20 | 16 / 16 | 100.0% | 2 | 2 | 0 (+0 not attempted) | 26 / 32 (81.2%) | 6 / 32 (18.8%) | 946.2 | 927.5 | 25483 | 7241 | pending |

No strategy is designated superior. Abstentions and unavailable cases are excluded from successful-generation denominators and remain explicitly counted. The human review worksheet, including actual retrieved evidence and generated answers where available, is `docs/prompt-human-review-groq.csv`.

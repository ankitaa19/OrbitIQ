# Prompt experiment comparison

Status: `blocked_account_entitlement`. Planned cases: 100; recorded cases: 100; actual cloud generations: 0; deterministic safety abstentions: 10; failed/unavailable: 0; not attempted after quota/entitlement stop: 90.

Automated citation checks verify only whether cited IDs were present in that run’s retrieved evidence. They do not establish that a source supports a claim. Sentence-level citation presence is a coarse automated signal; material-claim support and scientific accuracy require human review. All subjective scores remain pending.

| Strategy | Recorded / planned | Successful generation | Deterministic abstention | Failed | Valid citations / all | Invalid citations / all | Mean latency ms | Median latency ms | Input tokens | Output tokens | Human review |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| basic | 20 / 20 | 0 | 2 | 0 (+18 not attempted) | 0 / 0 | 0 / 0 | n/a | n/a | 0 | 0 | pending |
| citation | 20 / 20 | 0 | 2 | 0 (+18 not attempted) | 0 / 0 | 0 / 0 | n/a | n/a | 0 | 0 | pending |
| grounded | 20 / 20 | 0 | 2 | 0 (+18 not attempted) | 0 / 0 | 0 / 0 | n/a | n/a | 0 | 0 | pending |
| role | 20 / 20 | 0 | 2 | 0 (+18 not attempted) | 0 / 0 | 0 / 0 | n/a | n/a | 0 | 0 | pending |
| uncertainty | 20 / 20 | 0 | 2 | 0 (+18 not attempted) | 0 / 0 | 0 / 0 | n/a | n/a | 0 | 0 | pending |

No strategy is designated superior. Incomplete or unavailable cases are excluded from successful-generation denominators and remain explicitly counted. The human review worksheet, including actual retrieved evidence and generated answers where available, is `docs/prompt-human-review.csv`.

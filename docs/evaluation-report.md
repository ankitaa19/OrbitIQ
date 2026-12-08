# Retrieval evaluation report

> **Earlier small benchmark:** this report describes an earlier 10-query evaluation split. Use the current 30/20/10 split artifacts and [Phase 6 audit](phase6-independent-audit-report.md) for final results.

## Dataset and methodology

The query set has 10 author-curated examples split before evaluation into development (3), validation (3), and held-out test (4). Three test questions have one source-chunk relevance label each; the fourth asks for live satellite information, has no relevant chunk, and is used as an abstention case. The labels have not been independently or panel verified. No thresholds or model settings were selected using the test split.

The script validates all judgment IDs against the current corpus and reports P@1, P@3, R@3, MRR, nDCG@3, mean and median retrieval latency. Each metric is macro-averaged over the three judged questions; the empty relevance query is excluded from ranking metrics and reported separately. P@K is relevant results divided by K, including missing result slots. Recall is retrieved relevant items divided by all judged relevant items. MRR is reciprocal rank of the first relevant result. Binary-gain nDCG discounts each rank by log2(rank+1). Latency is wall time for the retrieval method; the dense path includes query embedding. Cold starts and short-run variance affect these measurements.

## Held-out results

| Method | P@1 | P@3 | R@3 | MRR | nDCG@3 | Mean ms | Median ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| TF-IDF | 0.667 | 0.222 | 0.667 | 0.667 | 0.667 | 14.20 | 0.53 |
| Dense MiniLM | 1.000 | 0.333 | 1.000 | 1.000 | 1.000 | 8.84 | 9.19 |

Short-run latency varies substantially across repeated runs and machine load. These figures are exploratory only: three judgments are insufficient to support general claims.

## Embedding candidate benchmark

All candidates used the same chunks and same three judged held-out queries. They tied on all ranking metrics. Build time below includes model initialization and corpus embedding/index construction; cache size is the local model snapshot size.

| Model | Cache size | Process RSS | Model load | Corpus embedding | FAISS build | P@1 | P@3 | R@3 | MRR | nDCG@3 | Mean / median query ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all-MiniLM-L6-v2 | 91.6 MB | 265.6 MB | 1.59 s | 2.19 s | 0.07 s | 1.000 | 0.333 | 1.000 | 1.000 | 1.000 | 5.49 / 5.24 |
| bge-small-en-v1.5 | 134.5 MB | 272.4 MB | 1.85 s | 2.42 s | 0.12 s | 1.000 | 0.333 | 1.000 | 1.000 | 1.000 | 12.18 / 12.34 |
| all-mpnet-base-v2 | 438.7 MB | 363.1 MB | 2.23 s | 1.15 s | 0.10 s | 1.000 | 0.333 | 1.000 | 1.000 | 1.000 | 18.02 / 15.24 |

MiniLM remains configured by a resource-based decision rule: among candidates tied on the reported metrics, retain the compact default with the lowest cache size and resident process memory. This is not a quality win. RSS is total process resident memory after model and index initialization, including Python and framework overhead. Test ranking values are reported for transparency, not used for threshold tuning or model selection. No external reranker was tested.

## Reproduction and limits

Run `python scripts/evaluate.py` and `python scripts/benchmark_embeddings.py --include-mpnet`. Machine-readable outputs are `backend/data/evaluation/results.json` and `embedding_benchmarks.json`. Grow the independently reviewed judgments and rerun before drawing model conclusions.

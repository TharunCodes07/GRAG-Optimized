# Matched MetaQA search-depth comparison

300 identical test questions, 100 per question hop. Answer-set F1 and exact match use the same frozen LAYA plans and lexbeam reader. All methods have a 32,000-token ceiling. These are retrieval-plus-shared-reader scores and timings; planner inference and final LLM answer generation are excluded.

**Microsoft rows are experimental BFS extensions of GraphRAG 3.3.0 local search with equivalent indexed assembly. Microsoft has no native 1/2/3-hop switch.** Exact entity linking is shared with capsules. Incomplete unmodified/native timing diagnostics are excluded.

| Method | 1-hop F1 | 2-hop F1 | 3-hop F1 | Overall F1 | EM | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| MS + BFS 1 hop | 86.17% | 0.00% | 7.09% | 31.09% | 26.33% | 4.82 | 8.31 |
| MS + BFS 2 hops | 85.17% | 92.88% | 9.04% | 62.36% | 55.00% | 39.13 | 217.51 |
| MS + BFS 3 hops | 85.17% | 92.77% | 26.40% | 68.12% | 56.33% | 84.19 | 500.41 |
| Capsule previous (paired) | 82.55% | 80.05% | 56.86% | 73.15% | 53.67% | 22.27 | 37.75 |
| Capsule paths | 82.55% | 94.06% | 79.93% | 85.51% | 66.00% | 17.40 | 33.90 |

Capsule paths uses predicted-plan-guided **partial-capsule evidence** packing; selected variant B adds bounded frontier capsule lookups. The Microsoft BFS retrievers are plan-blind; all readers receive the same frozen predicted plan. This changes the retrieval/delivery policy. See the development selection and locked-test report in [capsule_paths_results.md](capsule_paths_results.md).

The two capsule rows use the paired test run, with control total p50/p95 22.27/37.75 ms and unchanged control F1. The earlier standalone fixed-depth matrix control timing (19.92/29.99 ms) remains archived; use the paired rows for before/after timing.

## Latency by question type

| Method | 1-hop p50 ms | 2-hop p50 ms | 3-hop p50 ms |
|---|---:|---:|---:|
| MS + BFS 1 hop | 4.53 | 5.13 | 5.35 |
| MS + BFS 2 hops | 47.28 | 13.18 | 58.09 |
| MS + BFS 3 hops | 71.23 | 109.72 | 66.82 |
| Capsule previous (paired) | 22.04 | 21.74 | 22.60 |
| Capsule paths | 22.00 | 13.15 | 16.73 |

## Candidate growth and delivered evidence

| Method | Mean candidate facts | Mean delivered facts | Mean context tokens |
|---|---:|---:|---:|
| MS + BFS 1 hop | 9 | 9 | 887 |
| MS + BFS 2 hops | 2091 | 794 | 11885 |
| MS + BFS 3 hops | 19868 | 1949 | 28370 |
| Capsule previous (paired) | 13403 | 2637 | 30481 |
| Capsule paths | 15469 | 1057 | 12237 |

Paired question bootstrap (5,000 resamples, 3-hop F1 difference, descriptive 95% interval):

- Capsule previous (paired) vs MS + BFS 3 hops: +30.46 points [+21.26, +39.69], n=100.
- Capsule paths vs Capsule previous (paired): +23.08 points [+16.87, +29.45], n=100.

The current capsule control reproduces the historical 73.1539% overall / 56.8571% 3-hop F1 on the current sample. These test questions have appeared in earlier campaigns and are a regression panel, not a new untouched holdout. New settings must be selected on development data.

Breadth expands candidate reach, while finite context packing can discard required intermediate edges. Candidate counts are distinct graph facts in the candidate pool; capsule counts are the union of the routed capsule pool. They are not traversal-operation counts. Larger search depth does not guarantee monotonic accuracy or latency.

Protocol: [hop_depth_protocol.md](hop_depth_protocol.md). Final timing-audited query records, protocol, hashes, and summaries: `artifacts/cache/hop_depth_final/`. The earlier indexed run is retained separately. Improvements, if present, retain separate provenance and development selection records.

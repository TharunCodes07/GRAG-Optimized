# Final capsule-path and Microsoft hop-depth comparison

Matched regression panel: **300 questions, 100 per hop**. All results use answer-set F1 and exact match with the same frozen LAYA cap-24 plans, shared lexbeam reader, exact entity linking, and 32,000-token ceiling. Latency includes retrieval and the shared reader; planner inference, final answer LLM, loading, and offline construction are excluded.

**Microsoft rows are explicit indexed BFS extensions of GraphRAG 3.3.0 local search. There is no native hop switch.** They are plan-blind during retrieval; the capsule path methods use the predicted plan. These are not Microsoft native generated-answer accuracies.

| Method | 1-hop F1 | 2-hop F1 | 3-hop F1 | Overall F1 | EM | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| MS + BFS 1 hop | 86.17% | 0.00% | 7.09% | 31.09% | 26.33% | 4.82 | 8.31 |
| MS + BFS 2 hops | 85.17% | 92.88% | 9.04% | 62.36% | 55.00% | 39.13 | 217.51 |
| MS + BFS 3 hops | 85.17% | 92.77% | 26.40% | 68.12% | 56.33% | 84.19 | 500.41 |
| Capsule baseline C | 82.55% | 80.05% | 56.86% | 73.15% | 53.67% | 22.27 | 37.75 |
| Capsule paths B | 82.55% | 94.06% | 79.93% | 85.51% | 66.00% | 16.05 | 30.91 |
| Capsule coverage H | 82.55% | 97.85% | 87.82% | 89.41% | 77.33% | 15.64 | 29.85 |

Final H has a **5.38× median speedup** over the Microsoft 3-hop extension on this panel. B/H times come from their same-run paired retest. Earlier capsule-control times come from the first-cycle paired control; Microsoft timings come from the audit-corrected matrix. Do not treat small differences across separate runs as a controlled speed ablation.

## Separate three-hop confirmation

**500 questions, disjoint from documented history only.** The identity inventory cannot rule out unavailable/unlogged history. All known prior IDs, matching question text and all vanilla train/dev question texts were excluded; 12,982 eligible identities preceded deterministic sampling. Cohort identities/predictions were fixed before the legacy regression result, and reader outputs were hashed before official answer joins. Never pool these results with the 300-question panel.

| Method | n | Three-hop F1 | EM | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|
| Capsule paths B | 500 | 78.55% | 48.80% | 17.71 | 33.65 |
| Capsule coverage H | 500 | 86.83% | 68.20% | 17.42 | 29.96 |

H F1 is **86.83%**, 95% question-bootstrap interval **[84.14%, 89.40%]**. Paired gain over B: +8.28 points [+6.46, +10.25]. Both the point estimate and interval lower endpoint exceed 75%. Repeated entities/templates can make an IID question bootstrap optimistic.

All 50 null plans and every failure remain in each denominator. Each method had one enforced frontier trip with base fallback; there were no token-budget/provenance violations or reader overflows.

## What changed and what it costs

B packs complete predicted paths and acquires a bounded set of frontier capsules. D diversifies four postings by marginal matching-edge coverage. Selected H adds a bounded offline boundary repair and then uses D. The repair represents all 3,963 facts missing from the old build, adding 7,820 memberships (0.2688%). It is a new construction variant: boundary allowance 270→334 and at most one extra radius edge, while retaining 900 nodes/3,200 edges per capsule and the same online limits.

Online limits: 32 initial + 32 extra capsules, 128 frontier nodes, two witnesses per node, 40,000 inspected matching pairs, 204,800 opened memberships, and the same 32k-token ceiling. No unrestricted KB adjacency enters online routing.

Fresh-process preparation: B 25.06 s / 1,627 MiB peak; H 70.34 s / 2,197 MiB peak. H trades additional offline work and memory for coverage. Combined experimental harness peak: 2,659 MiB. Planner inference for the 500 questions took 39.04 s separately; it is not included in the table latencies.

## Validation and reproducibility

54 tests passed. Three DEV passes (2,700 rows) selected H using frozen gates; no reselection followed either test. Independent proof audit reconstructed 2,500 records and 1,924,707 named edge/host pairs, including added facts, with exact costs and fallback checks. Parent review verified all 67 artifact hashes, current locked source hashes, prior B parity, all 368,420 train/dev exclusions, deterministic cohort ordering, and scoring chronology.

- [Astra round-two design](astra_3hop_round2_design.md)
- [Implementation, DEV gates and full results](capsule_paths_round2_results.md)
- [First-cycle results](capsule_paths_results.md)
- [Parent review](round2_parent_review.json)
- Artifacts: `artifacts/cache/capsule_paths/round2_v1/`; frozen lock, source archive, cohort and proof manifests are retained.

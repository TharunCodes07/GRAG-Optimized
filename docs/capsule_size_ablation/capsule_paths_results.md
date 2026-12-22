# Capsule path delivery: predeclared evaluation

C keeps top-32 whole-capsule packing. P packs complete predicted paths from the identical pool. B adds bounded capsule postings at intermediate frontier nodes. P/B are partial-capsule methods and use the cached predicted plan during retrieval; Microsoft indexed BFS extensions remain plan-blind.

All methods retain the exact entity, frozen LAYA cap-24 top-1 plan, 32,000-token ceiling and shared lexbeam reader. Planner inference and final answer LLM time are excluded. No gold labels enter routing.

DEV uses the same 300 IDs per cell in three measured passes with rotating cell order. Timing entries are medians of the three pass-level percentiles. Evidence and prediction hashes agree on all 900 method/question pairs across repeats.

| DEV cell | 1-hop F1 | 2-hop F1 | 3-hop F1 | Overall F1 | EM | Total p50/p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| C | 0.92679 | 0.81590 | 0.50488 | 0.74919 | 0.59333 | 24.48/46.41 |
| P | 0.92679 | 0.88528 | 0.65161 | 0.82123 | 0.62667 | 17.01/37.89 |
| B | 0.92679 | 0.93160 | 0.83895 | 0.89911 | 0.70667 | 17.57/29.23 |

Frozen selection: **B**. The predeclared acceptance requires 3-hop F1 ≥ .6500; overall F1/EM ≥ C; each short-hop F1 ≥ C − .005; zero guard/audit/reader violations; p50 ≤ 1.5×C; p95 ≤ min(2×C, 150 ms).

P: PASS; failed gates: none.
B: PASS; failed gates: none.

Selection lock: `artifacts\cache\capsule_paths\astra_paths_v2\selection_lock.json`; SHA-256 `85cf8c98d560963dbe48822aca4aeff8e7ae262473ac732cc00d033d8408b370`. Code, ordered DEV IDs, KB, capsule build, token costs, both plan caches and decision rule were hashed before test answers were opened.

Limits: three steps, 128 frontier nodes/layer, two witnesses/node, 40,000 matching edge/witness pairs (including rejected repeats), 32 initial + 32 additional capsules, 204,800 opened memberships, 512 + 128 posting requests. Trips and no-complete-path/no-fit outcomes fall back to C; all attempted work is timed. Seed membership scans and supergraph pushes remain the unchanged exact-seed index implementation.

C: retrieval p50/p95 21.91/42.36 ms; reader 2.53/3.99 ms; hard trips 0; reader overflows 0; saturation events 0; fallback counts across three passes {'current': 900}.
P: retrieval p50/p95 16.38/33.52 ms; reader 0.05/3.33 ms; hard trips 0; reader overflows 0; saturation events 0; fallback counts across three passes {'null_or_one_step': 321, 'no_complete_path': 39}.
B: retrieval p50/p95 16.96/27.09 ms; reader 0.06/2.65 ms; hard trips 0; reader overflows 0; saturation events 12; fallback counts across three passes {'null_or_one_step': 321, 'no_complete_path': 24}.

Offline capsule-only buckets/postings: 17.44 s; incremental process working set 483.0 MiB; process peak 1609.6 MiB. Validated 3,553 capsules / 2,909,763 memberships; max capsule size 3200; max seed memberships 3505; max supergraph degree 854. The memory delta includes retained buckets/postings and allocator effects; it is not a serialized index size.

Each delivered edge was audited against its named admitted capsule and the 32k cost recomputation. First-pass compact edge/capsule provenance is saved in `evidence_audit.jsonl`; all passes retain evidence/prediction hashes and work counters. Candidate/node audit unions are outside every timer. The offline represented-fact diagnostic is never used for routing or reported as budget-compliant accuracy.

| Locked TEST regression panel | Hop | F1 | EM | Total p50/p95 ms |
|---|---:|---:|---:|---:|
| Paired C | 0 | 0.73154 | 0.53667 | 22.27/37.75 |
| Paired C | 1 | 0.82553 | 0.73000 | 22.04/35.61 |
| Paired C | 2 | 0.80052 | 0.63000 | 21.74/38.37 |
| Paired C | 3 | 0.56857 | 0.25000 | 22.60/37.63 |
| Selected B | 0 | 0.85514 | 0.66000 | 17.40/33.90 |
| Selected B | 1 | 0.82553 | 0.73000 | 22.00/37.17 |
| Selected B | 2 | 0.94055 | 0.81000 | 13.15/34.02 |
| Selected B | 3 | 0.79934 | 0.44000 | 16.73/27.37 |

The panel has been historically seen; this is a locked regression comparison. The paired C F1 matches the frozen baseline within 1e-6. Paired bootstrap intervals are in `paired_deltas.json` (10,000 draws stratified within hops). No reselection follows test.

TEST three-hop F1 target .6500: PASS. Short-hop preservation within .005: PASS.

Overall paired F1 gain is **.12360** (95% stratified bootstrap interval [.09659, .15225]); the three-hop gain is **.23077** ([.16793, .29608]). One-hop F1 is unchanged, and two-hop gains .14004 ([.08638, .19776]). Overall total p50 falls from 22.27 to 17.40 ms (21.8%); p95 falls from 37.75 to 33.90 ms (10.2%). These timing deltas use the paired rerun on this machine.

Final verification: 26 new tests and all 8 existing GraphRAG parity tests pass. Three supplementary synthetic checks cover a path split across two capsules that each lack the complete path, an infeasible witness followed by a feasible overlapping witness, and a third independent witness rejected by the two-witness cap. An independent reconstruction of all 1,500 serialized first-pass DEV/test method/question records verified **2,524,763 edge/capsule provenance pairs**, exact token costs, candidate counts, all work limits and unchanged locked input/code hashes. The largest context used exactly 32,000 tokens; the largest opened evidence comprised 79,458 memberships. Details are in `artifacts/cache/capsule_paths/astra_paths_v2/independent_output_audit.json`.

Microsoft comparison rows belong to the complete matched indexed BFS extensions of GraphRAG 3.3.0 LocalSearchMixedContext (no native hop switch). Incomplete stock/unindexed timings and unbudgeted diagnostic unions must remain separate.

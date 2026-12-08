# Capsule-generation ablation results

**Scope:** a native MetaQA symbolic construction diagnostic using a frozen, trained BF16 LAYA relationship-path selector. Every arm uses capsules. No unrestricted graph retrieval or baseline RAG arm is included. The study does not measure generated answers, semantic-router end-to-end performance, or document QA.

Among the locked finalists, **radius3_boundary30** has the highest measured top-8 TEST F1: **62.61%**, versus 53.97% for the reference, using 1039 versus 345 selected facts on average. Under the 1,000-edge cap, **radius3_boundary30** has the highest measured F1: **61.58%**, versus 54.54% for reference. The paired intervals below show uncertainty; these rankings do not establish a universal production winner.

## Protocol

The full indexed KB contains 40,124 nodes and 134,741 typed directed facts. Each split uses 100 independently sampled questions per hop (300 unique DEV and 300 unique TEST questions in this run). Three construction seeds repeat the same questions; they are not additional independent examples. Each split contains 300 distinct casefolded question texts, with zero identical question texts across the two sampled splits. Plans were predicted once from question text and the indexed schema, cached with checkpoint/base/planner-source/question hashes, and shared across all variants. The inherited LAYA candidate generator uses its seven declared native relation types; the indexed construction graph retains all nine repository relation types. This fixed candidate limit can cause errors in every arm. The predeclared design is in [capsule_ablation_design.md](capsule_ablation_design.md).

The common router is the repository `CapsuleIndex.exact_seed_candidates`, with exact bracketed entity linking and a ranked pool of 32 capsules. Semantic embeddings and R-GCN are disabled. Top-8 uses the first eight capsules. The matched-budget analysis greedily accepts whole capsules from the same ranked pool while keeping their union at or below 1,000 unique facts; oversized candidates are skipped. This is a common cap, not an assertion of identical realized work. No gold answer or relation label enters routing, construction, budget pruning or plan inference.

The stock capsule supergraph can use portal-derived adjacency to rank capsules; this is a routing signal only. Traversal still cannot use a portal fact outside the selected capsule union. Explicit LAYA abstention returns an empty answer in every arm. There is no fallback search. Execution follows the predicted directed plan using only selected capsule facts, forbids repeated fact use, keeps at most two distinct witnesses per endpoint, and caps eligible edge visits at 5,000. Original adjacency entries scanned for membership checks are counted separately.

All variants retain node-coverage repair and the same capsule validator. Degree changes anchor selection only: sampled betweenness used in growth remains fixed. Ordinary BFS changes neighbor ordering in both initial and coverage-fallback capsules. Boundary allowance is a fraction of the maximum capsule-node budget, not pairwise overlap or a bound on realized duplication. Louvain/label-propagation partition an unweighted simple undirected projection; original typed directed facts remain unchanged. Communities are split into disjoint connected BFS regions of at most 1,000 nodes before common capsule growth.

## Development screen

The 16-arm matrix varies partition algorithm/resolution, anchors, radius, size, boundary allowance, and expansion ordering. The reference uses bounded regions, coverage/connector anchors, radius 2, 250 nodes/900 edges, 0.15 boundary allowance and relation-balanced expansion. **Effective parameter coupling:** `large` and `boundary30` produced byte-identical serialized builds at every seed. Both permit 75 outside-region nodes (500×0.15 versus 250×0.30), and the other enlarged budgets did not bind separately here. Their equal scores are one effective construction outcome, not independent confirmations of two mechanisms. Parameters and exact sample IDs were written to the protocol before scoring. The best non-combination community algorithm, best bounded-region parameter variant and overall best DEV top-8 F1 were locked, plus reference, before TEST scoring. Ties prefer fewer selected edges, then stable variant name. No test-driven retuning followed.

| Variant | DEV top-8 F1 | DEV ≤1000-edge F1 | Top-8 selected edges | Build seconds, mean | Capsules, mean |
|---|---:|---:|---:|---:|---:|
| radius3_boundary30 | 62.02% | 61.00% | 1072 | 59.95 | 6523 |
| louvain_radius3 | 60.84% | 61.12% | 819 | 53.04 | 7213 |
| radius3 | 58.12% | 58.59% | 726 | 58.99 | 7175 |
| large | 56.90% | 57.49% | 647 | 25.96 | 7700 |
| boundary30 | 56.90% | 57.49% | 647 | 26.27 | 7700 |
| louvain_degree | 56.70% | 58.11% | 332 | 21.59 | 7903 |
| label_propagation | 56.31% | 57.47% | 299 | 31.55 | 8785 |
| louvain | 55.76% | 57.30% | 331 | 23.70 | 8117 |
| louvain_r05 | 55.63% | 56.70% | 320 | 29.55 | 8527 |
| small | 55.00% | 56.25% | 228 | 24.81 | 8435 |
| reference | 54.66% | 56.06% | 352 | 26.43 | 8126 |
| degree_anchor | 54.65% | 56.00% | 361 | 24.24 | 8122 |
| louvain_r2 | 54.65% | 55.58% | 398 | 20.21 | 7282 |
| ordinary_bfs | 51.29% | 52.32% | 313 | 22.21 | 7938 |
| radius1 | 47.35% | 48.55% | 83 | 10.14 | 16882 |
| boundary0 | 24.90% | 25.38% | 169 | 7.99 | 10419 |

## Locked test results

Finalists: reference, label_propagation, radius3_boundary30.

| Budget | Variant | EM | F1 | Answer recall | Annotated complete support | Selected edges | Retrieval p50 / p95 ms | Planning + retrieval p50 / p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| top8 | reference | 43.44% | 53.97% | 53.18% | 53.22% | 345 | 3.53 / 4.96 | 31.49 / 46.87 |
| top8 | label_propagation | 46.11% | 57.15% | 55.94% | 56.00% | 296 | 3.27 / 5.36 | 31.45 / 46.74 |
| top8 | radius3_boundary30 | 48.44% | 62.61% | 60.79% | 59.89% | 1039 | 4.06 / 5.52 | 32.22 / 48.13 |
| edge1000 | reference | 43.67% | 54.54% | 53.69% | 53.44% | 946 | 3.77 / 5.23 | 31.76 / 47.06 |
| edge1000 | label_propagation | 46.56% | 58.36% | 57.04% | 56.56% | 911 | 3.50 / 5.59 | 31.64 / 46.97 |
| edge1000 | radius3_boundary30 | 47.89% | 61.58% | 59.69% | 59.00% | 986 | 4.43 / 5.97 | 32.59 / 48.55 |

## Latency for every approach

Retrieval is measured routing, capsule-union selection and restricted graph execution. LAYA planning includes candidate creation, packing and model inference. Planning + retrieval adds the recorded planning time to each paired query measurement, then computes the mean and percentiles over those sums. It is a reconstructed sequential cost, not a fresh end-to-end measurement. Loading, offline construction, semantic embeddings and LLM generation are excluded. The same recorded planning times are reused across configurations; repeated seeds do not create independent planner measurements. Build time is reported separately. Tiny timing differences on the shared laptop do not establish a reliable speed advantage.

### Development: top8

| Approach | F1 | Retrieval mean / p50 / p95 ms | Planning + retrieval mean / p50 / p95 ms | Mean build seconds |
|---|---:|---:|---:|---:|
| reference | 54.66% | 3.15 / 3.15 / 4.30 | 32.36 / 29.74 / 42.46 | 26.43 |
| louvain | 55.76% | 3.27 / 3.32 / 4.61 | 32.48 / 29.85 / 43.02 | 23.70 |
| louvain_r05 | 55.63% | 3.16 / 3.06 / 4.94 | 32.37 / 29.75 / 43.14 | 29.55 |
| louvain_r2 | 54.65% | 4.02 / 4.16 / 5.26 | 33.23 / 30.69 / 43.75 | 20.21 |
| label_propagation | 56.31% | 3.35 / 3.22 / 5.28 | 32.57 / 29.92 / 42.87 | 31.55 |
| degree_anchor | 54.65% | 3.24 / 3.29 / 4.33 | 32.46 / 29.84 / 42.89 | 24.24 |
| radius1 | 47.35% | 8.24 / 6.74 / 18.74 | 37.45 / 35.60 / 51.74 | 10.14 |
| radius3 | 58.12% | 3.88 / 3.80 / 5.43 | 33.10 / 30.55 / 43.35 | 58.99 |
| small | 55.00% | 2.84 / 2.62 / 4.44 | 32.05 / 29.42 / 42.70 | 24.81 |
| large | 56.90% | 4.07 / 4.15 / 5.36 | 33.29 / 30.71 / 43.32 | 25.96 |
| boundary0 | 24.90% | 15.35 / 15.30 / 24.11 | 44.57 / 43.33 / 58.45 | 7.99 |
| boundary30 | 56.90% | 4.13 / 4.18 / 5.47 | 33.34 / 30.75 / 43.32 | 26.27 |
| ordinary_bfs | 51.29% | 3.70 / 3.66 / 5.37 | 32.91 / 30.29 / 43.30 | 22.21 |
| louvain_degree | 56.70% | 3.37 / 3.41 / 4.72 | 32.59 / 29.92 / 42.72 | 21.59 |
| louvain_radius3 | 60.84% | 4.16 / 4.12 / 5.83 | 33.37 / 30.88 / 43.39 | 53.04 |
| radius3_boundary30 | 62.02% | 4.67 / 4.13 / 5.63 | 33.88 / 30.78 / 44.41 | 59.95 |

### Development: edge1000

| Approach | F1 | Retrieval mean / p50 / p95 ms | Planning + retrieval mean / p50 / p95 ms | Mean build seconds |
|---|---:|---:|---:|---:|
| reference | 56.06% | 3.38 / 3.39 / 4.54 | 32.59 / 29.99 / 42.68 | 26.43 |
| louvain | 57.30% | 3.50 / 3.56 / 4.86 | 32.71 / 30.08 / 43.22 | 23.70 |
| louvain_r05 | 56.70% | 3.38 / 3.28 / 5.21 | 32.59 / 29.96 / 43.29 | 29.55 |
| louvain_r2 | 55.58% | 4.27 / 4.42 / 5.53 | 33.48 / 30.95 / 44.01 | 20.21 |
| label_propagation | 57.47% | 3.58 / 3.44 / 5.53 | 32.79 / 30.16 / 43.03 | 31.55 |
| degree_anchor | 56.00% | 3.49 / 3.54 / 4.62 | 32.70 / 30.08 / 43.11 | 24.24 |
| radius1 | 48.55% | 8.30 / 6.81 / 18.79 | 37.52 / 35.66 / 51.80 | 10.14 |
| radius3 | 58.59% | 4.22 / 4.14 / 5.81 | 33.44 / 30.90 / 43.65 | 58.99 |
| small | 56.25% | 3.02 / 2.80 / 4.62 | 32.23 / 29.61 / 42.96 | 24.81 |
| large | 57.49% | 4.40 / 4.48 / 5.71 | 33.61 / 31.03 / 43.64 | 25.96 |
| boundary0 | 25.38% | 15.53 / 15.49 / 24.34 | 44.74 / 43.51 / 58.53 | 7.99 |
| boundary30 | 57.49% | 4.45 / 4.51 / 5.83 | 33.67 / 31.10 / 43.66 | 26.27 |
| ordinary_bfs | 52.32% | 3.93 / 3.90 / 5.62 | 33.14 / 30.54 / 43.55 | 22.21 |
| louvain_degree | 58.11% | 3.61 / 3.65 / 5.02 | 32.82 / 30.18 / 42.98 | 21.59 |
| louvain_radius3 | 61.12% | 4.53 / 4.47 / 6.29 | 33.74 / 31.24 / 43.65 | 53.04 |
| radius3_boundary30 | 61.00% | 5.05 / 4.51 / 6.09 | 34.26 / 31.16 / 44.84 | 59.95 |


### Paired test differences against reference

Intervals resample the 300 paired questions after averaging the three seed observations within each question (10,000 bootstrap draws). These are descriptive, unadjusted 95% intervals for the locked finalists; they do not correct for multiple DEV comparisons.

| Budget | Variant | F1 difference, percentage points | 95% interval | Across-seed F1 range |
|---|---|---:|---:|---:|
| top8 | reference | +0.00 | [+0.00, +0.00] | 53.39–54.63% |
| top8 | label_propagation | +3.18 | [+0.28, +6.13] | 54.36–59.25% |
| top8 | radius3_boundary30 | +8.64 | [+5.17, +12.15] | 61.93–63.71% |
| edge1000 | reference | +0.00 | [+0.00, +0.00] | 53.77–54.99% |
| edge1000 | label_propagation | +3.82 | [+0.95, +6.77] | 55.53–60.23% |
| edge1000 | radius3_boundary30 | +7.04 | [+3.74, +10.47] | 60.88–62.74% |

## Construction cost and coverage

Build time includes centrality, region partitioning, capsule growth, repair, supergraph building and invariant checks. Graph loading and index materialization are excluded. When combinations reuse a partition already built in the process, their build time excludes that cached partition computation. This is recorded as warm construction reuse, not cold-build latency. Edge duplication means total stored edge memberships divided by distinct facts represented in at least one capsule. Node/edge memberships are storage proxies; pickle byte sizes include Python serialization and are not deployment RAM.

| Variant | Node coverage | Edge coverage | Edge memberships | Edge duplication | Serialized build MiB |
|---|---:|---:|---:|---:|---:|
| reference | 100.0% | 82.98% | 292291 | 2.61× | 43.7 |
| louvain | 100.0% | 84.69% | 237852 | 2.08× | 43.0 |
| louvain_r05 | 100.0% | 84.77% | 310021 | 2.71× | 45.4 |
| louvain_r2 | 100.0% | 84.76% | 183095 | 1.60× | 40.1 |
| label_propagation | 100.0% | 84.48% | 347142 | 3.05× | 46.9 |
| degree_anchor | 100.0% | 83.08% | 289781 | 2.59× | 43.6 |
| radius1 | 100.0% | 72.27% | 99644 | 1.02× | 41.0 |
| radius3 | 100.0% | 90.79% | 716061 | 5.85× | 56.6 |
| small | 100.0% | 80.37% | 198684 | 1.83× | 40.6 |
| large | 100.0% | 87.15% | 397956 | 3.39× | 47.0 |
| boundary0 | 100.0% | 37.68% | 64069 | 1.26× | 29.8 |
| boundary30 | 100.0% | 87.15% | 397956 | 3.39× | 47.0 |
| ordinary_bfs | 100.0% | 81.68% | 253250 | 2.30× | 42.5 |
| louvain_degree | 100.0% | 85.14% | 228059 | 1.99× | 42.5 |
| louvain_radius3 | 100.0% | 92.49% | 702141 | 5.63× | 57.5 |
| radius3_boundary30 | 100.0% | 94.16% | 1015166 | 8.00× | 62.5 |

## Interpretation and limits

Annotated complete support asks whether every gold answer entity has a fact-distinct witness following the annotated directed relation sequence inside the selected capsule facts. This scorer runs only after routing, budget selection and LAYA output execution; annotations never affect returned predictions or query timings. Annotated support recall is the fraction of gold answer endpoints with such a witness. It is not recall over every possible gold witness path; the benchmark does not enumerate that denominator. The separate complete_endpoint_coverage field in raw records uses the predicted LAYA plan and is answer-recall=1. Missing answers can reflect planner error, capsule omission, bounded execution or KB/annotation differences; this experiment isolates changes across capsule arms but does not classify every miss.

Final records comprise 28,800 DEV and 5,400 TEST condition/query observations. TEST recorded 0 truncated predicted-plan executions and 0 truncated annotation scorers. Query timing covers routing, capsule-union selection and restricted plan execution. Cached planner time is excluded from those numbers and is recorded separately per question. There is no LLM generation time or end-to-end speedup claim. Timings come from one shared Windows laptop and are descriptive. DEVELOPMENT questions can overlap prior LAYA development exposure. The historical audit found 7/300 DEV IDs in prior evaluation artifacts. The first proposed TEST sample contained 30 historical IDs and was replaced before any TEST scoring, solely to remove overlap. The final TEST sample has 0/300 exact-ID overlaps with the 3,611 historical IDs found in 212 available source files. This audit does not rule out duplicate wording or unavailable histories. No document corpus or retraining is included. A finding here does not establish natural document-QA gains.

Per-hop scores, seed-specific scores, hashes, frozen sample IDs, exact settings and environment versions are in [capsule_generation_metrics.json](capsule_generation_metrics.json). Raw per-question records and serialized builds remain under ignored `artifacts/cache/capsule_generation/`. Production capsule defaults remain unchanged.

## Reproduction

Use the LAYA environment prepared by `scripts/setup_laya_followup.ps1`. Install the opt-in study dependencies with `python -m pip install -e ".[capsule-study]"`. The versioned `capsule_generation_history_audit.json` freezes the historical exclusions; supply `--history-audit` to use a different audited input. `scripts/audit_capsule_history.py` can independently rebuild the audit from declared historical roots. Supply the pinned base and selected adapter delta:

```powershell
python scripts/capsule_generation_ablation.py --data <metaqa-root> --base <laya-base> --checkpoint <adapter_best.safetensors> --questions 100 --seeds 42 43 44
python scripts/report_capsule_generation_ablation.py --input artifacts/cache/capsule_generation
python -m pytest -q tests/test_capsule_generation_ablation.py
```

# Capsule-size ablation: findings

Follow-on study to the capsule-generation ablation (`docs/capsule_generation_findings.md`).
Question this study answers: **how much bigger/deeper can capsules grow before accuracy
stops improving and latency or fact-exposure degrades, and which construction strategy
wins under the locked test lock?**

Machine-readable copy of every number in this report: `findings.json`.
Baseline status of the official Microsoft GraphRAG comparison (separate track, still
in flight): `ms_baseline_status.md`.

## Scope and method

- **Frozen inputs.** A predeclared protocol (`artifacts/cache/capsule_size_study/protocol.json`)
  seals 300 dev + 300 test MetaQA vanilla questions (1/2/3-hop, disjoint, casefold-checked),
  the cached LAYA relation-plan predictions (`plans.json`, no re-prediction), and the
  data/KB fingerprints. The protocol was written before any scoring.
- **Nine construction variants** (seed 42 dev screen):

| Variant | Hops | Nodes | Edges | Boundary allowance | Anchor | Build s | Capsules | Edge duplication |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| reference | 3 | 250 | 900 | (as prior study) | betweenness_coverage | 27.2 | 8,102 | 2.66× |
| radius3_boundary30 | 3 | 250 | 900 | 0.30 | betweenness_coverage | 61.0 | 6,520 | 8.02× |
| size_500_1800b30 | 3 | 500 | 1,800 | 0.30 | betweenness_coverage | 67.5 | 5,438 | 9.99× |
| size_750_2700b30 | 3 | 750 | 2,700 | 0.30 | betweenness_coverage | 68.9 | 5,187 | 12.23× |
| size_1000_3600b30 | 3 | 1,000 | 3,600 | 0.30 | betweenness_coverage | 99.7 | 4,875 | 14.03× |
| deep_h4_500_1800b30 | 4 | 500 | 1,800 | 0.30 | betweenness_coverage | 147.2 | 3,933 | 12.51× |
| deep_h4_750_2700b30 | 4 | 750 | 2,700 | 0.30 | betweenness_coverage | 134.7 | 3,794 | 17.54× |
| deep_h5_500_1800b30 | 5 | 500 | 1,800 | 0.30 | betweenness_coverage | 148.5 | 3,827 | 13.67× |
| big_degree_anchor | 3 | 500 | 1,800 | 0.30 | **degree** | 57.7 | 5,527 | 10.05× |

  The `reference` and `radius3_boundary30` builds are reused byte-identical from the
  prior study (config-identical cache reuse, provenance recorded in `builds.json`);
  the other seven were built for this study.
- **Query arms.** Candidate pool: top-32 exact-seed capsule routing. Reranks:
  `index`, `plan_aware` (plan-relation overlap with capsule relations),
  `rel_diverse` (relation-type count when no plan abstains). Budgets:
  `top8`/`top16` capsule counts, `edge1000`/`edge2000` unique-edge caps, plus a
  `token12000` context arm (12,000-token budget with per-fact token counts from the
  MS-GraphRAG fact-token study). No gold label enters construction, ranking,
  selection or timing; annotations are used only by the post-retrieval scorer and the
  scoring-only support audit.
- **No test-driven retuning.** Dev screens selected the finalists before any locked
  test read. Test reads (seeds 42/43/44) are the final pre-locked numbers for the
  candidates; any future change must come from fresh dev evidence under a new lock.

## Dev screen (seed 42): the whole curve

Dev top-8 F1, dev ≤1,000-edge F1, top-8 query p50/p95, and mean selected edges:

| Variant | Dev top-8 F1 | Dev edge-1000 F1 | Top-8 p50 / p95 ms | Top-8 selected edges |
|---|---:|---:|---:|---:|
| **deep_h5_500_1800b30** | **0.6880** | 0.5943 | 9.62 / 13.11 | 3,254 |
| **big_degree_anchor** | **0.6879** | 0.6356 | 5.29 / 7.77 | 1,857 |
| **size_750_2700b30** | **0.6864** | 0.6051 | 7.10 / 12.94 | 2,655 |
| deep_h4_750_2700b30 | 0.6836 | 0.5846 | 9.45 / 13.24 | 4,011 |
| deep_h4_500_1800b30 | 0.6819 | 0.6105 | 9.09 / 13.75 | 2,800 |
| size_1000_3600b30 | 0.6808 | 0.5510 | 13.41 / 21.27 | 3,551 |
| size_500_1800b30 | 0.6731 | 0.6281 | 5.17 / 7.59 | 1,850 |
| radius3_boundary30 (baseline) | 0.6123 | 0.6002 | 4.18 / 5.62 | 1,062 |
| reference (baseline) | 0.5526 | 0.5660 | 3.57 / 5.14 | 357 |

Reading the curve:

- **Top-8 F1 saturates around 0.686–0.688.** Going from reference (0.5526) to the
  first real size arm is a ~+12-point jump; everything beyond size_500/750/deep
  gains <0.5 point and starts to lose under the 1,000-edge cap.
- **The 1,000-edge cap inverts the ranking.** Bigger capsules expose more facts
  (3,254 vs 1,857 top-8 selected edges for the top two dev arms), so under a tight
  cap the larger arms lose their advantage — `size_500_1800b30` (0.6281) and
  `big_degree_anchor` (0.6356) out-score all the 750/1000-node and deep-h4/h5 arms
  on the capped budget.
- **`big_degree_anchor` is the efficient arm.** It matches the dev top-8 leader to
  within 0.01 point with degree anchors (no betweenness sampling at growth time:
  57.7 s build vs 134–148 s for the deep arms), the fastest query p95 (7.77 ms), and
  the best capped F1 (0.6356).
- **`size_1000_3600b30` is dominated**: 0.6808 top-8 (below all three promoted arms),
  the worst capped F1 (0.5510), the slowest query p95 (21.3 ms), 14× edge
  duplication and a ~100 s build. No budget where it wins.
- Latency is descriptive under concurrent laptop load; the p50/p95 gaps between
  arms are real but small (3.6–13.4 ms p50).

**Promotion gate (predeclared):** top-3 dev top-8 F1 excluding the two locked
baselines → `deep_h5_500_1800b30`, `big_degree_anchor`, `size_750_2700b30`.
(`deep_h4_750_2700b30` was 4th at 0.6836, 0.28 pt behind the 3rd — a real margin on
300 dev questions, not a rounding artifact; it was not promoted.)

## Locked test read (seeds 42/43/44, three candidates)

Top-8 F1 per construction seed, seed mean, and the ≤1,000-edge cap (seed 42):

| Candidate | Test top-8 F1 (42 / 43 / 44) | Seed mean | Test edge-1000 F1 (seed 42) | Δ top-8 vs radius3 | Δ edge-1000 vs radius3 |
|---|---|---:|---:|---:|---:|
| **big_degree_anchor** | 0.6584 / 0.6620 / 0.6509 | **0.6571** | **0.6295** | **+3.23 pt** | **+1.37 pt** |
| deep_h5_500_1800b30 | 0.6612 / 0.6644 / 0.6794 | 0.6683 | 0.5977 | +3.51 pt | −1.81 pt |
| size_750_2700b30 | 0.6686 / 0.6783 / 0.6583 | 0.6684 | 0.6001 | +4.25 pt | −1.57 pt |

Locked baselines (prior study, seed-42 only reads): reference 0.5397 top-8 /
0.5454 edge-1000; **radius3_boundary30 0.6261 top-8 / 0.6158 edge-1000**.
All three candidates clear reference by 11.9–12.9 top-8 points; only
`big_degree_anchor` clears radius3_boundary30 on **both** locked metrics.

### token-12,000 context arm (seed 42, aligned with MS-GraphRAG fact token counts)

| Candidate | Mean context tokens | F1 |
|---|---:|---:|
| big_degree_anchor | 11,802 | 0.6284 |
| size_750_2700b30 | 11,734 | 0.6069 |
| deep_h5_500_1800b30 | 10,960 | 0.6066 |

At a comparable ~12k context the native arm beats the two larger arms again —
`big_degree_anchor` holds the best token-budgeted F1 while filling the budget most
completely.

### Caveats (recorded, not decided)

1. **Dev-overfit gap.** All three candidates read below their dev seed-42 top-8 F1
   (dev 68.80/68.79/68.64 vs test-seed-42 66.12/65.84/66.86) — a consistent 1.8–3.0
   point gap, not a test improvement claim.
2. **Fact budget.** `big_degree_anchor` exposes ~1,830 top-8 facts vs ~1,039 for the
   locked radius3 read: its +1.37 pt capped gain is bought with ~75% more exposed
   facts. The token-12,000 arm shows the gap narrows when context is normalized.
3. **Seed-mean top-8 is not the winner's evidence.** `big_degree_anchor`'s
   seed-mean top-8 (65.71%) is the *lowest* of the three candidates (66.84%
   size_750, 66.83% deep_h5); the winner decision rests on the both-metrics
   locked bar, not on leading top-8 across candidates.
4. **Locked baselines were seed-42-only reads** in the prior study; the
   candidates' multi-seed numbers here are the first multi-seed read for these
   arms. Latency is descriptive (shared laptop, concurrent load).
5. Zero execution truncations across all 32,400 non-scoring test rows; 0 of 300
   test question IDs appear in any dev screen (protocol `shared_casefolded=0`
   re-verified on the raw files).

## Decision and what comes next

**Recommendation (pending the semantic-router lock): take `big_degree_anchor`
(hops 3, 500 nodes, 1,800 edges, 0.30 boundary allowance, degree anchors,
relation-balanced growth) as the native-quality capsule configuration, with the
common 1,000-edge query ceiling as the cost-matched arm and the 12,000-token
context arm as the context-matched comparison against official MS-GraphRAG.**
It is the only candidate that wins both locked metrics, the cheapest to build
(57.7 s) and query (7.8 ms p95), and the best token-budgeted F1. `deep_h5` and
`size_750` remain valid top-8-only alternatives if raw top-8 F1 matters more
than capped quality; `size_1000` and the deep h4 arms are dominated on this
evidence and are dropped from further arms.

**Next experiments (after the MS-baseline performance numbers land):**

- **Bigger/other budgets on the winner arm**: top16 and edge2000 reads for
  `big_degree_anchor` (present in the aggregate data, not yet reported), and a
  seed-43/44 token-budget read.
- **Anchor × size interaction**: big-degree anchors have only been run at
  500-node size; a `big_degree` arm at 750 nodes would test whether degree
  anchors keep their efficiency at larger budgets.
- **Relation-diverse rerank is currently weak** (see `aggregate.json`
  `rel_diverse` rows): worth one dev re-screen with a plan-weighted variant before
  dropping it.
- **Latency under clean load**: re-measure p50/p95 with no concurrent research
  jobs before quoting latency anywhere public.
- **MS-GraphRAG baseline completion**: the 70 remaining level-0 community reports
  (Gemini first, Groq fallback — see `ms_baseline_status.md`), then the
  `benchmark_microsoft_graphrag.py` retrieval/QA stage that puts the official
  baseline's QA accuracy on the same frozen question splits, so the token-12,000
  arm above is directly comparable.

## Reproduction

All numbers reproduce from disk with no model, GPU or API:

```
# re-aggregate every study JSONL into aggregate.json / builds.json
.venv-msgraphrag/Scripts/python.exe scripts/aggregate.py

# promotion gate + test decision (reads aggregate.json)
.venv-msgraphrag/Scripts/python.exe scripts/promotion_gate.py
```

The locked test sweep (needs CPU only; plans cache hits, no model load):

```
C:/Users/tharu/miniconda3/envs/torch-gpu/python.exe scripts/capsule_size_study.py \
  --dev-screen --test deep_h5_500_1800b30 big_degree_anchor size_750_2700b30 \
  --token12000 deep_h5_500_1800b30 big_degree_anchor size_750_2700b30
```

Study artifacts (gitignored): `artifacts/cache/capsule_size_study/` — `protocol.json`,
9× `build_*_42.json` + pkl builds, 9× `dev_*_42_screen.jsonl`, 9× `test_*_{42,43,44}_test.jsonl`,
3× `test_*_42_token12000.jsonl`, `aggregate.json`, `builds.json`,
`promotion_report.json`, `test_promotion_report.json`, `test_sweep.log`.

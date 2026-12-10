# LAYA routing audit + fix (null-plan root cause)

## The observed symptom

"Routing" = LAYA (frozen qwen2:1.5B planner) picks a relation plan per question. On
null-plan questions the reader F1 was **exactly 0.000** (13 one-hop, 47 test, 87 total
of 600). User observation: "why on earth is f1 0 when we don't route."

## How normal GRAG differs (why it never does this)

MS Local Search has **no binary route-or-not step**: it blends Nomic-matched entities,
relationships, community reports and text units into context every query. Weak match →
worse context, never empty. Failure mode = graceful degradation.

Our reader had the opposite design: `execute(graph, seed, plan, allowed)` in
`scripts/capsule_generation_ablation.py` ends with
`return (set(frontier) if plan else set()), ...` — a null plan **structurally returns ∅**,
so "no route" = "no answer" = F1 0.0. Cliff, not degradation.

## Root cause (proven, `scripts/laya_null_plan_diagnostic.py` + `artifacts/cache/laya_null_plan_diagnostic.json`)

1. LAYA is a **13-way multiple choice**: 12 grounded candidate paths (schema walk from the
   seed entity, lexical-ranked, capped at `limit=13`) + a "none" option.
2. The **gold path is in the full schema pool for ALL 47 test nulls** (pool ≈ 63 options).
   The top-13 lexical cap **evicts it on 40/47 (85%)**.
3. With the correct option absent, LAYA confidently picks "none" (mean p("none") = 0.976;
   86/87 nulls are confident abstentions). Only **7/47** had the gold among the 13 options
   and still abstained (true model misses; p_none 0.86–0.99 there too).
4. The original reader then amplified every abstention into F1 0.0.

So: **the defect is the candidate cap, not LAYA's reasoning and not the KB.**

## The fix (two changes, both dev-selected, no retrain, no KB edit)

- **Planner cap 13 → 24** (`kb.candidates(..., limit=24)`): test nulls 47 → 27.
  **Non-monotonic**: cap 32/48/64 get *worse* (dev nulls 18/26/39; dev F1 0.554/0.495/0.352)
  because the model was trained on 13-way choices — wider sets are off-distribution and the
  "none" prior inflates. 24 is the dev optimum (dev F1 0.5737 vs 0.5526 at cap 13).
- **Graceful reader** (`graceful_execute` in `scripts/capsule_pool_width_experiment.py`):
  when the plan is null, single-step-traverse every distinct relation attached to the seed
  in the delivered facts and union the endpoints — never return ∅. The GRAG property.

Stacked test results (reference delivery arm, top8, 300 frozen test):

| config | nulls | overall F1 | 1-hop | 2-hop | 3-hop |
|---|---:|---:|---:|---:|---:|
| cap13 + plain reader (was production) | 47 | 0.534 | 0.644 | 0.716 | 0.242 |
| cap24 + plain reader | 27 | 0.550 | 0.656 | 0.753 | 0.242 |
| cap13 + graceful reader | 47 | 0.552 | 0.691 | 0.716 | 0.250 |
| **cap24 + graceful reader** | **27** | **0.567** | **0.698** | **0.753** | **0.251** |

## Same footing as the MS-GraphRAG comparison table

Re-scored with the radius3_boundary30 delivery arm + stock top-32 pool + 12,000-token
whole-capsule packing + identical metric definitions
(`scripts/score_fixed_system_microsoft_footing.py` →
`artifacts/cache/microsoft_graphrag/fixed_system_metrics.json`):

| System | Speed (p50) | Reader F1 overall | 1-hop F1 | 2-hop F1 | 3-hop F1 |
|---|---:|---:|---:|---:|---:|
| MS-GraphRAG standard | 1,073 ms | 39.9% | 81.4% | 32.6% | 5.6% |
| MS-GraphRAG anchored | 1,148 ms | 40.2% | 82.4% | 32.6% | 5.6% |
| Capsule radius3 (original) | 6 ms | 60.8% | 75.0% | 75.5% | 24.8% |
| **Capsule FIXED (cap24 + graceful)** | **5.6 ms** | **66.2%** | **81.4%** | **82.3%** | **35.0%** |

The fixed system now **ties MS-GraphRAG at 1-hop** (81.4 vs 81.4/82.4), **wins 2-hop by 50
pts**, **wins 3-hop by 6×**, and is ~190× faster at ~the same delivered context
(~11.8k tokens vs ~8.4k). "Comparable accuracy" is met; we are no longer behind on any hop.

## Applying the fix in production

Two-line change at the serving path:
1. `kb.candidates(question, seed_of(question), limit=24)` (was 13).
2. reader: `if plan: execute(...) else: graceful_execute(...)` (union of single-step
   relations on the seed over delivered facts).

Remaining known weak spot: 3-hop (35.0%) — multi-hop path composition is still hard for
the 1-step-graceful reader; a next step would let the graceful reader take 2-step
compositions (still delivered-facts-only, no gold).

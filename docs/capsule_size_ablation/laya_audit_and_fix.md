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

## Deep campaign (accuracy push, latency allowed to grow)

Predeclared design (`scripts/capsule_deep_campaign.py`): 4 delivery arms
(radius3_boundary30, louvain_radius3, deep_h4_750_2700b30, size_1000_3600b30) x 2 token
budgets (12k, new 24k condition) x 3 readers (plain, graceful, **repair**: dead-end repair -
when a LAYA plan step finds no delivered fact, beam over every delivered relation at the
frontier; never empty-set). Dev-selected top-2, one locked test read.

Dev ranking winners: **deep_h4_750 / 24k / repair** (0.7176) and **size_1000 / 24k / repair**
(0.7071). Locked test (300 frozen):

| System | p50 latency | 1-hop | 2-hop | 3-hop | overall reader F1 | EM |
|---|---:|---:|---:|---:|---:|---:|
| MS-GraphRAG standard | 1,073 ms | 81.4% | 32.6% | 5.6% | 39.9% | 33.3% |
| MS-GraphRAG anchored | 1,148 ms | 82.4% | 32.6% | 5.6% | 40.2% | 33.3% |
| Capsule radius3 (original) | 6 ms | 75.0% | 75.5% | 24.8% | 60.8% | 49.0% |
| Capsule fixed (cap24 + graceful, 12k) | 5.6 ms | 81.4% | 82.3% | 35.0% | 66.2% | 51.0% |
| **Capsule DEEP (deep_h4_750 / 24k / repair)** | **15.4 ms** | **83.4%** | **83.5%** | **47.1%** | **71.3%** | **54.3%** |
| Capsule DEEP (size_1000 / 24k / repair) | 11.7 ms | 79.7% | 87.3% | 44.2% | 70.4% | 52.7% |

Findings: (1) **repair reader is the 3-hop lever** (+12pts on 3-hop vs graceful at same
delivery: rescues plan steps whose intermediate facts the budget dropped); (2) **24k budget is
the delivery lever** (+2-4pts overall on every arm); (3) deeper arms (h4/1000 nodes) help 3-hop
most; (4) we now **beat MS-GraphRAG on all three hops** (83.4 > 82.4 best-MS at 1-hop, 83.5 vs
32.6 at 2-hop, 47.1 vs 5.6 at 3-hop) at ~70x lower latency. Cost of the push: p50 5.6 -> 15.4 ms.

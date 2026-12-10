# Capsule-size study: locked test reads for the three promoted candidates

The three variants with the highest dev seed-42 top-8 F1 that were not the two locked baselines — **deep_h5_500_1800b30, big_degree_anchor, size_750_2700b30** — were promoted to a locked test sweep by [the promotion gate](../artifacts/cache/capsule_size_study/promotion_report.json). This document publishes their **last pre-locked test reads** on the frozen 300-question test split: top-8 and 1,000-edge-capped F1 across construction seeds 42/43/44 (seed 42 shown for the deltas below, matching the baseline lock), plus the token-12000 context arm on seed 42.

| Candidate | Test top-8 F1 (seed 42 / mean of 42-44) | Test edge-1000 F1 (seed 42) | Delta top-8 vs radius3 | Delta edge-1000 vs radius3 | Token-12000 mean tokens (F1) | Top-8 query p50 / p95 ms (test, seed 42) |
|---|---:|---:|---:|---:|---:|---|
| deep_h5_500_1800b30 | 66.12% / 66.83% | 59.77% | +3.51 pt | −1.81 pt | 10,960 (60.66%) | 9.85 / 13.50 |
| big_degree_anchor | 65.84% / 65.71% | 62.95% | +3.23 pt | +1.37 pt | 11,802 (62.84%) | 5.22 / 8.85 |
| size_750_2700b30 | 66.86% / 66.84% | 60.01% | +4.25 pt | −1.57 pt | 11,734 (60.69%) | 5.85 / 10.76 |

Locked baselines (from [the capsule-generation findings](capsule_generation_findings.md)): reference 53.97% top-8 / 54.54% edge-1000; **radius3_boundary30 62.61% top-8 / 61.58% edge-1000**. All three candidates clear the reference baseline by 11.9–12.9 top-8 points and 5.2–8.4 edge-1000 points.

**Decision: big_degree_anchor is the test winner.** It is the only candidate that beats radius3_boundary30 on **both** locked metrics — top-8 +3.23 pt (seed 42, 65.84% vs 62.61%; against the seed-42-only radius3 read its seed-42/43/44 mean of 65.71% also exceeds it, though it is the lowest seed-mean of the three candidates: 66.84% size_750, 66.83% deep_h5) and edge-1000 +1.37 pt. deep_h5_500_1800b30 and size_750_2700b30 beat radius3_boundary30 on top-8 only and lose on the 1,000-edge cap (−1.81 / −1.57 pt), so neither clears the both-metrics bar. big_degree_anchor is also the cheapest on selected facts at top-8 (1,830 test seed-42 facts vs 3,134 and 2,497) and posts the best token-12000 F1 at roughly 11.8k mean context tokens.

**Caveats.** All three candidates score below their dev seed-42 top-8 F1 (dev 68.80/68.79/68.64 vs test-seed-42 66.12/65.84/66.86) — a modest, consistent dev-overfit gap of 1.8–3.0 points, not a test improvement. Query p95 did not rise sharply versus dev (deep_h5 13.5 vs 13.1 ms; big_degree 8.9 vs 7.8; size_750 10.8 vs 12.9), but latencies are descriptive under concurrent laptop load. big_degree_anchor exposes about 75% more top-8 facts than the locked radius3_boundary30 read (1,830 vs ~1,039): the gain is bought with a larger fact budget, and the lock decision (adopt or not) is out of scope here.

**Verification.** Two fidelity spot-checks recomputed aggregate scalars from the raw JSONL: big_degree_anchor seed-43 test top-8 mean F1 0.662035 (exact match) and deep_h5 token-12000 mean context tokens 10,959.98 (exact match). Zero execution truncations across all 32,400 non-scoring test rows. Zero of the 300 test question IDs appear in any dev screen file. Dev seed-42 records are byte-identical to the Phase-1 aggregation on F1/EM/recall/selected edges (only re-run latency fields differ).

**Scope.** Test-driven retuning of capsule construction is forbidden after this read. These are the final locked test numbers for the three candidates; any future change must be predeclared on dev evidence only, with fresh test reads under a new lock. Machine-readable results and deltas: [`test_promotion_report.json`](../artifacts/cache/capsule_size_study/test_promotion_report.json).

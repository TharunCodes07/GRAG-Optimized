# Capsule-generation findings and recommendation

**The strongest measured native-quality setting is three-hop capsules with a 30% boundary allowance. Label propagation is the better candidate when reducing selected facts matters.** These are conclusions from a controlled MetaQA construction diagnostic, not a production semantic-router or generated-answer benchmark.

The subagent implemented and ran the predeclared 16-configuration workflow. All 48 construction runs completed, followed by 28,800 development and 5,400 test condition/query observations. There are 300 distinct questions per split and three construction seeds. Development selected the finalists before a single locked test evaluation. See the [full report](capsule_generation_report.md), [interactive chart](capsule_generation_comparison.html), [metrics and frozen protocol](capsule_generation_metrics.json), and [predeclared design](capsule_ablation_design.md).

## What the locked test establishes

| Capsule generation | Top-8 F1 | Selected facts | Retrieval p50 / p95 ms | Planning + retrieval p50 / p95 ms | Mean offline build s | F1 under 1,000-edge cap |
|---|---:|---:|---:|---:|---:|---:|
| Current bounded construction | 53.97% | 345 | 3.53 / 4.96 | 31.49 / 46.87 | 26.43 | 54.54% |
| Label propagation + common builder | 57.15% | 296 | 3.27 / 5.36 | 31.45 / 46.74 | 31.55 | 58.36% |
| Radius 3 + boundary allowance 0.30 | 62.61% | 1039 | 4.06 / 5.52 | 32.22 / 48.13 | 59.95 | 61.58% |

**Latency scope:** retrieval covers measured routing, capsule selection and graph execution. Planning + retrieval adds the recorded question-specific LAYA planning time (candidate creation, packing and inference) to each retrieval observation before computing percentiles. These are reconstructed totals from separately measured components, not a new sequential end-to-end benchmark. Loading, construction, semantic embeddings, R-GCN and LLM generation are excluded. The same planning measurements are reused across approaches. Offline construction is shown separately.

LAYA planning alone has a TEST median of **27.75 ms** and p95 of **43.67 ms**. Including it, top-8 query medians are **31.49 ms**, **31.45 ms** and **32.22 ms** for reference, label propagation and radius-3/boundary-0.30 respectively. The stronger quality setting adds about **0.73 ms** to the reconstructed median. The label-propagation/reference timing difference is too small to establish a reliable speed advantage on this shared laptop. The [full report](capsule_generation_report.md#latency-for-every-approach) gives mean, median and p95 latency for **all 16 named configurations under both budgets**; the interactive comparison can switch between latency and selected-fact cost.

The deeper/wider-boundary configuration gains **8.64 F1 percentage points**, with a descriptive paired 95% question-bootstrap interval of **[5.17, 12.15]**. It exposes about three times as many facts at top-8. Under the common 1,000-fact ceiling, the gain remains **7.04 points [3.74, 10.47]**, at 986 versus 946 realized facts. This is a common ceiling, not perfectly identical work.

Label propagation gains **3.18 points [0.28, 6.13]** while selecting about **14% fewer facts** at top-8. It is not an across-the-board cost reduction: mean construction rises from 26.43 to 31.55 seconds, and stored edge duplication rises from 2.61x to 3.05x. Its F1 also varies more across the three construction seeds. Intervals are descriptive and unadjusted for multiple comparisons.

The quality-first configuration costs 59.95 seconds to construct on average, versus 26.43 seconds for reference, and raises stored edge duplication to 8.00x. Complete annotated-support coverage improves from 53.22% to 59.89%. Its three-hop question F1 is still only **36.62%**; this does not solve all long-path retrieval failures.

## What the development ablations explain

- **Boundary access is essential in this construction.** Zero boundary allowance falls from 54.66% to 24.90% F1 despite 100% node coverage. Covering nodes does not ensure that useful fact sequences survive.
- **Depth helps at a cost.** Radius 1 scores 47.35%; radius 3 scores 58.12% versus the radius-2 reference at 54.66%. Radius-3 growth takes roughly twice as long and stores more repeated facts.
- **Keep relation-balanced expansion.** Removing it lowers F1 to 51.29%. Changing only anchors to degree leaves F1 essentially unchanged at 54.65%.
- **Louvain is useful, but was not the best standalone algorithm here.** Resolution 1 reaches 55.76% development F1, versus 56.31% for label propagation. Resolutions 0.5 and 2 score 55.63% and 54.65%. Louvain plus radius 3 reaches 60.84%, but the radius-3/boundary-0.30 combination reaches 62.02%. Louvain was not independently evaluated on the final test because it did not win the predeclared algorithm slot.
- **The radius/boundary combination adds more than either isolated change in this sample.** Its development difference-of-differences is +1.66 F1 points. This is a descriptive interaction, not an independently confirmed test interaction: the separate component arms were not test finalists.

The nominal large-capsule and boundary-0.30 arms produce **exactly identical capsule node/edge memberships for all three seeds**, verified independently from saved builds. Both allow 75 outside nodes: `500 * 0.15` and `250 * 0.30`. The other limits do not change the generated contents here. Their matching 56.90% development F1 is therefore one effective construction result, not independent evidence for two improvements. Future size-only studies should hold the absolute outside-node budget fixed.

Community algorithms also require normalization: their communities become disjoint connected BFS pieces before common growth, whereas the existing bounded partitioner can reuse bridge connectors. This compares bounded construction pipelines, not a pure modularity objective with identical region-overlap mechanics.

## Decision

Keep the current production defaults pending validation with the intended semantic router and final answer generator. For the next native-quality configuration, take **radius 3, boundary allowance 0.30, 250 nodes, 900 edges, five coverage/connector anchors and relation-balanced expansion**, preferably with the common 1,000-edge query ceiling. For a lower selected-fact alternative, take **label propagation with the existing radius-2 capsule settings**. Neither recommendation claims document-QA transfer.

## Verification

The complete regression suite passes: **110 passed, 3 skipped** (optional local tokenizer assets are absent in this checkout). Independent checks reproduced every reported development/test aggregate from raw records, verified unique question/variant/seed/budget tuples, confirmed 1,000-edge limits and zero execution truncations, and matched the final script to its protocol hash. The final test has zero exact-ID overlap with 3,611 known historical evaluation IDs. No identical question text occurs across the two sampled splits. Source audits do not establish absence from unavailable histories or all historical wording duplicates.

The same trained BF16 LAYA decisions are reused across arms. Semantic embeddings and R-GCN are disabled; traversal uses selected capsule facts only. Retrieval-only times exclude LAYA planning; the reconstructed planning + retrieval columns include its recorded cost. All query times exclude LLM generation. The model cache remains local; reproduction requires the pinned base plus the selected trained delta documented in [the finalization record](laya_finalization.md).

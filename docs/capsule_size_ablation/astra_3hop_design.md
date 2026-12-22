# Three-hop capsule delivery after the matched Microsoft run

Design for implementation, 17 December 2026. Only the diagnostics below have run. Freeze the two proposed variants and the decision rule before scoring either variant. Use the existing laya-final checkout.

## Recommendation

Keep the frozen build, exact seed, cap-24 predictions and shared lexbeam reader. First, pack complete predicted paths drawn from the existing 32 capsules. Then test a bounded lookup of additional capsules at intermediate nodes, especially at step two. Call both variants **partial-capsule evidence**. They change the whole-capsule delivery policy. The second also changes candidate breadth. State that the retriever gets to use the cached plan in addition to the reader. The Microsoft BFS extensions remain plan-blind during retrieval.

Do not train a planner, change the reader, raise the ceiling, add portals or rerun Microsoft for this screen. Do not union the runner-up with the top plan. All 300 cached top-1 choices agree with the separate top-two cache. Of 100 three-hop DEV rows, 93 top-1 plans exactly match the annotated directed sequence, two differ and five are null. The runner-up matches none of those seven sequences. Keep null handling fixed for comparability. Separate future work on null recovery might help short questions, where the runner-up matches 5/6 one-hop and 2/4 two-hop nulls.

## What the DEV audit measured

Reconstruct with `scripts/capsule_pool_width_experiment.py::split_rows(DEFAULT_DATA, 'dev')` (seed 61226, 100 per hop), `scripts/capsule_3hop_campaign.py::{load_common,load_preds}`, direct read-only pickle load and `scripts/capsule_generation_ablation.py::index_build`. All 300 IDs join. Use `_entity_id` on the bracketed string. The diagnostic compares predictions to `scoring_only_plan` only for grouping after prediction. All traversals used cached predicted plans. No test answers were inspected.

| DEV measure, mean per question unless marked | 1 hop | 2 hops | 3 hops |
|---|---:|---:|---:|
| Matching plans out of 100 | 90 | 92 | 93 |
| Control lexbeam F1, whole capsules at 32k | .92679 | .81590 | .50488 |
| Control EM | .86 | .68 | .24 |
| Control recall | .95958 | .79318 | .46334 |
| All top-32 facts, lexbeam F1, diagnostic only | .92345 | .88528 | .65167 |
| Questions gaining / losing F1 in that diagnostic | 0 / 2 | 20 / 0 | 43 / 3 |
| Tokens for all top-32 facts, rounded | 165,072 | 154,308 | 167,215 |
| Tokens actually packed by control, rounded | 30,520 | 30,478 | 30,630 |

The diagnostic union exceeds 32,000 on **every** DEV row. Never put those union scores in a budget-compliant results table. Three-hop control delivers 2,642 distinct facts on average from 14,184 candidates. On the same questions, even taking all capsules containing the original seed gives only .66758 lexbeam F1 without a budget. Simply increasing seed breadth leaves substantial loss.

### Where predicted paths disappear

On the 93 matching three-hop plans, replay `build_adj(graph, sorted(edge_ids))` and `expand_hop` with only the predicted (relation, direction), two distinct last-edge witnesses per node, no edge reuse and 40,000 visits. Remove the seed from final endpoints for this diagnostic to mirror lexbeam. This differs from the benchmark's separate `strict_f1` calculation, which should be kept unchanged. Compare three nested evidence sets offline.

| Evidence set | Predicted-path F1 | Empty final sets | Largest cost of retained complete paths |
|---|---:|---:|---:|
| Whole-capsule control | .50365 | 23 | — |
| All top-32 candidate facts | .66841 | 12 | 512 tokens |
| All facts represented anywhere in the build | .89862 | 7 | 1,267 tokens |

The last row is a **coverage diagnostic only**. It materializes the union of 130,778 capsule facts out of 134,741 KB facts offline. No such union, full-graph adjacency, or missing 3,963 facts may serve queries. Neither union score is a promised result or a mathematical bound on a repair reader. Cost is the header plus unique fact-row costs of all stored witnesses to non-seed final nodes, including false positives. In the top-32 pool those costs have median 93 and p95 469 tokens. The small size suggests packing evidence directly is practical.

Compare reachable node sets after each predicted step. From the control to the top-32 union, the first additional node appears at steps 1 / 2 / 3 on 3 / 38 / 8 questions, with no difference on 44. From the top-32 union to all represented facts the corresponding counts are **0 / 47 / 16**, with no difference on 30. On 54 of 93 rows the latter comparison improves predicted-path F1, and on one it falls. A nonempty frontier can still be incomplete. A repair that triggers only when the entire step dies misses that case.

For a separate local coverage check, use the intermediate nodes reached by the frozen predicted plans on the offline union, across all 95 non-null three-hop rows. For each node and next directed relation, rank individual capsules by descending matching incident edge count, breaking ties by capsule ID. Count distinct incident edges per occurrence, before witness exclusions. At step two the first capsule covers 1,169/1,558 incidences and the first four cover 1,310/1,558. At step three the first covers 1,072/1,098. Frontier widths at the two steps have p95 values 4 and 49.3, maxima 4 and 79. These are local coverage statistics, not results of a new retrieval run. They motivate spending more lookups per node at step two.

## The three DEV cells

1. **C, current**. Match `scripts/benchmark_hop_depth.py::evaluate` exactly. Use `index.exact_seed_candidates(seed_node_ids=[seed], limit=32, query_vector=[])`, then `scripts/score_microsoft_comparison.py::pack_capsules(pool, costs, 32000, header)` and `run_reader('lexbeam', graph, seed, plan, allowed, question, None)`. Reproduce the first table before evaluating changes.
2. **P, paths from the same pool**. Use the identical ordered pool. For plans of length 2 or 3 only, collect and pack complete predicted paths as specified below. No additional candidates.
3. **B, paths with frontier capsules**. Same as P, plus the lookup below before each step after the first. Keep the initial 32. Admit at most 32 extra distinct capsules in total, for at most 64 per query. This is a capsule-membership lookup at a reached node. It does not require a direct supergraph link.

Choose the branch by **predicted** plan length alone. Null and length-one plans use C. Reject malformed caches, invalid directions or unexpected plan lengths before evaluation. Never use the question ID, annotated hop, question type, gold plan, gold answers or comparison-system output as routing inputs. Use IDs only for cache joins and audit. Do not mix in cap-32/48/64 plans.

### Implementation contract

- Add an isolated helper such as `src/optimized_grag/retrieval/capsule_paths.py` and a driver `scripts/benchmark_capsule_paths.py`. Reuse the existing exact-seed index, frozen packer, reader, scoring and sample loaders. Avoid modifying the existing benchmark, historical scripts or package files. Keep the retriever API narrow. Inputs are the index, seed, predicted plan, capsule-only metadata, fact costs, header, budget and mode. Return allowed IDs, token count, source capsule per delivered edge and counters. Never return answer IDs to the scorer from routing.
- Build B's auxiliary index once from `result.capsules` only. For each capsule count distinct edges per `(node_id, UPPER_REL, direction)` using source/out and target/in. Keep only the best four **capsule IDs** per key under the ordering above. Store no union of neighbor IDs in these postings. Build for all keys, independent of questions. Resolve evidence from the opened capsule's own edges. Assert ID, direction, endpoint and cost consistency at load, and report incremental build time and memory. The build contains 3,553 capsules, 2,909,763 edge memberships and at most 3,200 edges per capsule.
- For each opened capsule, inspect its edges once and build query-local directed buckets only for the predicted steps. A precomputed per-capsule equivalent is fine if the same admission rule is enforced. Keep the first admitted source capsule per edge and deduplicate by edge ID. Sort matching buckets by edge ID. For B, before expanding step two, request ranks 1 through 4 from the posting for each current node and the next step. Visit all nodes in sorted order at each rank before moving to the next rank. At step three request only rank 1 per node. Skip duplicate admissions. Stop adding capsules at 32 extra, continue on admitted evidence and log saturation. Use the existing frontier, without retroactively restarting earlier steps. No extra lookup at the original seed on step one.
- Start with the seed and one empty witness. Mirror `scripts/capsule_3hop_campaign.py::expand_hop` on the admitted buckets. Expand only the predicted relation and direction, sorted nodes, deterministic witnesses, never repeat an edge in a path, retain up to two witnesses with distinct last edges per endpoint. No lexical repair inside routing. Keep non-seed terminal witnesses only after the final step. The separate shared reader performs any repair.
- Pack one full witness per endpoint before considering second witnesses. Within each pass sort by standalone unique path token cost, endpoint ID and path edge-ID tuple, using the cheaper witness first for each endpoint. Charge the header once and only unseen edges thereafter. Add the entire missing portion if it fits, else skip that witness and continue. Never emit a prefix as supporting evidence. No filler is necessary. Recompute `header + sum(costs[e] for e in allowed)` and assert equality and at most 32,000. The frozen token file's header is 7. Its historical budget field is 12,000, so pass the study ceiling explicitly.
- If no full non-seed path fits or survives, run C's packer on the original pool and log the reason. This preserves the lexical repair opportunity. Charge all attempted work plus fallback. Pass only the delivered set to the unchanged reader and run it once. The reader can recombine delivered edges. Score exactly its returned set. For nulls the existing graceful reader filters by allowed IDs. Do not use its graph-neighbor calls to discover candidates. The historical strict scorer is separate and untimed.

### Bounds and audit

Set hard limits of three steps, 128 frontier nodes per layer, two witnesses per node, 40,000 inspected matching edge/witness pairs cumulatively (count even rejected repeats), 32 + 32 opened capsules and 204,800 opened edge memberships. At most 512 + 128 posting entries can be requested. On frontier or inspection overflow, discard partial routing results, record a hard trip and use C within budget. Reject a mismatched build at startup. A full extra-capsule allowance is a logged saturation, distinct from a hard trip. Keep reader overflow separate. Check the limits during expansion, before inserting an excess node or processing an excess pair.

The 32-candidate limit does not bound work inside `CapsuleIndex.exact_seed_candidates`. It scans seed memberships for incident counts and pushes supergraph neighbors. On this fixed build the maximum node membership is 3,505 and maximum supergraph degree is 854. Validate these build limits and report seed membership counts separately from opened evidence. If needed, precompute the exact per-capsule incident counts offline and prove ordered top-32 parity on all DEV seeds before using that optimization. Do not cache per-question results. Keep all online lookup, sorting, path enumeration, packing and fallback inside retrieval time.

## Evaluation and lock

- Write fresh files under `artifacts/cache/capsule_paths/<run>/` only. Never call a build-on-miss loader or overwrite frozen inputs. Suggested driver stages are `--stage dev`, `--stage freeze`, and `--stage test --lock <file>`. Require a complete 300-ID DEV matrix, no duplicates, all methods on the same IDs and no test reads during selection. Hash the code, ordered IDs, build, KB, plan cache, token costs, configuration and decision rule. Save the winner and DEV metrics before opening test answers. Fail closed on mismatches.
- For each DEV cell use warm, single-process execution. Run three measured passes in rotating cell order with identical query order, no memoized answers or pools. Require identical delivered evidence and predictions across repeats. Use the median of the three pass-level p50s and p95s of per-query retrieval plus reader time for selection. Report retrieval and reader separately too. Record F1, EM, strict F1, recall, actual tokens, candidate and delivered fact counts, admitted capsules, per-step widths, work counters, trips, fallback reasons and provenance. Compute expensive audit unions outside the timer only if unused by routing, consistently with the control. Keep scoring outside. Report offline preparation separately.
- **Predeclared DEV acceptance**. Require three-hop F1 ≥ .6500, overall F1 and EM at least C, and one- and two-hop F1 each within .005 of C or better. Require zero budget, provenance, determinism or hard-trip violations and zero reader overflows. Require total p50 ≤ 1.5 × C and total p95 ≤ min(2 × C, 150 ms) in the same run. These are proposed engineering thresholds. Treat .7000 as the stretch goal. If both pass and B improves three-hop F1 by at least .0100 over P, select B. Otherwise prefer P when it passes. Select B alone if only B passes. If neither passes retain C and report the DEV shortfall without a new test sweep.
- For one locked winner, score the historically seen 300-question test **regression panel** once with a paired C rerun. Match `artifacts/cache/hop_depth_indexed/protocol.json` IDs, sample hash, KB, 32k ceiling, test plan hash, edge order and entity normalization. Verify control F1 against .82553066 / .80051610 / .56857068 and .73153915 overall within 1e-6. Use the existing complete indexed Microsoft summaries only. Report per-hop and aggregate metrics, paired deltas versus C and preferably paired 95% bootstrap intervals resampling question IDs within hops. State if the test target or short-hop preservation fails. Do not reselect on test.
- Label Microsoft rows as **indexed BFS extensions of GraphRAG 3.3.0 LocalSearchMixedContext**. There is no native hop switch. Keep all three fixed depths, without choosing a depth per gold hop. Do not combine incomplete stock or unindexed diagnostics, older sample results or their slow cases with the matched matrix. All methods use exact IDs, cached LAYA cap-24 and the shared reader. No answer LLM or planner inference is timed. The existing matched control total p50/p95 is 25.63/44.75 ms and indexed BFS h3 is 93.67/655.99 ms. These are historical references. Compare speed changes to the paired control on the current machine.

## Tests for the implementation

Add `tests/test_capsule_paths.py` and keep `tests/test_hop_depth_study.py` green in its GraphRAG environment. Cover the following cases.

1. Two overlapping capsules jointly complete a path while neither whole capsule fits. Charge shared facts once and the header once. Check equality at the budget, one token below, a skipped expensive path followed by a cheaper feasible addition, and no dangling prefixes.
2. A nonempty second step lacks another valid branch. Only B can acquire its missing edge through a capsule containing the reached node. Include duplicate admissions, a wrong-direction decoy, an unadmitted capsule, and an edge present only in the KB. Forbid access to global adjacency in the retriever. Verify each credited edge belongs to its named admitted capsule.
3. Repeated relations, reverse traversal, cycles, no edge reuse, two independent witnesses and seed exclusion. Preserve C on null, one-step, dead-path and no-fit cases. Ensure the reader cannot see rejected evidence.
4. Enforce each limit on synthetic hubs, check rank-round fairness and deterministic tie order under shuffled inputs and different hash seeds. Ensure no intermediate answer escapes on a trip. Validate candidate count separately from selected facts.
5. Mutate annotations, answers, ID text and reporting hop while holding the resolved seed and prediction fixed. Retrieval must be identical. Reject missing or duplicate IDs, stale fingerprints, test without a valid lock and token overflow. Verify DEV C parity and repeated-run evidence hashes before selection.

Reference SHA-256 values for this audit are `cd9dc13e83754e58fad2e5197df831e89d4debeb573676c653a3640be36ced7c` for DEV cap-24, `86481a760d8a73ebec9ce50a981b3496a61b6e56ebf5b57d9d6e7f4a6a953502` for the deep-h5 pickle and `8739230e1e3382a32a5309b6bbb12c4b49eb0a926b2136c73f5c013d5684d000` for fact costs.

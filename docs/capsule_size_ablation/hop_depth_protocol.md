# Matched hop-depth comparison (December 17, 2026)

The old paper's Microsoft row and the latest capsule campaign use different
question samples. Their historical scores must not be subtracted to measure a
new gain. This study uses the current frozen 300 MetaQA test questions (100 per
question hop) and the same cached cap-24 LAYA predictions for every retriever.
The sample, KB, planner, and package fingerprints are saved with the results.

## What the Microsoft rows mean

- Optional `ms_stock` diagnostic: installed Microsoft GraphRAG 3.3.0 `LocalSearchMixedContext`, native
  Nomic embedding / LanceDB entity matching and context assembly. No final
  answer LLM. It has no native maximum-hop setting. An incomplete diagnostic
  is saved separately and does not enter the complete matched table.
- `ms_bfs_h1`, `ms_bfs_h2`, `ms_bfs_h3`: explicit experimental extensions. Link
  the bracketed entity through the same normalized KB ID as capsules. Expand
  undirected entity layers to distance h-1, then use Microsoft's incident
  relationships and sources to provide candidates up to h edges away.
  Breadth order is deterministic; no relation, answer, gold path, or question
  hop filters the expansion.
- Expanded rows use indexed source lookup and an equivalent indexed
  implementation of Microsoft's relationship ranking. Mutual-neighbor counts,
  stable ties, ranks, relationship caps, source order, and token packing are
  preserved. Official table/context serialization is reused. These timings
  must be labelled as indexed extensions, never unmodified native hop modes.

Temporary `links` attributes left on upstream relationship objects are reset
to their initial index state before each query, preventing previous queries
from changing subsequent table columns and token packing. Package files are
not edited.

An initial uncapped execution without indexed relationship ranking is retained
in `artifacts/cache/hop_depth_study`. It includes individual 83- and 134-second
queries and was interrupted. It is an incomplete timing diagnostic, not an
accuracy comparison. Do not mix those records with the complete indexed runs.
The first indexed run is in `artifacts/cache/hop_depth_indexed`. Final timings
are in `artifacts/cache/hop_depth_final`: candidate-count audit unions were
moved outside the timer for both retrievers, and all 900 Microsoft contexts
and delivered fact sets matched the first indexed run byte for byte.

The indexed policy passed eight unit checks and 18 real-KB comparisons against
Microsoft's public context builder, including token truncation. Those parity
records are preserved with the first indexed run. Final timings supersede
the first timing snapshot; use the final matrix consistently.

## Common budgets, scoring, and timing

Every method has a 32,000-token ceiling. Microsoft retains 50% sources, 10%
community reports, and 40% local tables; capsule packing counts the same
tokenizer's fact-row costs and never splits capsules. Candidate breadth has
no entity cap in the Microsoft extension. The capsule control uses the frozen
`deep_h5_900_3200b30` build, exact-seed top-32 routing, and lexbeam reader.

All delivered explicit facts are scored with the same per-query LAYA plan
and lexbeam reader. Strict execution with the frozen plan is also recorded.
Answer-set F1 and exact match are averaged per question; these are shared
reader scores, not Microsoft native generated-answer accuracy. Community
report prose is not converted into supporting edges by the scorer.

Report retrieval and reader time separately and their per-query sum. Planner
inference, model/index loading, and offline index construction are excluded
from every method. Stock query embeddings are included in stock retrieval;
the exact-seed extension and capsules both start from the supplied entity.
Thus the exact-seed rows provide the comparison that controls entity linking.
Never label these figures full end-to-end LLM latency.

For each search limit, aggregate all three question types separately. A
question's gold hop category is used only for reporting. Save candidate fact
growth, expanded entities, delivered facts, actual token counts, p50/p95,
overflow flags, and every scored query ID. Reject incomplete matrices and
duplicate query/method records.

## Improvement selection

After the Microsoft runs finish, GPT-6.3 Astra at high reasoning effort will
review the complete comparison and diagnose capsule misses on development
data. A separate GPT-6.1 Sol agent will implement and test the selected ideas.
Choose configurations using development data and freeze the choice before
the final test comparison. The existing test panel has already been used in
historical work, so a new result on it is a regression-panel result, not an
untouched holdout claim. Do not use test answers to choose paths or settings.

Keep capsule routing and evidence budgets explicit. An improvement that walks
the unrestricted KB or silently increases the token allowance is a separate
ablation, not an improvement under the common budget. Test deterministic
traversal, bounded work, and evidence provenance as appropriate.

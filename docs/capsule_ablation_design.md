# Capsule-generation ablation: design decisions

Declared before inspecting ablation scores on 2026-12-06.

## Question

Which capsule-generation choices preserve useful multi-hop evidence at a bounded retrieval cost when LAYA is fixed? This study compares capsule configurations with each other; neither a baseline RAG system nor unrestricted full-graph retrieval is a study arm.

## Chosen approaches

1. Current bounded connected region growth is the reference configuration.
2. Louvain partitions test whether modularity-based communities improve locality. Resolutions 0.5, 1 and 2 vary community scale. Communities are converted to bounded connected regions before the common builder and repair stages.
3. Seeded asynchronous label propagation supplies an alternative community algorithm without a modularity objective. Louvain and label propagation use a declared undirected projection for partitioning only; original directed typed facts remain the retrieval graph.
4. Coverage/connector and degree anchors test where expansion starts. The anchor-only comparison must hold centrality used elsewhere fixed.
5. Hop radius, node/edge budgets, boundary allowance and relation-balanced neighbor expansion test capsule contents. Boundary allowance is a fraction of the maximum node budget; it is not pairwise capsule overlap.
6. Selected Louvain-plus-anchor/radius combinations test interactions without an exhaustive cross product.

NetworkX primary references: [Louvain](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.community.louvain.louvain_communities.html), [community algorithms](https://networkx.org/documentation/stable/reference/algorithms/community.html).

## Controls and selection

The primary controlled diagnostic uses the full native MetaQA KB and the selected BF16 LAYA relationship-path model. The question-only plan is cached once per question and shared across every generation variant. The cache must be bound to checkpoint, source and question fingerprints. Gold answers and path labels are scoring inputs only. Explicit none/abstention handling is fixed across variants.

All query traversal stays in the union of selected capsule edges; no boundary fact can bypass that restriction. Existing R-GCN exports are disabled because their membership no longer matches newly built capsules. Routing is fixed across variants and its exact implementation must be disclosed; a seed-only diagnostic is not an end-to-end semantic-routing or generated-answer benchmark.

Development questions screen the focused matrix. Selection is locked before scoring fresh test questions. Pairing is by question, with construction seeds repeated separately: repeated seed observations are not extra independent questions. Report paired question bootstrap intervals and construction-seed variability separately. A test winner cannot be used to start another tuning round in this study.

Fixed top-k and matched selected-edge-budget results are both required. The latter exposes improvements bought only with larger search scope. Report EM/F1, complete supporting-path retention, capsule/edge coverage, construction time, membership duplication/storage proxy, selected edges, edge work and query latency. Cached planner inference and LLM generation must not be hidden inside claimed end-to-end speedups.

Native symbolic answers and any optional document evidence-retrieval extension are separate result families. A MetaQA result cannot establish natural document-QA gains. No retraining, integer quantization, paid service, or generic system-wide ablation is required.

The executable workflow's frozen protocol records the final matrix, sample IDs, exact budgets, seed list, artifact hashes and selection rule. The results report records deviations and limits.

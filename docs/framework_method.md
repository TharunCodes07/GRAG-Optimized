# How the planner-free capsule GraphRAG framework works

This document describes the frozen `capsule_balanced` framework evaluated in `reports/framework_v8`. The paired accuracy, latency and compute results are in `framework_final_report.md`. Older v7 results describe a different configuration and must not be combined with this study.

## Objective and claim boundary

The objective is to reduce query latency and query work while retaining at least 80% of the corrected baseline's accuracy. Relative retention means optimized score divided by baseline score. If baseline exact match is 50%, the threshold is 40% exact match, not 80% absolute accuracy. A zero baseline score cannot establish meaningful retention.

The comparator is this repository's dense-plus-graph GraphRAG pipeline. It is not a validated reproduction of published GRAG or Microsoft's community-summary GraphRAG implementation. The study can establish results against the repository comparator on the sampled corpora; it cannot establish a speedup over every system called GraphRAG.

## A small example before the details

Imagine the question: "Who directed movies starring Actor A?" The graph might contain Actor A -> Movie B -> Director C. Each arrow is one stored fact, called a hop, so this is a two-hop question. Multi-hop means two or more hops; it does not mean more than three.

A capsule is a small bundle of connected facts prepared before questions arrive. A seed is the entity named in the question, an anchor is a capsule's center, a hub is an entity with many links, and a portal keeps a fact that crosses capsule boundaries. Semantic matching compares meaning, so "films featuring" can be related to "movies starring" without identical wording.

The planner tries to predict the needed step sequence. R-GCN learns patterns in graph relationships that can help rank neighborhoods. Neither is required by the primary profile. A budget is simply an upper limit on how much the system searches or how much evidence it sends to the answer model. Context means that evidence text; it is not the conversation history in this benchmark.

## Inputs and generic behavior

The framework accepts either a native graph or documents. That is an input-schema distinction, not a dataset-name switch. One retrieval configuration is shared across all evaluated corpora. The primary path does not receive the gold hop count, question type, answers, supporting facts, or a trained relation planner. Use `general_framework_config()` or `scripts/benchmark_framework.py` for this path; older dataset-preset CLIs and the UI retain their legacy optional configurations and are not automatically changed by this benchmark. Dataset labels are used only for loading, sampling and scoring. The caller declares whether the answer is a set or a single/automatic answer; that changes answer formatting, not retrieval budgets.

A native graph already contains typed facts. For MetaQA, the baseline also embeds textual copies of all KB triples; the framework searches the native graph and does not store those redundant dense fact vectors. This is a practical optimization for that input schema, and part of its large savings there. It should not be mistaken for eliminating document embeddings in general.

For documents, both systems split the same text into 850-character chunks with 100-character overlap and use the same simple English entity extractor. Capitalized phrases and bracketed entities become nodes; nearby entities get co-occurrence links. The optimized graph also contains chunk nodes and links to their entities and neighboring chunks. These co-occurrence links are not typed semantic facts. Document answering therefore retrieves original source text, with document graph path enumeration disabled.

## Offline work: prepare small graph neighborhoods

1. Construct or ingest the graph and preserve source provenance. Compute document embeddings when documents are the retrieval input.
2. Identify high-degree hubs, partition the graph with bounded connected growth, and estimate connector importance using sampled shortest-path betweenness. This is a custom partitioner, not Leiden or PageRank.
3. Choose anchors and grow connected capsules around them. A capsule contains actual graph nodes and facts. It is a reusable neighborhood, not a generated answer and not an LLM summary.
4. Repair each capsule around an anchor-rooted spanning tree before adding budgeted internal edges. Recompute memberships, statistics and summaries together. Add coverage capsules for uncovered nodes.
5. Build a supergraph between capsule owners. Retain omitted original facts as portal-edge references, so partition boundaries do not silently delete facts from the stored graph.
6. Embed human-readable capsule descriptions and distinct relation labels with `nomic-embed-text`. Descriptions include names, relation words and short text previews; IDs are not treated as meaningful language. These descriptions guide routing and are not rendered as factual evidence.

The evaluated MetaQA graph has 40,124 nodes and 134,741 facts. Its build produces 8,102 capsules. All nodes are represented. Capsules alone cover 82.90% of unique facts, while capsules plus portal references cover 100%. Storage coverage does not guarantee that a bounded query will find every answer.

## Query work: select evidence, then use a common generator

```text
question
  -> extract and link entities; embed the question
  -> select capsules using semantic similarity and graph signals
  -> native graph: bounded capsule merge, portal neighborhood and path search
     documents: capsule source candidates plus ordinary dense retrieval
  -> rank original facts/source chunks and enforce the evidence budget
  -> the same Qwen2 generator and answer parser used for the baseline
```

For exact linked native entities, an inverted node-to-capsule index reserves seed-containing capsules and follows nearby supergraph links. Query-to-capsule semantic similarity affects priorities. For other queries, first-stage semantic candidates are reranked using entity overlap, seed coverage, source presence and supergraph proximity. Available signals are fused additively and their weights renormalized when an optional signal is absent.

Native graph path search merges selected capsules, adds a bounded one-hop neighborhood around seeds, ranks relations using both word overlap and query/relation-label similarity, and searches paths up to three edges. Candidate and final-path capacity are balanced across seeds and depths. The primary path does not switch depth based on a benchmark's hop label. Full-graph direct seed search is disabled in the primary configuration and measured separately.

Document retrieval combines capsule source candidates with 24 dense candidates. It reranks their union with the same lexical, entity and semantic evidence ranker used by the baseline. The dense score is the actual query/chunk cosine, not the capsule routing score. Title and publication hostname are included in shared reranking and readable source labels. Up to eight snippets enter the 6,000-character context. Original source text is evidence; generated previews are not.

All final primary answers come from the same local `qwen2:1.5b` model as the baseline, with the same prompt contract, temperature 0, seed 42, 8,192-token model context and 512-token output limit. A symbolic planner answer is a different protocol and is not substituted into this matched comparison.

## The frozen settings in plain language

| Setting | Value | What it controls and why it is bounded |
|---|---:|---|
| Chunk size / overlap | 850 / 100 characters | Split articles while retaining some sentence-boundary context. |
| Region size | 1,000 nodes | Keep offline partition neighborhoods manageable. |
| Capsule size | 250 nodes / 900 edges | Bound each reusable local graph. |
| Capsule growth depth | 2 edges | Offline neighborhood radius; distinct from query reasoning depth. |
| Anchors / capsules per region | 5 / 5 | Limit ordinary region construction; extra coverage capsules may still be added. |
| Hubs | 95th-percentile degree, fan-out 20 | Prevent very common nodes from consuming a capsule. Hubs are throttled, not deleted. |
| Boundary allowance | 15% of maximum nodes | Reserve room for connectors across region boundaries. |
| Betweenness samples / seed | 16 / 42 | Deterministic, approximate offline connector scoring. |
| First-stage / selected capsules | 100 / 8 | Broad candidate screening followed by a small routed set. Exact native seed routing uses its inverted index instead. |
| Merged capsule graph | 1,200 nodes | Bound copied capsule nodes before extra seed expansion. |
| Seed neighborhood | 1 edge, 600 total node budget | Recover some boundary facts with bounded extra work. It can add nodes beyond the capsule merge budget. |
| Path candidates / depth | 200 / 3 edges | Limit online search work, with one shared depth cap for all corpora. |
| Final graph paths | 12 | Bound how much graph evidence reaches the generator. |
| Neighbor budget | 100 | Limit per-node path-search branching. |
| Direct full-graph seed search | Off | Preserve capsule attribution in the primary method. |
| Dense source candidates | 24 | Preserve a semantic source fallback for documents. |
| Sources / sources per capsule | 8 / 3 | Bound final source count and capsule domination. |
| Context | 6,000 characters | Reduce generator input; selected on development data. Baseline uses 12,000. |
| Source fusion | Shared hybrid reranker | Rank the candidate union in a common score space. Legacy rank fusion is an ablation. |
| Capsule/relation semantics | On | Use embeddings for capsule relevance and relation matching. |
| Learned planner / R-GCN | Off / off | Require no dataset-specific trained artifact in the primary framework. |

Routing weights are relative contributions, not probabilities. The general capsule route starts with semantic 0.45, entity 0.20, seed 0.20, structure 0.10, proximity 0.10 and source 0.05; unavailable structure is removed and remaining weights are renormalized. The exact-entity route uses its own seed/proximity weighting and lower semantic contribution (0.15), since the entity is already pinned down. Relation similarity has weight 1.0 in path ranking. Extra dense weighting inside the earlier capsule-snippet selector is 0.0; the final hybrid source reranker still uses true dense similarity.

These numbers are bounded engineering choices, not claimed universal optima. Four shared profiles were screened on 12 development questions per evaluation group: 3,000-character capsule context, 6,000-character capsule context, a 3,000-character direct-graph option, and a 10,000-character/64-dense-candidate option. Selection favored the number of groups meeting the quality and cost objectives, then quality and mean cost ratios. The selected profile was frozen before fresh final questions were answered. No claim is made that this small search exhausts the accuracy/latency frontier.

## What the optional components mean

The relation planner predicts a sequence of typed relations and directions from question text. Its existing artifact was trained using MetaQA relation-pattern labels. It can turn a vague graph search into a precise KB operation and enumerate many valid endpoints. It is useful within that ontology, but its success does not establish general document reasoning. The primary framework does not load it; a dedicated ablation measures its effect with the common generator. Endpoint-only symbolic scores are labeled as a separate diagnostic.

R-GCN is a relation-aware graph neural encoder trained offline. At query time its saved capsule vectors can rerank capsules by structural similarity to a seed/reference capsule centroid; no query-to-structure projector is required. The corrected MetaQA artifact is fingerprint-bound to this exact capsule build. The primary path does not load it. The R-GCN ablation measures it on MetaQA only; no claim is made for untrained document corpora.

The semantics-off ablation disables capsule and relation-label semantic signals. On documents, dense source retrieval remains on, so it is not an ablation of every use of embeddings. The native version can skip the query embedding. Dense-only document retrieval removes capsule candidates but retains the shared dense source ranker, evidence budget and generator. The equal-budget baseline changes only the baseline's context cap to 6,000 characters.

## Where savings can and cannot come from

Precomputing graph features, relation adjacency and capsule vectors moves work offline. Bounded online graph search and shorter evidence reduce query work. Native-graph input also avoids dense scanning of textual copies of facts. A shorter, cleaner context can reduce both LLM prompt processing and unnecessary output, so total query speedup can be much larger than retrieval speedup.

This implementation uses exact matrix scans, not an approximate-nearest-neighbor index. Document queries still scan all chunk vectors and also score capsule vectors. Capsule routing can therefore add vector arithmetic on document corpora. Lower measured latency or host CPU is not proof of fewer GPU floating-point operations. The report separates retrieval time, generation time, host CPU core-seconds, model service time, tokens and a limited vector-scoring MAC estimate.

Both indexes coexist in the paired benchmark driver. A single-system deployment can have different RAM headroom, and the analysis reports low-memory flags rather than treating these laptop timings as stable deployment measurements.

Offline capsule construction and embedding have a cost. Cached index preparation times are reported separately; they are not complete cold-build cost, total process memory, energy use, or an amortized break-even calculation. No answer/query cache is used in the measured study. Corpus embedding caches are content-addressed and reused only offline.

## Remaining generalization limits

The graph partitioning and retrieval budgets are generic, but the extractor is a simple English heuristic. Entity aliases, lowercase names, semantic relation directions and comparison/time questions remain weaknesses. MetaQA's marked entities and clean typed graph give much stronger inputs than arbitrary documents. The 2Wiki experiment uses a fixed pool of articles from 200 validation context rows, not all Wikipedia. Small-model generation and output truncation can dominate observed QA quality. The matched report records these effects and does not treat high relative retention against a weak baseline as high absolute accuracy.

## Implementation and reproducibility

- Shared profile: `src/optimized_grag/profiles.py`.
- Offline construction: `src/optimized_grag/graph_construction/` and `partitioning/`.
- Capsule routing, path search and evidence rendering: `src/optimized_grag/retrieval/`.
- Common source ranker and baseline: `src/g_rag/ranking.py` and `pipeline.py`.
- Scoring and process CPU accounting: `src/evaluation/core.py` and `framework_metrics.py`.
- Sequential experiment: `scripts/benchmark_framework.py`.
- Fresh-sample audit: `scripts/audit_framework_sampling.py`.
- Paired analysis: `scripts/analyze_framework.py`.

All authorized work is in the separate `fix/semantic-pathway` worktree. The original checkout is unchanged. Full configurations, model digests, source fingerprints, question IDs, raw contexts, answers, per-query timings and scored rows are retained under `reports/framework_v8/`.
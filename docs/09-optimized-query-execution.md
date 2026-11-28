# 9. Optimized Query Execution

`OptimizedGraphRAG.retrieve()` turns one question into selected capsules,
evidence paths, ranked source snippets, and bounded context.

## 9.1 Preconditions created by indexing

Before queries:

1. native/extracted nodes and edges exist in both `LocalGraph` and graph store;
2. source chunks may be embedded in the vector store;
3. capsules and supergraph are built;
4. trained artifacts are bound if compatible;
5. `CapsuleIndex` is built;
6. path-search lexical node/relation caches are precomputed;
7. garbage collection is run so a later generation-2 collection is less likely
   to cause a latency spike.

For document graphs, `retrieve` queries the `vector_store` twice: a dense
top-k search whose chunks are fused with capsule snippets by reciprocal rank,
and, when `snippet_dense_weight > 0` (off by default; double-counting dense
evidence lowered supporting recall), `score_ids` for a dense score per capsule
source chunk. Native KB queries do not touch the vector store.

## 9.2 Query preparation

The unchanged question is embedded (`search_query:` prefix) whenever
`semantic_routing` is on, which is the default for native KBs as well.

The question is also wrapped in:

```python
Chunk(id="query", document_id="query", text=question, index=0)
```

The extractor returns entity nodes. `query_entities` uses each readable `name`
or ID. An entity becomes a seed only when its normalized ID exists in
`local_graph.nodes`.

Query terms are every `[A-Za-z0-9_]+` match, lower-cased, including stopwords.
The path search later uses these terms directly.

## 9.3 Routing fork

```text
if exact_seed_capsule_routing and seed_node_ids:
    exact seed inverted-index route
else:
    learned/semantic fallback router
```

An extraction can produce names yet no seeds because normalization does not
match a graph ID. That uses fallback.

## 9.4 Exact seed route

The capsule index has:

```text
node ID -> capsule positions containing it
region ID -> capsule positions
capsule ID -> position
capsule supergraph adjacency
capsule summary embedding matrix (semantic pathway)
```

### Signals

With `semantic_routing=True` (default) the question is embedded even for the
native KB, and each capsule gets a semantic score: query/summary cosine,
rescaled per query against the median (below-median capsules -> 0, best
capsule -> 1). Raw nomic cosines sit in a narrow 0.4-0.7 band, so without
rescaling they could not compete with [0, 1] symbolic signals.

Priority of a capsule (weights from the config, renormalised over the signals
that are available):

```text
w_semantic * semantic
+ w_seed * (matched seeds / unique seeds)
+ w_proximity * (supergraph link weight / strongest link of the parent)
+ w_source * source breadth
+ w_structural * R-GCN similarity to the seed capsules (only when bound)
```

### Step A: reserve coverage

Seed-containing capsules sort by priority, then smaller size, then ID. For each
unique seed in input order the best unused capsule containing it is selected.

### Step B: best-first fill

Remaining seed capsules and the supergraph neighbours of every selected capsule
share one heap ordered by priority. Popping a capsule pushes its neighbours.
Seed capsules are therefore no longer appended wholesale before any neighbour:
a hub seed in hundreds of capsules only contributes the semantically relevant
ones.

### Step C: disconnected fallbacks

If still short: fill from the regions of selected capsules, then globally;
both orders use semantic similarity when available (stable build order
otherwise).

## 9.5 Fallback first-stage capsule search

Used for document graphs and for native queries without linked seeds.

- Query tokens: normalized query tokens plus extracted entity names, minus
  stopwords (entity tokens of capsules are stopword-filtered too, and chunk
  names are ignored).
- Semantic score: as in 9.4 (or the trained projection when a matching
  projector is bound).
- Entity score: matched query tokens / query tokens.
- Seed score: matched seeds / unique seeds (separate signal; it no longer
  overrides the entity score).

```text
first_stage = w_semantic*semantic + w_entity*entity + w_seed*seed + w_source*source
```

The pool is the top-`limit` by this score plus, per seed, its best capsules
(bounded). Ranking is by score; seed count is *not* a primary sort key.
Only the first `max_reserved_seed_capsules` (default 3) seeds get a reserved
capsule, so noisy capitalised-word seeds cannot crowd out relevant capsules.

## 9.6 Second-stage rerank

`CapsuleRouter` adds proximity (supergraph weight to the provisional top-k
over the capsule's total link weight) and, when a trained R-GCN export is bound
to this exact capsule build, structural similarity: cosine between the
candidate's R-GCN vector and the centroid of the top first-stage capsules. The
legacy query->structure projector is used only if one is bound. When neither
compatible R-GCN vectors nor a query projector are available, the structural
weight is dropped and the others renormalised.

```text
final = w_semantic*semantic + w_entity*entity + w_seed*seed
        + w_structural*structural + w_proximity*proximity + w_source*source
```

Defaults: semantic 0.45, entity 0.20, seed 0.20, structural 0.10, proximity
0.10, source 0.05 (`OptimizedGraphRAGConfig.capsule_*_weight`). Sorting is by
final score then ID; seed reservation is applied again with the same cap.

## 9.6b Semantic relation scoring in path search

Every distinct relation label is embedded once per index build ("relation:
starred actors"). Per query, query/relation cosine is min-max rescaled over
relations and multiplied by `relation_semantic_weight` (default 1.0). It is
added to the lexical relation-word matches before dividing by query length,
so the best-matching relation counts like one matching query word. This lets
"who acted in [X]" prefer `starred_actors` and "who wrote" prefer
`written_by` without a synonym table. The same relevance decides which
neighbours survive the hub fan-out bound.

## 9.7 Trained versus fallback capsule vectors

During `CapsuleIndex.build`:

- every capsule receives a structural vector;
- if trained space is enabled, routing vectors come from artifacts and capsule
  summaries are not re-embedded;
- semantic target routing -> `trained_semantic_projection`;
- structural target routing -> `trained_structural`;
- otherwise embed capsule summaries -> `semantic_text`.

The index resets all maps/matrices each build.

## 9.8 Path-search mode fork

Exact seeds that exist in the supplied seed graph:

```text
if direct_seed_path_search and seed_graph exists and exact seeds:
    graph = full LocalGraph
    seeds = exact seeds
    mode = direct_exact_seed
else:
    graph = merge selected capsules
    mode = capsule_merge_fallback
```

Direct search sounds less “optimized,” but exact IDs make it cheaper and more
complete than copying capsule subgraphs. Capsules still route source snippets.

If using fallback and a seed graph exists, bounded seed neighborhoods are
injected into the merged graph.

## 9.9 Capsule merge

Capsules are processed in selected order:

- add unseen nodes until `max_merged_nodes`;
- add an edge only when both endpoints are already in the seen-node set;
- build a new `LocalGraph`.

Edges encountered before their later endpoint is added are not revisited. Thus
selected capsule order can affect merged edges.

## 9.10 Seed-neighborhood injection

Skip when no seeds or expansion depth <= 0.

Divide `max_seed_expansion_nodes` across unique seeds. Each seed:

- missing from source graph -> skip;
- add the seed;
- relation/query-rank neighbors;
- BFS until depth or per-seed node budget;
- add node and edge;
- enqueue newly seen nodes.

The node budget counts newly discovered nodes, but an edge to an already seen
node can still be added.

## 9.11 Seed fallback hierarchy

After graph choice:

1. retain seed IDs present in selected graph;
2. if none, use capsule anchors present in graph;
3. if none, use first three graph node IDs;
4. order-deduplicate;
5. if seed count exceeds candidate path budget, truncate seeds.

Empty graph returns no paths before these fallbacks.

## 9.12 Candidate budget fairness

`max_candidate_paths` is divided across seeds:

```text
base, remainder = divmod(total budget, seed count)
first remainder seeds receive one extra
```

Each seed’s budget is then divided across path depths in the same way.

This prevents the first/high-degree seed from consuming every path slot.

## 9.13 Relation-aware bounded walk

At each depth:

1. expand retained frontier paths;
2. skip next node already in the node path (no cycles);
3. deduplicate by exact edge-ID sequence;
4. accumulate node/query overlap;
5. accumulate relation/query overlap;
6. score;
7. sort by score descending and edge signature;
8. retain a beam;
9. emit only the depth budget as evidence paths.

Score:

```text
0.35*cumulative node overlap
+ 0.50*cumulative relation overlap
+ 0.15*min(1, depth/max_path_length)
```

The positive depth term slightly rewards reaching allowed depth. It does not
prove a longer path is correct.

Beam width:

```text
max(depth_budget, min(seed max_paths, 256))
```

So the search retains alternatives beyond emitted paths but remains bounded.

## 9.14 Relation stemming and fan-out control

Tiny stemmer removes, in order, `ing`, `ors`, `ers`, `ed`, `es`, or `s` only
when at least four characters remain.

Examples can be imperfect; this is not a linguistic stemmer.

At a node with more neighbors than `max_seed_neighbors`:

- scan deterministic neighbor order;
- keep relation-overlap matches up to cap;
- also collect nonmatching fillers up to cap;
- fill unused relation-match capacity with fillers.

Then:

- direct exact-seed mode sorts by relation overlap and stable IDs only;
- fallback mode additionally uses neighbor node overlap.

Hard capping occurs before expensive node-overlap scoring.

## 9.15 Final path selection

All paths sort by score. Selection:

1. reserve one unique path per seed;
2. allocate final slots across every depth;
3. fill each depth quota with unique edge signatures;
4. fill any remaining slots from global order.

Again, runtime does not know the gold hop count.

## 9.16 Source snippet ranking

Only capsule nodes with a truthy `text` property become snippets.

For each:

```text
lexical = cosine overlap of non-stopword token sets
candidate_score = clamp((capsule score + 1)/2, 0, 1)
path_bonus = 1 if this text-bearing node is on a selected path
score = 0.65*lexical + 0.20*candidate_score + 0.15*path_bonus
```

Snippet ID is `source_chunk_id` or node ID. Duplicates keep the larger
`(score, capsule_id)` tuple. Sort by score descending, snippet ID, capsule ID.

Selection enforces:

- `snippets_per_capsule`;
- total `max_source_snippets`.

## 9.17 Final context order and truncation

1. ranked graph evidence paths;
2. query-ranked source evidence;
3. selected capsule overview.

The builder appends a whole block only if it fits. It does not partially slice
a block. A snippet is included in returned `source_snippets` only if its block
was actually rendered.

Therefore evaluation units reflect rendered source evidence, while path units
are extracted separately from the returned paths.

## 9.18 End-to-end MetaQA example

Question:

```text
which person directed the movies starred by [John Krasinski]
```

1. embedding: 768 numeric values;
2. extractor reads bracketed `John Krasinski`;
3. ID `john_krasinski` exists -> exact seed;
4. exact inverted index chooses compact seed capsule(s);
5. direct path search starts from full local graph;
6. query terms stem `directed` toward `direct`;
7. `STARRED_ACTORS` and `DIRECTED_BY` relation terms receive overlap signals
   according to the simple stem/token behavior;
8. depth-1/2/3 budgets preserve alternatives;
9. candidate two-edge paths can reach movies and directors;
10. final context renders top paths and relevant source facts;
11. optional LLM phrases one or multiple director names.

No test answer list or question-type label is passed into these steps.


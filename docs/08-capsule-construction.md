# 8. Capsule Construction

Capsules are generated offline when an optimized index is built or rebuilt.
They are not generated from each query.

## 8.1 Input and output

Input: one `LocalGraph` plus `OptimizedGraphRAGConfig`.

Output:

```text
CapsuleBuildResult
|- HubProfile
|- list[Region]
|- list[GraphCapsule]
|- CapsuleSupergraph
`- build metadata
```

## 8.2 Graph primitives

Connected components are found by deterministic BFS over sorted node IDs.
Components are sorted largest first, then by minimum ID.

Density:

```text
if node_count <= 1: 0
else: edge_count / (node_count * (node_count - 1))
```

This denominator is directed-graph style. A simple undirected graph with one
stored edge per pair cannot reach 1.0 under it.

Percentile uses linear interpolation. Empty list -> 0; `q<=0` -> minimum;
`q>=100` -> maximum.

## 8.3 Stage 1: hub detection

Degree is computed for every node.

```text
threshold = max(min_degree=3, configured percentile of degrees)
hub = degree >= threshold
```

The checked-in MetaQA build used threshold 17 and found 2,145 hubs.

Hubs are not deleted. They receive expansion/anchor penalties and neighbor
limits because one high-degree year/actor/movie node can explode search.

## 8.4 Stage 2: region partitioning

Each connected component starts as a root region. Regions at or below
`max_region_nodes` are accepted.

Oversized region:

1. initialize each node’s label to its own ID;
2. order nodes by descending degree, then ID;
3. for up to six rounds, adopt the most common neighbor label;
4. tie -> lexicographically smallest label;
5. stop early when no label changes;
6. group nodes by final label.

The split is accepted only if:

- more than one group exists; and
- largest group is at most 85% of the parent.

Otherwise balanced fallback:

```text
group_count = max(2, ceil(node_count / max_region_nodes))
degree-sorted nodes -> round-robin groups
```

Each child is recursively checked until bounded.

This is a deterministic Leiden/METIS-style approximation, not the Leiden or
METIS algorithm.

## 8.5 Stage 3: anchor selection

For each node in a region:

- if it is a hub and the region has more nodes than the anchor budget, skip it;
- compute degree;
- source/document signal is 1.0 for `source_document_id` or `document_id`, 0.5
  for only `source_chunk_id`, otherwise 0;
- count neighbors outside the region.

Score:

```text
0.55*degree + 0.25*document_signal + 0.20*external_neighbor_count
```

Sort descending by `(score, node_id)` and keep the configured number.

If every node was skipped (for example an all-hub region), fall back to
degree-based scoring for every node.

## 8.6 Stage 4: bounded ego capsule

For each allowed anchor:

1. reject missing anchor with `None`;
2. initialize node set with anchor;
3. BFS queue `(anchor, depth 0)`;
4. while queue exists and node bound not reached:
   - stop expanding this node at hop bound;
   - rank same-region neighbors;
   - if current node is a hub, keep only `max_hub_neighbors`;
   - add edge;
   - stop neighbor loop at node or edge budget;
   - enqueue newly discovered nodes with depth+1.

Neighbor score:

```text
hub_penalty *
(0.40*edge_frequency + 0.30*source_count + 0.30/max(neighbor_degree,1))

hub_penalty = 0.25 for hub neighbor, else 1.0
missing frequency/source_count -> 1.0
```

The tuple includes score, next ID, and edge ID, sorted reverse. IDs therefore
break equal scores deterministically in descending order here.

## 8.7 Stage 5: boundary overlap

Budget:

```text
max(1, int(current_node_count * max_overlap_ratio))
```

Candidates are same-region neighbors not already selected. Score is degree,
halved for hubs. A candidate seen from multiple selected nodes keeps its maximum
score. Sort by score descending then ID ascending.

Boundary nodes are added even if this makes total nodes exceed the builder’s
node bound. The validator trims afterward.

The builder then scans adjacency lists only for selected nodes and includes
internal edges. If edge count exceeds the bound, lexicographically smallest
edge IDs survive.

## 8.8 GraphCapsule derived fields

ID:

```text
capsule:{region.id}:{anchor_id}
```

On construction:

- empty `relation_types` -> derive from edges;
- empty `source_document_ids` -> collect `source_document_id` or `document_id`
  from edges and nodes;
- empty summary -> create summary.

Summary contains:

- capsule ID and anchor;
- up to 30 non-Chunk node names;
- up to 12 sorted relation types;
- up to four node text previews of 400 characters.

This is routing/search text, not an LLM-generated abstractive summary.

## 8.9 Stage 6: validation and repair

### Node trim

If node count exceeds maximum:

- order by descending degree, then ID;
- keep first maximum;
- if anchor was in original set, add it even if that exceeds the maximum by
  one. This is a subtle implementation detail.

### Edge cleanup

Keep only edges that still exist and have both endpoints in the node set. If
over edge maximum, keep sorted IDs up to the cap.

### Connectivity repair

Compute largest connected component and ratio against current node count. If a
largest component exists and ratio is below 0.85:

- replace node set with largest component;
- remove edges leaving that component.

The stored `connected_component_ratio` is computed before this replacement and
is not recomputed afterward.

### Hub-ratio repair

Compute stats. If hub share exceeds 0.20:

- collect non-hubs;
- if any exist, replace node set with all non-hubs plus anchor when present.

Current implementation builds the returned edge list from the edge set without
another endpoint cleanup after this hub-node removal. This can leave returned
edges whose endpoint was removed. It is a limitation and a good viva answer,
not something to conceal.

If no nodes remain at required checkpoints, return `None`.

## 8.10 Stage 7: deduplication

Capsules are deduplicated by exact sorted node membership. The first capsule
with a signature survives; later capsules with the same nodes are discarded
even if anchor/edge membership differs.

## 8.11 Stage 8: complete node coverage

If `ensure_node_coverage=True`:

1. union normal capsule node IDs;
2. for each region and each sorted uncovered node:
3. skip if a previous fallback capsule already covered it;
4. build a capsule using that node as anchor;
5. skip `None` build/repair;
6. mark metadata `coverage_fallback=True`;
7. append it and update coverage;
8. deduplicate again.

Afterward, coverage is checked unconditionally:

```text
uncovered = all graph nodes - covered nodes
if any: RuntimeError with count and first five IDs
```

Even when `ensure_node_coverage=False`, the final invariant still raises if
normal capsules do not cover every node. The flag disables repair, not the
invariant.

The checked-in MetaQA artifact reports 6,460 coverage capsules and 100% coverage
across 40,124 nodes.

## 8.12 Stage 9: capsule supergraph

Inverted maps:

```text
original node ID -> capsules containing it
source document ID -> capsules containing it
```

For every capsule pair sharing:

- a node: add 1.0;
- a source document: add 0.5.

Scores accumulate across multiple overlaps. Adjacency is symmetric. Capsules
with no overlap have no entry and may form disconnected supergraph components.

The inverted construction avoids comparing every possible capsule pair.

## 8.13 Stable identity and artifact compatibility

`capsule_fingerprint` hashes, in sorted order:

- capsule ID;
- every sorted member node ID with marker `N`;
- every sorted edge ID with marker `E`.

It does not hash summaries/stats directly. Those affect identity only if they
change IDs/membership/edge IDs.

The checked-in fingerprint is:

```text
4431de56fb5f7c3cf5b61c4c0acb28ad7862ff0247138f65ec12d4eba6631a40
```

## 8.14 Complete toy trace

Graph:

```text
MovieA -[DIRECTED_BY]-> PersonB -[BORN_IN]-> CityC
MovieA -[STARRED_ACTORS]-> ActorD
```

With one small region:

1. degrees: MovieA=2, PersonB=2, CityC=1, ActorD=1;
2. threshold is at least 3, so no hubs;
3. region is already bounded;
4. MovieA/PersonB likely score highest as anchors;
5. BFS from MovieA collects all four under a two-hop/node budget;
6. internal edges are recorded;
7. summary lists entities and relations;
8. validator confirms connectivity;
9. all nodes covered, so no fallback capsule;
10. a second overlapping capsule may connect via shared nodes in supergraph.

The real graph repeats the same logic at larger scale and strict budgets.


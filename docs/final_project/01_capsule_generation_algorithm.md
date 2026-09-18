# Capsule generation algorithm

**Implementation:** construction schema 6. **Scope:** offline capsule construction, shared by MetaQA, MultiHop-RAG, 2Wiki and other compatible graph inputs.

The method builds small, connected, overlapping graph capsules using sampled shortest-path betweenness, marginal neighborhood coverage, and bounded graph expansion. It does **not** use Leiden or PageRank. Betweenness is an actual graph-derived statistic, estimated from sampled source nodes; the overall construction is a custom heuristic, not an optimization algorithm with a proven optimality guarantee.

## 1. Input and output

**Input:** a directed, relation-labelled graph $G=(V,E)$, with stable node and edge IDs. Edges retain their original direction, relation type and source provenance. Parallel facts can have distinct edge IDs.

- Native knowledge graphs supply nodes and relations directly.
- Document datasets first produce chunk/entity nodes and links such as `MENTIONS`, `NEXT_CHUNK`, and `CO_OCCURS_WITH`. Full chunk text and source metadata remain attached to chunk nodes.
- Construction receives **no questions, gold answers, question types or supporting-fact labels**.

**Output:** a capsule collection $\mathcal C$, a capsule supergraph $S$, a canonical node-owner map, a portal-edge index $P$, and construction statistics.

A capsule is the tuple

$$
C_i=(a_i,R_i,V_i,E_i,B_i,\text{provenance}_i,\text{summary}_i),
$$

where $a_i$ is its anchor, $R_i$ its construction region, $V_i,E_i$ its retained nodes and edges, and $B_i=V_i\setminus R_i$ its outside-region nodes.

```mermaid
flowchart TD
    G[Native graph or document graph] --> H[Incident-edge degrees and hub threshold]
    G --> BC[Sampled shortest-path betweenness]
    G --> R[Bounded connected regions]
    H --> A[Connector and coverage anchor selection]
    BC --> A
    R --> A
    A --> X[Relation-balanced bounded expansion]
    X --> V[Connected repair and metadata rebuild]
    V --> D[Deduplicate identical capsules]
    D --> C[Add capsules for uncovered nodes]
    C --> P[Canonical owners and portal edges]
    P --> O[Capsules, supergraph, portal index and statistics]
```

## 2. Parameters and notation

These are the **generic configuration defaults**. The evaluated MetaQA and document presets use smaller capsule budgets; do not substitute these defaults when reproducing their recorded results.

| Symbol | Configuration | Generic default | Meaning |
|---|---|---:|---|
| $R_{max}$ | `max_region_nodes` | 1,000 | Maximum nodes in a region, including reused connectors |
| $N_{max}$ | `max_capsule_nodes` | 300 | Maximum nodes in a capsule |
| $E_{max}$ | `max_capsule_edges` | 1,000 | Maximum retained edge IDs in a capsule |
| $h$ | `max_hops` | 2 | Offline expansion depth |
| $A_{max}$ | `anchors_per_region` | 5 | Candidate anchors per region |
| $C_{max}$ | `max_capsules_per_region` | 5 | Normal-phase capsule limit per region |
| $k$ | `betweenness_samples` | 16 | Sampled source nodes for centrality |
| $s$ | `partition_seed` | 42 | Centrality sampling seed |
| $q$ | `hub_percentile` | 95 | Incident-edge degree percentile for hubs |
| $F$ | `max_hub_neighbors` | 20 | Maximum ranked neighbor-edge entries expanded at a hub |
| $\alpha$ | `max_overlap_ratio` | 0.15 | Outside-region allowance as a fraction of **maximum node capacity** |
| — | `ensure_node_coverage` | `True` | Add fallback capsules until every node is represented |

The MetaQA test preset uses $N_{max}=250,E_{max}=900$. The document retrieval presets use $R_{max}=700,N_{max}=180,E_{max}=650,A_{max}=C_{max}=4$.

Two degree definitions are intentionally distinct:

- $d_e(v)$: number of distinct incident **edge IDs**, used for hub detection and degree-based anchor selection. Parallel facts count separately; a self-loop ID counts once.
- $N(v)$: distinct adjacent nodes, excluding self, in the simple undirected projection. $d_s(v)=|N(v)|$ is used for region growth. Betweenness uses this projection too.

IDs provide stable tie-breaking. Graph direction and relation type are preserved in capsules even though connectivity and centrality use undirected adjacency.

## 3. Main algorithm

The following pseudocode describes the active construction path. Helper procedures are specified below.

```text
ALGORITHM 1: BUILD_CAPSULES(G, parameters)
Input:  valid graph G and positive node/edge/region budgets
Output: capsules C, capsule supergraph S, owners O, portal edge IDs P

1   d_e[v] <- number of distinct incident edge IDs, for every v in V
2   tau <- max(3, interpolated_percentile({d_e[v]}, q))
3   Hubs <- {v : d_e[v] >= tau}
4   if anchor_strategy = "degree": BC[v] <- 0 for every v
5   else: BC <- SAMPLED_BETWEENNESS(G, k, s)
6   Regions <- CONNECTED_REGIONS(G, R_max)
7   C <- empty list; Covered <- empty set

8   for R in Regions, in construction order:
9       if R is a subset of Covered: continue
10      Anchors <- SELECT_ANCHORS(G, R, BC, d_e, A_max)
11      for a in first C_max entries of Anchors:
12          if R is a subset of Covered: break
13          candidate <- EXPAND_CAPSULE(G, R, a, Covered, BC, Hubs)
14          capsule <- REPAIR_AND_DESCRIBE(G, candidate)
15          if capsule is valid:
16              append capsule to C
17              Covered <- Covered union capsule.nodes

18  C <- remove duplicate (sorted node IDs, sorted edge IDs) signatures
19  if ensure_node_coverage:
20      Covered <- union of node sets of C
21      for R in Regions:
22          Candidates <- nodes in R minus Covered, sorted by (-d_e[v], v.ID)
23          for a in Candidates:
24              if a in Covered: continue
25              capsule <- REPAIR_AND_DESCRIBE(
                    G, EXPAND_CAPSULE(G, R, a, Covered, BC, Hubs))
26              append valid capsule to C, marking it coverage_fallback
27              Covered <- Covered union capsule.nodes
28      C <- remove duplicate membership signatures again
29      assert union of node sets of C = V

30  (S, O, P) <- BUILD_PORTALS_AND_SUPERGRAPH(G, C)
31  return (C, S, O, P)
```

The fallback phase can exceed $C_{max}$ capsules per region. That parameter limits the normal anchor phase, **not the total number after coverage repair**. An isolated node receives a singleton capsule.

## 4. Sampled shortest-path betweenness

Let $T\subseteq V$ be up to $k$ distinct nodes sampled with seed $s$. A breadth-first traversal from each source counts shortest paths; a reverse traversal accumulates their dependency contributions.

$$
\delta_t(v)=\sum_{w:v\in\operatorname{Pred}_t(w)}
\frac{\sigma_t(v)}{\sigma_t(w)}\left(1+\delta_t(w)\right).
$$

The implementation sums dependencies for non-source nodes, then divides by the largest observed score:

$$
\widehat b(v)=\sum_{t\in T,\,t\ne v}\delta_t(v),\qquad
b(v)=\frac{\widehat b(v)}{Z},\qquad Z=\begin{cases}\max_u\widehat b(u),&\max_u\widehat b(u)>0,\\1,&\text{otherwise}.\end{cases}
$$

In words: use the maximum score as divisor, or 1 if all scores are zero. This is **max-normalized sampled betweenness**, not the conventional all-pairs normalized centrality value.

```text
PROCEDURE SAMPLED_BETWEENNESS(G, k, seed)
1   A <- sorted, deduplicated, undirected neighbors; exclude self-loops
2   score[v] <- 0 for every node
3   Sources <- seeded sample of min(k, |V|) nodes from sorted(V)
4   for source in Sources:
5       run BFS from source, recording:
            distance[v], shortest_path_count[v], predecessor_list[v], visit_order
6       dependency[v] <- 0 for reached nodes
7       for w in reverse(visit_order):
8           for v in predecessor_list[w]:
9               dependency[v] += shortest_path_count[v] /
                    shortest_path_count[w] * (1 + dependency[w])
10          if w != source: score[w] += dependency[w]
11  divide all scores by max(score), or by 1 if all are zero
12  return score
```

Relation labels, parallel edges and direction do not affect this particular centrality computation. Low sampling counts may miss useful connectors, especially across many disconnected components. Degree-only ablations skip this computation.

## 5. Connected region growth

Regions are bounded working neighborhoods, not disjoint communities. They may reuse a limited number of already assigned connector nodes.

```text
PROCEDURE CONNECTED_REGIONS(G, R_max)
1   A[v] <- distinct undirected neighbors excluding v
2   Remaining <- V; live[v] <- |A[v]|
3   define CLAIM(v):
        remove v from Remaining
        decrement live[u] for every u in A[v]
4   Seeds <- initial nodes sorted by (-|A[v]|, v.ID)
5   for seed in Seeds:
6       if seed not in Remaining: continue
7       R <- {seed}; CLAIM(seed); Q <- [seed]; reused <- 0
8       while Q is nonempty and |R| < R_max:
9           u <- pop_front(Q)
10          L <- A[u] minus R, sorted by:
                (already_assigned(v), -live[v], v.ID)
11          for v in L:
12              if |R| = R_max: break
13              if v in Remaining: CLAIM(v)
14              else if live[v] > 0
                    and reused < max(1, floor(R_max / 10))
                    and |R| + 1 < R_max:
15                  reused += 1
16              else: continue
17              add v to R; push_back(Q, v)
18      emit R
```

Every added node is adjacent to an existing region node, so the region is connected in the undirected projection. Reused connectors count toward the region size limit. Their quota is separate from the capsule outside-region allowance.

## 6. Anchor selection

Define the closed neighborhood $N^+(v)=N(v)\cup\{v\}$, and let $U$ be the union of closed neighborhoods of anchors already selected **in this region**.

For `betweenness_coverage`, choose the lexicographic minimum of:

$$
\begin{cases}
(-b(v),-b(v),-|N^+(v)\setminus R|,\operatorname{ID}(v)), & \text{first anchor},\\
(-|N^+(v)\setminus U|,-b(v),-|N^+(v)\setminus R|,\operatorname{ID}(v)), & \text{later anchors}.
\end{cases}
$$

Thus the first anchor favors a shortest-path connector. Later anchors first favor newly covered neighboring nodes, then betweenness, then outside-region reach, then stable ID. Neighborhood coverage includes adjacent nodes outside the region. This is a lexicographic rule, not a weighted sum of invented quality scores.

For `degree`, repeatedly select the remaining region node with largest $d_e(v)$, breaking ties by ID. After every selection, update $U$; stop at $A_{max}$ or when no candidates remain. Anchor neighborhood coverage $U$ is different from the global capsule-membership set `Covered` used during expansion.

## 7. Relation-balanced bounded expansion

At an expanded node $u$, group neighbor-edge entries by `(relation_type, is_outgoing_from_u)`. Within each group, sort ascending by:

```text
(neighbor already in global Covered,
 neighbor outside the current region,
 -betweenness[neighbor],
 incident_edge_degree[neighbor],
 neighbor.ID,
 edge.ID)
```

This prefers new coverage, region-local nodes, stronger connectors and then lower-degree neighbors. Take one entry at a time from each group in sorted group order, repeating round-robin until all groups are empty. At a hub, retain only the first $F$ entries of this ranked sequence for expansion. This balances relation/direction groups; it does not guarantee equal representation when a budget is exhausted.

```text
PROCEDURE EXPAND_CAPSULE(G, R, anchor, Covered, BC, Hubs)
1   Vc <- {anchor}; Ec <- {}; Boundary <- {}
2   outside_limit <- floor(alpha * N_max)
3   Q <- [(anchor, 0)]
4   while Q not empty and |Vc| < N_max and |Ec| < E_max:
5       (u, depth) <- pop_front(Q)
6       if depth >= h: continue
7       L <- relation/direction round-robin ranking described above
8       if u is a hub: L <- first F entries of L
9       for (v, edge) in L:
10          if |Vc| >= N_max or |Ec| >= E_max: break
11          if v outside R and v not in Vc and |Boundary| >= outside_limit:
12              continue
13          add edge.ID to Ec
14          if v not in Vc:
15              add v to Vc
16              if v outside R: add v to Boundary
17              push_back(Q, (v, depth + 1))
18  for u in sorted(Vc):
19      inspect incident edges in stable edge-ID order
20      add an edge whose other endpoint is in Vc while |Ec| < E_max
21  return candidate(Vc, Ec, Boundary, anchor, R)
```

The completion pass only adds edges between already selected nodes. Consequently, the hub fan-out cap limits **node expansion**, not a hub's final retained degree: additional internal edges can still be included.

The boundary allowance is $|B_i|\le\lfloor\alpha N_{max}\rfloor$. It is **not** $|B_i|/|V_i|\le\alpha$, and it is not a bound on pairwise overlap between capsules. For example, 15 outside nodes in a 50-node capsule give 30% observed outside-region share even if the capacity-based allowance is 15% of 100 nodes.

## 8. Repair, descriptions and coverage

```text
PROCEDURE REPAIR_AND_DESCRIBE(G, candidate)
1   reject a missing/invalid anchor
2   Allowed <- candidate nodes present in G
3   build undirected adjacency from candidate edges with both endpoints in Allowed
4   KeptNodes <- {anchor}; KeptEdges <- {}; Q <- [anchor]
5   run BFS from anchor:
6       add an unseen neighbor and its connecting edge only if both budgets permit
7   inspect candidate edges in sorted edge-ID order:
8       add an edge only if both endpoints are kept and edge capacity remains
9   Boundary <- candidate boundary nodes intersect KeptNodes
10  rebuild node/edge arrays, counts, density, hub count and observed overlap
11  rebuild relation types and source-document IDs from retained content
12  regenerate the routing summary from retained content
13  return repaired capsule
```

Repair first reserves an anchor-rooted spanning tree. It does not delete hubs to achieve a desired hub percentage. `max_hub_ratio` and the observed overlap statistic are diagnostics, not enforced guarantees.

The summary is deterministic text: capsule/anchor IDs, names from up to the first 30 sorted node entries excluding chunks, up to 12 relation types, and up to four 400-character source previews. It uses no LLM. These previews are **routing descriptions**, not complete evidence; original chunk text remains available for retrieval.

## 9. Portal edges and the capsule supergraph

```text
PROCEDURE BUILD_PORTALS_AND_SUPERGRAPH(G, C)
1   process capsules in ascending capsule-ID order
2   for every member node v, assign Owner[v] only if it has no owner yet
3   RepresentedEdges <- union of all capsule edge-ID sets
4   Portals <- E.IDs minus RepresentedEdges
5   initialize weighted undirected capsule adjacency S
6   for each original edge (u -> v) in G:
7       left <- Owner[u]; right <- Owner[v]
8       if left != right:
9           increment S[left,right] and S[right,left] by 1
10  return (S, Owner, Portals)
```

An owner is the first capsule in sorted ID order containing a node; it is not necessarily its largest or most central capsule. The supergraph counts original edges connecting different owners. Portal IDs retain access to the authoritative directed facts omitted from capsule contents, including omitted facts whose endpoints have the **same owner**. Portals therefore are not exclusively inter-region cut edges.

## 10. Guarantees and limitations

For valid graph endpoints, positive budgets and the default `ensure_node_coverage=True`:

| Property | Reason |
|---|---|
| Every capsule contains its anchor | Expansion and repair initialize from that anchor |
| Weak connectivity | Every new retained node enters through a connecting edge; repair preserves an anchor-rooted tree |
| No dangling retained edges | Repair requires both endpoints to be retained |
| Node and edge budgets | Both insertion paths check their respective capacities |
| Full node coverage | Every uncovered region node can seed a fallback capsule, including a singleton |
| All facts remain addressable | $P=E\setminus\bigcup_i E_i$, hence $(\bigcup_i E_i)\cup P=E$ |
| Stable construction | Fixed sampling seed, sorted tie-breaking and stable node/edge IDs |

Connectivity here is **weak**, not strong directed connectivity. Full graph fact retention does not guarantee that a bounded query retrieves every necessary fact. It also does not mean that the full authoritative graph has been compressed away. The primary pipeline assumes complete node ownership when building the supergraph; disabling coverage is outside the guarantees above.

Let $n=|V|$, $m=|E|$, and $m_s$ be the number of edges in the simple undirected projection. Centrality costs $O(\min(k,n)(n+m_s))$ after adjacency preparation. The graph-based supergraph pass costs $O(m+\sum_i(|V_i|+|E_i|))$, plus capsule-ID sorting. Region growth and expansion additionally sort incident neighbors, revisit overlapping nodes, and may create fallback capsules. A small output budget does not make these routines constant-time: ranking a high-degree node still inspects its incident edges before the hub cap is applied. The complete build is **not claimed to be globally linear**.

## 11. Implementation map and experimental interpretation

| Procedure | Source |
|---|---|
| Main pipeline and coverage | [pipeline.py](../../src/optimized_grag/partitioning/pipeline.py) |
| Centrality | [centrality.py](../../src/optimized_grag/partitioning/centrality.py) |
| Connected regions | [regions.py](../../src/optimized_grag/partitioning/regions.py) |
| Anchors and hubs | [anchors.py](../../src/optimized_grag/partitioning/anchors.py), [hubs.py](../../src/optimized_grag/partitioning/hubs.py) |
| Expansion | [capsule_builder.py](../../src/optimized_grag/partitioning/capsule_builder.py) |
| Repair and descriptions | [validation.py](../../src/optimized_grag/partitioning/validation.py), [types.py](../../src/optimized_grag/partitioning/types.py) |
| Owner links and portals | [supergraph.py](../../src/optimized_grag/partitioning/supergraph.py) |

The active pipeline uses `CapsuleBuilder.build()`, not the separate `_boundary_overlap()` helper or the legacy graph-free supergraph fallback. The algorithm above follows that active path.

The custom method was implemented and evaluated, but sampled betweenness did **not** consistently outperform degree-based anchors. Large MetaQA answer gains require the optional learned relation planner and access to portal facts; they cannot be credited to capsule construction alone. See [Results and evidence](02_results_and_evidence.md).

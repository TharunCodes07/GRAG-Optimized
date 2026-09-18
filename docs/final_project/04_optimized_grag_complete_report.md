# Optimized GraphRAG: Architecture, Capsule Generation, R-GCN, and Results

## 1. Project overview

Optimized GraphRAG organizes a large graph into bounded, connected **graph capsules** and retrieves only the graph regions relevant to a question. The design combines offline graph preparation with fast query-time routing and bounded path execution.

This report covers only the optimized system:

- the complete optimized GraphRAG architecture;
- capsule generation and the purpose of each capsule component;
- the R-GCN architecture and training setup;
- the optimized query-execution path; and
- optimized-only results for MetaQA 1-hop, 2-hop, and 3-hop questions.

The result figures were generated from the saved final experiment outputs. Each hop result uses 500 stratified questions from the MetaQA official test split.

---

## 2. Overall optimized GraphRAG architecture

The system has two main phases: **offline preparation** and **online question answering**.

```mermaid
flowchart LR
    subgraph Offline[Offline preparation]
        A[Native knowledge graph or documents] --> B[Graph construction]
        B --> C[Local typed graph]
        C --> D[Capsule generation]
        D --> E[Capsules]
        D --> F[Capsule supergraph]
        D --> G[Portal-edge index]
        C --> H[R-GCN training]
        H --> I[Structural node and capsule embeddings]
    end

    subgraph Online[Online question answering]
        Q[Question] --> L[Entity linking]
        Q --> P[Directed relation-plan prediction]
        L --> R[Capsule routing]
        E --> R
        F --> R
        I -. optional structural signal .-> R
        R --> S[Bounded graph/path execution]
        P --> S
        G --> S
        S --> T[Evidence paths and context]
        T --> U[Symbolic answer or LLM answer]
    end
```

### Main components

| Component | Role in the optimized system |
|---|---|
| Graph constructor | Creates a typed graph from native knowledge-graph facts or document chunks and extracted entities. |
| Local graph | Stores nodes, directed edges, relation types, and provenance used by construction and retrieval. |
| Capsule generator | Converts the graph into connected, size-bounded local subgraphs. |
| Capsule supergraph | Records relationships between capsules and supports movement between graph regions. |
| Portal-edge index | Preserves graph facts that are not stored directly inside a capsule. |
| R-GCN | Learns relation-aware structural representations of graph nodes and pooled capsule vectors. |
| Relation planner | Predicts a directed relation sequence from the question text for the fast MetaQA path. |
| Capsule router | Selects a small number of capsules associated with linked entities and query evidence. |
| Path executor | Traverses the selected graph evidence under path, node, and candidate limits. |
| Answer layer | Returns native-graph endpoints symbolically or passes rendered evidence to an LLM. |

### Architecture highlights

- Offline work creates reusable graph, capsule, supergraph, and model artifacts.
- Query-time work is bounded by capsule, path, node, and context-size limits.
- Exact linked entities are given priority during capsule selection.
- Portal edges preserve facts that cross capsule boundaries or were omitted by capsule budgets.
- Native MetaQA questions can be answered through symbolic execution without an embedding or LLM call.
- Document questions use capsule and dense-source evidence before LLM answer generation.

---

## 3. Capsule generation

### What is a graph capsule?

A graph capsule is a compact, connected subgraph centered on an important anchor node. It contains:

- an anchor entity;
- a bounded set of nearby nodes;
- typed and directed graph edges;
- relation and source metadata;
- boundary-node information;
- a deterministic search summary; and
- links to neighboring capsules through the capsule supergraph.

Capsules are not neural-network capsules. They are overlapping, bounded graph units used to make retrieval more focused and predictable.

### Why capsules are used

- **Focused retrieval:** the system can start from a few relevant graph regions instead of treating the complete graph as one search space.
- **Bounded work:** each capsule has maximum node, edge, and expansion-depth limits.
- **Local coherence:** every capsule remains connected to its anchor.
- **Relation preservation:** original edge direction and relation type are retained.
- **Coverage:** fallback capsules are added when normal capsule construction leaves nodes uncovered.
- **Fact retention:** portal edges retain facts that do not fit inside capsule boundaries.

### Key construction ideas

- High-connectivity nodes are identified as hubs but are not deleted.
- Sampled shortest-path betweenness identifies useful connector nodes.
- Coverage-aware anchors reduce repeated coverage of the same neighborhood.
- Expansion balances relation types and edge directions.
- Hub fan-out is limited to prevent a single high-degree node from consuming the capsule budget.
- A repair step preserves anchor connectivity and removes invalid or dangling content.
- Duplicate capsules are removed using their node-and-edge membership.
- A capsule supergraph and portal index are created after capsule membership is finalized.

The implementation uses a deterministic custom graph heuristic. It does not use Leiden clustering or PageRank.

### Capsule configuration used for the reported MetaQA run

| Setting | Value |
|---|---:|
| Maximum nodes per capsule | 250 |
| Maximum edges per capsule | 900 |
| Offline expansion depth | 2 hops |
| Anchor strategy | Sampled betweenness plus coverage |
| Betweenness source samples | 16 |
| Query-time capsule limit | 12 |

### Generated capsule artifact

- **Graph nodes:** 40,124
- **Graph edges:** 134,741
- **Generated capsules:** 8,102
- **Graph regions:** 4,255
- **Detected hubs:** 2,145
- **Capsule-build time:** 42.05 seconds
- **Node coverage:** 100%
- **Edges stored directly in capsules:** 82.90%
- **Portal edges:** 23,036
- **Total edge availability with portals:** 100%

These values describe offline index construction. Capsule generation is not included in the query-latency plots.

---

## 4. R-GCN architecture

The Relational Graph Convolutional Network provides relation-aware structural embeddings. Unlike an ordinary GCN, it uses a separate transformation for each relation direction.

```mermaid
flowchart LR
    A[Typed graph triples] --> B[Learnable 64-D node embeddings]
    B --> C[R-GCN layer 1]
    C --> D[R-GCN layer 2]
    D --> E[L2-normalized node embeddings]
    E --> F[DistMult link-reconstruction decoder]
    E --> G[Mean pooling by capsule membership]
    G --> H[Normalized 64-D capsule embeddings]
```

### Layer design

For each node, an R-GCN layer combines:

- relation-specific messages from neighboring nodes;
- a learned self-loop transformation;
- mean normalization by incoming message count;
- ReLU activation; and
- dropout with probability 0.1.

A simplified view of one layer is:

$$
h_i^{(l+1)} = \operatorname{Dropout}\left(\operatorname{ReLU}\left(
W_0^{(l)}h_i^{(l)} +
\frac{1}{|N(i)|}\sum_{(j,r)\in N(i)}W_r^{(l)}h_j^{(l)}
\right)\right).
$$

The MetaQA graph contains nine original relation types. Forward and inverse message directions are represented separately, so each layer handles 18 message-relation transformations.

### R-GCN model configuration

| Property | Configuration |
|---|---:|
| R-GCN layers | 2 |
| Embedding dimension | 64 |
| Original relation types | 9 |
| Message relation types | 18, including inverse directions |
| Decoder | DistMult |
| Dropout | 0.1 |
| Optimizer | AdamW |
| Learning rate | 0.002 |
| Weight decay | 0.0001 |
| Gradient clipping | 1.0 |
| Training epochs | 30 |
| Random seed | 42 |

### Training objective

- Graph facts are deduplicated before the train/validation split.
- The split contains **120,211 training triples** and **13,356 validation triples**.
- Validation triples are excluded from R-GCN message passing.
- Each positive triple is trained against a filtered negative tail.
- Binary cross-entropy is applied to positive and negative DistMult scores.
- Known true tails are filtered from the negative candidates.
- The best checkpoint is selected using validation loss.

For a triple $(s,r,t)$, the DistMult score is:

$$
f(s,r,t)=h_s^\top\operatorname{diag}(w_r)h_t.
$$

### Capsule embedding export

After training:

- the final node embeddings are L2-normalized;
- node embeddings belonging to each capsule are mean-pooled;
- each pooled capsule vector is normalized again; and
- capsule IDs, membership, search text, graph edges, model weights, and training metadata are exported together.

This fingerprinted export prevents structural vectors from being silently applied to a different capsule build.

### Recorded R-GCN training results

- **Initial training loss:** 0.6972
- **Final training loss:** 0.6275
- **Initial validation loss:** 0.6922
- **Best validation loss:** 0.6390 at epoch 30
- **Sampled filtered-tail MRR:** 0.2736
- **Hits@1:** 19.7%
- **Hits@3:** 27.9%
- **Hits@10:** 42.6%

The ranking values above are sampled filtered-tail link-reconstruction metrics. They are not question-answering accuracy.

### Role of R-GCN in the complete system

R-GCN structural vectors can provide an additional signal for capsule routing and structural analysis. In the reported fast MetaQA evaluation, the answer-producing path uses the separately trained directed relation planner and symbolic graph execution. Therefore, the QA results below should not be described as an R-GCN accuracy result.

---

## 5. Optimized query execution

For the reported MetaQA experiment, one question follows this path:

1. The entity written in brackets is linked to an exact graph node.
2. The question text is passed to the trained relation planner; the entity text itself is masked.
3. The planner predicts a directed sequence such as relation/outgoing or relation/incoming.
4. Capsules containing the linked seed are selected first, up to the configured 12-capsule limit.
5. The relation plan is executed over the indexed native graph facts available through capsules and portal edges.
6. Valid witness paths are rendered as evidence.
7. The endpoint entities of those paths are returned as the answer set.

### Important execution properties

- Inference receives the question text only; it does not receive the gold hop label or answer.
- The 1-hop, 2-hop, and 3-hop question sets share the same graph and runtime relation-plan model.
- Exact entity routing allows the native fast path to skip query-embedding inference.
- Symbolic answer mode requires no LLM call.
- Low-confidence or unsupported relation plans can fall back to bounded graph search.

---

## 6. Evaluation protocol

| Item | Evaluation setting |
|---|---|
| Dataset | MetaQA official test split |
| Questions | 500 per hop; 1,500 total |
| Sampling | Proportional question-type stratification |
| System | Optimized GraphRAG |
| Retrieval scope | Capsules with portal facts |
| Answer mode | Symbolic answer-set execution |
| Accuracy metrics | Answer-set exact match and answer-set F1 |
| Latency metrics | Mean, median (p50), and p95 |

**Answer-set exact match** requires the complete predicted answer set to equal the complete gold answer set. **Answer-set F1** gives partial credit based on set precision and recall.

Latency measures CPU question processing, relation prediction, graph execution, and context construction. It excludes offline index construction, query embeddings, and LLM generation because the measured native fast path does not require those operations.

---

## 7. Optimized accuracy results

![Optimized GraphRAG accuracy for MetaQA 1-hop, 2-hop, and 3-hop questions](optimized_only_figures/optimized_accuracy.png)

| Question depth | Answer-set exact match | Answer-set F1 | Questions |
|---|---:|---:|---:|
| 1-hop | 93.4% | 97.8% | 500 |
| 2-hop | 97.2% | 99.4% | 500 |
| 3-hop | 97.0% | 99.8% | 500 |

### Accuracy observations

- Exact-match accuracy remains above 93% at every hop level.
- The highest exact-match score is 97.2% on the 2-hop test questions.
- Answer-set F1 remains above 97% for all three groups.
- The small gap between exact match and F1 indicates that many non-exact predictions still recover most correct answer entities.
- Performance remains stable as reasoning depth increases from one to three hops.

---

## 8. Optimized latency results

![Optimized GraphRAG latency for MetaQA 1-hop, 2-hop, and 3-hop questions](optimized_only_figures/optimized_latency.png)

| Question depth | Mean latency | p50 latency | p95 latency |
|---|---:|---:|---:|
| 1-hop | 4.74 ms | 4.92 ms | 9.45 ms |
| 2-hop | 5.36 ms | 5.50 ms | 9.47 ms |
| 3-hop | 5.55 ms | 5.33 ms | 10.45 ms |

### Latency observations

- Mean latency remains below 5.6 ms for every hop level.
- Moving from 1-hop to 3-hop increases mean latency by only about 0.81 ms.
- Median latency stays close to the mean, showing stable typical query performance.
- The 3-hop p95 remains approximately 10.45 ms despite the longer relation path.
- The offline capsule-build time is deliberately reported separately from query latency.

---

## 9. Key points for presentation slides

- **Capsule-based organization:** the graph is converted into 8,102 connected, bounded subgraphs for focused retrieval.
- **Complete availability:** capsules cover every node, while portal edges keep every graph fact addressable.
- **Relation-aware structure:** a two-layer R-GCN learns 64-dimensional node representations and exports pooled capsule embeddings.
- **Fast native reasoning:** a learned relation plan is executed symbolically over the indexed graph.
- **Strong multi-hop accuracy:** exact match is 93.4%, 97.2%, and 97.0% for 1-hop, 2-hop, and 3-hop questions.
- **Low query latency:** mean latency is 4.74 ms, 5.36 ms, and 5.55 ms across the three hop levels.
- **Correct attribution:** R-GCN metrics measure graph link reconstruction; the reported QA accuracy comes from relation planning plus symbolic execution.

---

## 10. Reproducibility and source artifacts

- [Optimized 1-hop, 2-hop, and 3-hop test outputs](../../reports/corrected_v6/native_final/test/betweenness_coverage/planned/)
- [Capsule and R-GCN metadata](../../artifacts/rgcn/metaqa_corrected_v6/capsule_rgcn_metadata.json)
- [R-GCN implementation](../../src/optimized_grag/models/rgcn.py)
- [Capsule-construction pipeline](../../src/optimized_grag/partitioning/pipeline.py)
- [Optimized query pipeline](../../src/optimized_grag/pipeline.py)
- [Figure-generation script](../../scripts/build_optimized_only_figures.py)

To regenerate the two optimized-only bar charts from the saved final results:

```powershell
python scripts/build_optimized_only_figures.py
```

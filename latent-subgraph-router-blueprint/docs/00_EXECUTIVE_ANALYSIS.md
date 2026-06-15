# 00 Executive Analysis

## Project title

**Latent Subgraph Router for Fine-Grained GraphRAG**

Alternative title:

**Supervised Query-to-Subgraph Routing for Efficient Knowledge Graph Question Answering**

## Problem

Normal GraphRAG often does one of these:

1. Finds seed nodes using entity linking or vector search.
2. Expands k-hop neighborhoods.
3. Traverses a large graph region.
4. Sends retrieved triples/text to an LLM.

That is easy to build, but it becomes noisy and expensive when the graph grows. A 2-hop expansion around a popular entity can explode into thousands of triples. The LLM then receives too much context, accuracy drops, latency increases, and costs rise.

## Proposed solution

Build a supervised router that learns:

```text
question -> relevant fine-grained subgraph
```

The product does **not** rely on reconstructing a graph from a latent vector at runtime. Instead:

```text
question
  -> text embedding
  -> MLP router
  -> top-k subgraph IDs
  -> fetch original stored subgraphs
  -> local traversal
  -> compact grounded context
  -> final answer
```

This makes the system product-friendly because the retrieved evidence is always the original stored graph, not a lossy reconstruction.

## Research novelty

The project is not just GraphRAG. The novel part is **supervised query-to-subgraph routing**.

The important learning target is:

```text
question embedding -> correct subgraph / correct subgraph embedding
```

The graph autoencoder is used to create graph-space representations, but the production answer path should use the original subgraph from Neo4j/NetworkX.

## Product-grade goal

At the end, the product should support:

- Multiple dataset providers: MetaQA, KQA Pro, LC-QuAD, GrailQA.
- Multiple graph stores: NetworkX for local experiments, Neo4j for product mode.
- Multiple vector stores: FAISS for local, Qdrant for service mode.
- Multiple text embedders: MiniLM, BGE, E5, OpenAI-compatible embeddings.
- Multiple graph encoders: R-GCN GAE, TransE/ComplEx, Node2Vec fallback.
- Multiple routers: classifier, embedding projector, hybrid late-fusion router.
- Multiple answerers: no-LLM exact answer, local LLM, hosted LLM.
- Clean interfaces and adapters so the internals can change without rewriting the workflow.


## Updated engineering emphasis

The system must be designed as a **workflow experimentation platform**. The research idea will change during implementation, so the code must allow controlled changes without rewrites.

Critical design requirements:

- Graph stores must be adapters: `NetworkXGraphStore`, `Neo4jGraphStore`, later `MemgraphGraphStore`.
- Vector stores must be adapters: `FaissVectorStore`, `QdrantVectorStore`, later `MilvusVectorStore` or `PgVectorStore`.
- Embedding models must be adapters: MiniLM, BGE, E5, OpenAI-compatible, local models.
- Workflows must be config-driven: relation-slice-only, ego-only, Louvain-only, hybrid registry, classifier-only, projector-only, hybrid router.
- Artifacts must be versioned: graph snapshots, subgraph registries, question embeddings, graph embeddings, router labels, router models, vector indexes.
- Expensive results must be cached: normalized triples, question embeddings, subgraph embeddings, labels, subgraph fetches, traversal results.

If replacing Qdrant with FAISS or Neo4j with NetworkX forces changes inside `QueryService`, the architecture is wrong.

## Honest feasibility analysis

### What is likely to work

The MVP is realistic if you start with MetaQA.

MetaQA gives a clean movie knowledge graph and question sets organized by hop count. That makes it much easier to build labels such as:

```text
question -> gold path -> subgraph containing that path
```

A classifier-based router should work earlier than a pure embedding-prediction router.

### What may fail

Pure latent reconstruction is risky. Graph autoencoders can reconstruct likely edges, but KGQA needs exact facts. One missing edge can destroy answer correctness. Therefore, use latent embeddings only for routing, not for final evidence.

### Final-year-safe version

Implement two router heads:

1. **Subgraph ID classifier** using cross-entropy.
2. **Subgraph embedding projector** using contrastive/cosine loss.

Use classifier as the reliable product path. Use embedding prediction as the research experiment.

## Fine-grained product design

Do not create only huge communities. Create multi-level subgraph units:

1. **Community subgraphs**: Louvain/Leiden groups.
2. **Relation-slice subgraphs**: movie-director, movie-actor, actor-birthplace, etc.
3. **Entity ego subgraphs**: entity + 1/2-hop neighborhood.
4. **Path motif subgraphs**: repeated reasoning patterns such as `movie -> actor -> birthplace`.
5. **Boundary-expanded subgraphs**: community + 1/2-hop bridge nodes.

The router can return top-k across all these levels. That gives fine-grained retrieval.

## Final product behavior

Example query:

```text
Who directed Titanic?
```

Expected runtime flow:

```text
1. Detect entity: Titanic
2. Embed query
3. Router predicts top subgraphs:
   - S_movie_director
   - S_titanic_ego_1hop
   - S_movie_metadata
4. Fetch those stored subgraphs
5. Traverse relation `directed_by`
6. Return answer with evidence triple
```

## Success criteria

The project is successful if:

- Top-3 subgraph recall is high.
- Gold answer path is covered by retrieved subgraphs.
- Retrieved triples are much smaller than full k-hop GraphRAG.
- End-to-end QA accuracy is comparable to or better than seed-node GraphRAG.
- The architecture allows adapters to be swapped without business-logic rewrites.

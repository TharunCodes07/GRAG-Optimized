# 09 Development Stages

This project should be built in stages. Do not start with the full R-GCN + Neo4j + Qdrant + API product. That will make debugging impossible.

## Stage map

```mermaid
flowchart TD
    S0[Stage 0: Contracts and fixtures]
    S1[Stage 1: Dataset adapter]
    S2[Stage 2: Local graph baseline]
    S3[Stage 3: Subgraph registry]
    S4[Stage 4: Gold labels]
    S5[Stage 5: Text embeddings + classifier router]
    S6[Stage 6: Versioned artifacts + cache]
    S7[Stage 7: Graph encoder + subgraph embeddings]
    S8[Stage 8: Hybrid router]
    S9[Stage 9: Neo4j + Qdrant adapters]
    S10[Stage 10: API + observability]
    S11[Stage 11: KQA Pro upgrade]
    S12[Stage 12: Final experiments + report]

    S0 --> S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7 --> S8 --> S9 --> S10 --> S11 --> S12
```

## Stage 0: Contracts and tiny fixture

Build first:

- `KnowledgeTriple`
- `QuestionExample`
- `SubgraphRef`
- `GraphSnapshot`
- all core ports
- a tiny in-memory graph fixture

Fixture:

```text
Titanic -> directed_by -> James Cameron
Titanic -> starred_actor -> Leonardo DiCaprio
Leonardo DiCaprio -> born_in -> Los Angeles
James Cameron -> born_in -> Kapuskasing
```

Exit condition:

```text
Unit tests can answer 1-hop and 2-hop fixture questions without MetaQA.
```

Why this matters: you debug the architecture before dataset noise enters.

## Stage 1: MetaQA dataset adapter

Build:

- `MetaQADatasetAdapter.triples()`
- `MetaQADatasetAdapter.questions(split)`
- entity/relation normalizer
- dataset statistics command

Commands:

```bash
python -m latent_graphrag.cli.dataset_stats --config configs/experiments/metaqa_mvp.yaml
```

Exit condition:

```text
Triples and questions load into internal domain objects.
```

## Stage 2: Local graph baseline

Build:

- `NetworkXGraphStore`
- `k_hop(entity, hops)`
- `find_paths(source, target, max_hops)`
- simple exact/no-LLM answerer

Baseline flow:

```text
question -> entity match -> k-hop graph -> answer from path
```

Exit condition:

```text
20 to 50 MetaQA sample questions answer with evidence triples.
```

Do not train the router before this works.

## Stage 3: Fine-grained subgraph registry

Build partitioners in this order:

1. `RelationSlicePartitioner`
2. `KHopEgoPartitioner`
3. `LouvainPartitioner`
4. `BoundaryExpansionPartitioner`
5. `SubgraphDeduplicationService`

Exit condition:

```text
Subgraph registry is stored as versioned artifact with node_count, edge_count, type, hash, and params.
```

## Stage 4: Gold label builder

Build:

- gold path extraction from topic entity to answer entity
- path-to-subgraph overlap scoring
- positive/negative training record generation
- label coverage report

Exit condition:

```text
>=80% of training questions map to at least one positive subgraph on MetaQA.
```

If coverage is low, fix partitioning before training.

## Stage 5: First router: text embeddings + classifier

Build:

- `SentenceTransformerEmbedder`
- question embedding artifact writer
- `MLPClassifierRouter`
- train/evaluate command

Exit condition:

```text
Top-3 routing accuracy beats random and seed-only baseline.
```

This is the first meaningful result.

## Stage 6: Versioned artifacts and caching

Build before the graph encoder, because embedding runs become expensive.

Build:

- `ArtifactManifest`
- `LocalArtifactStore`
- `JsonModelRegistry`
- `CacheKeyBuilder`
- `InMemoryCache`
- optional `RedisCache`

Exit condition:

```text
Rerunning the same workflow reuses normalized triples, question embeddings, subgraph registry, and labels.
```

This stage prevents wasting time recomputing embeddings.

## Stage 7: Graph encoder + subgraph embeddings

Build:

- relation/entity ID mapping artifact
- R-GCN GAE trainer
- node embedding artifact
- subgraph pooling service
- subgraph embedding artifact

Pooling should include:

```text
mean(node embeddings)
+ max(node embeddings)
+ relation histogram projection
+ structural features
```

Exit condition:

```text
Subgraph embeddings are versioned and searchable locally.
```

## Stage 8: Hybrid router

Build:

- `EmbeddingProjectorRouter`
- `VectorSimilarityRouter`
- `EntityHintRouter`
- `HybridRouter`
- configurable weights

Exit condition:

```text
Hybrid top-k recall is equal or better than classifier-only recall.
```

Keep classifier as the stable production path if hybrid is not better.

## Stage 9: Product storage adapters

Build:

- `Neo4jGraphStore`
- `QdrantVectorStore`
- adapter integration tests through Docker Compose

Exit condition:

```text
Switching config from NetworkX/FAISS to Neo4j/Qdrant does not require application-code changes.
```

## Stage 10: API and observability

Build:

- FastAPI query endpoint
- admin endpoints for workflow runs
- structured logging
- Prometheus metrics
- request ID middleware
- debug response mode

Exit condition:

```text
HTTP query returns answer, evidence, route scores, model versions, graph snapshot, and latency breakdown.
```

## Stage 11: KQA Pro integration

Build:

- `KQAProDatasetAdapter`
- KoPL/SPARQL parser for label generation
- dataset-specific evaluation split

Exit condition:

```text
The same workflow runs on KQA Pro with only config + adapter changes.
```

## Stage 12: Final experiments and report

Run these experiments:

1. Baseline k-hop GraphRAG.
2. Relation-slice router.
3. Ego-subgraph router.
4. Louvain-only router.
5. Hybrid fine-grained registry.
6. Classifier router.
7. Embedding projector router.
8. Hybrid router.
9. No cache vs cache runtime.
10. NetworkX/FAISS local mode vs Neo4j/Qdrant product mode.

Exit condition:

```text
Final report has accuracy, coverage, latency, compression ratio, ablations, and failure analysis.
```

## Do not skip these gates

| Gate | Why it matters |
|---|---|
| fixture tests pass | prevents architecture confusion |
| baseline works | proves graph/data parsing is correct |
| label coverage high | prevents garbage router training |
| cache/versioning works | prevents repeated expensive runs |
| classifier works first | gives reliable product path |
| hybrid is measured, not assumed | prevents fake novelty claims |
| adapter switching tested | proves product-grade design |

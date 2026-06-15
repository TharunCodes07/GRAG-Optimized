# 03 Implementation Steps

## Phase 0: Scope locking

Build the first product as a **retrieval and QA backend**, not a fancy UI.

MVP endpoint:

```http
POST /api/v1/query
```

Request:

```json
{
  "question": "Who directed Titanic?",
  "top_k": 3,
  "mode": "latent_router"
}
```

Response:

```json
{
  "answer": "James Cameron",
  "confidence": 0.91,
  "evidence": [
    ["Titanic", "directed_by", "James Cameron"]
  ],
  "subgraphs": [
    {"id": "sg_17", "score": 0.88, "node_count": 182, "edge_count": 390}
  ],
  "debug": {
    "router": "mlp_classifier_v1",
    "latency_ms": 84
  }
}
```

## Phase 1: Build baseline graph system

### Step 1. Dataset adapter

Implement `MetaQADatasetAdapter`.

It must output:

- `KnowledgeTriple[]`
- `QuestionExample[]`

### Step 2. Local graph store

Implement `NetworkXGraphStore` first.

Why first?

- Fast iteration.
- Easy testing.
- No Neo4j setup blocking development.

Then implement `Neo4jGraphStore`.

### Step 3. Basic traversal baseline

Implement:

```text
question -> topic entity -> k-hop BFS -> candidate answer
```

This is your baseline.

Do not train anything until this works.

## Phase 2: Fine-grained subgraph creation

Implement these partitioners:

1. `RelationSlicePartitioner`
2. `KHopEgoPartitioner`
3. `LouvainPartitioner`
4. `BoundaryExpansionDecorator`

Recommended subgraph types:

```text
relation_slice
entity_ego_1hop
entity_ego_2hop
louvain_community
louvain_community_boundary_1hop
path_motif
```

### Subgraph creation flow

```mermaid
flowchart LR
    KG[Full KG] --> R[Relation Slice Partitioner]
    KG --> E[Ego K-Hop Partitioner]
    KG --> L[Louvain Partitioner]
    R --> M[Merge + Deduplicate]
    E --> M
    L --> B[Boundary Expansion]
    B --> M
    M --> REG[Subgraph Registry]
```

### Deduplication

Deduplicate subgraphs using edge-set hash:

```text
subgraph_hash = sha256(sorted(edge_ids))
```

If two subgraphs have same edge set, keep one and merge metadata.

## Phase 3: Gold subgraph labels

For each question:

1. Find topic entity.
2. Find answer entity.
3. Find valid path(s) between topic and answer.
4. Compute overlap with every candidate subgraph.
5. Label the best subgraph(s).

Pseudo-scoring:

```text
coverage = |gold_edges ∩ subgraph_edges| / |gold_edges|
compactness_penalty = log(1 + subgraph_edge_count)
score = coverage - alpha * compactness_penalty
```

For training classification, choose highest score subgraph where `coverage >= 1.0`.

For training contrastive retrieval, choose all subgraphs where `coverage >= 0.8` as positives.

## Phase 4: Graph encoder

Train an R-GCN Graph Autoencoder on triples.

Input:

```text
(entity_id, relation_id, entity_id)
```

Training objective:

```text
positive triple should score higher than corrupted negative triples
```

Output:

```text
entity embeddings
```

Subgraph embedding:

```text
mean_pool(node_embeddings) + relation_histogram_projection + structural_features
```

This gives better fine-grained embeddings than mean pooling alone.

## Phase 5: Text encoder

Start with `sentence-transformers/all-MiniLM-L6-v2`.

Later test:

- `BAAI/bge-small-en-v1.5`
- `intfloat/e5-small-v2`
- OpenAI-compatible embedding provider if allowed

Do not fine-tune text embedding in MVP.

## Phase 6: Router training

Train two router heads.

### Router A: classifier

```text
question_embedding -> subgraph_id
```

Loss:

```text
cross entropy
```

This is your reliable product path.

### Router B: embedding projector

```text
question_embedding -> graph_latent_space
```

Loss:

```text
contrastive / cosine / triplet loss
```

This is your research path.

### Hybrid router

Combine scores:

```text
final_score = 0.55 * classifier_score
            + 0.30 * embedding_similarity
            + 0.10 * entity_overlap_score
            + 0.05 * relation_hint_score
```

Make weights configurable.

## Phase 7: Retrieval and answer generation

At runtime:

1. Router returns top-k subgraph IDs.
2. Fetch original subgraphs from graph store.
3. Traverse only within selected subgraphs.
4. Compose triples into compact context.
5. Use answer generator.

Answer generation modes:

```text
exact       -> no LLM, return graph answer directly
extractive  -> small model / rules
llm         -> generate natural response from evidence triples
```

For product-grade reliability, always return evidence triples.

## Phase 8: API and UI

Backend endpoints:

```text
POST /api/v1/query
POST /api/v1/admin/ingest
POST /api/v1/admin/partition
POST /api/v1/admin/train-router
GET  /api/v1/subgraphs/{id}
GET  /api/v1/evaluations/{run_id}
```

Optional UI:

- Query input.
- Answer panel.
- Evidence triples.
- Top-k subgraph list.
- Debug routing scores.
- Graph visualization for selected subgraph.

## Phase 9: Evaluation automation

Every model version must produce:

```text
routing_top1_accuracy
routing_top3_accuracy
gold_path_coverage_at_3
average_retrieved_edges
compression_ratio_vs_full_khop
qa_exact_match
qa_f1
p50_latency_ms
p95_latency_ms
```

## Phase 10: Production hardening

Add:

- request IDs
- structured logs
- metrics
- model registry
- config versioning
- dataset versioning
- retry policies
- circuit breakers
- health checks
- tests for every adapter

## Development timeline

| Week | Deliverable |
|---:|---|
| 1 | MetaQA loader + NetworkX graph + BFS baseline |
| 2 | Subgraph partitioners + registry |
| 3 | Gold label builder + routing dataset |
| 4 | Text embeddings + classifier router |
| 5 | R-GCN GAE + subgraph embeddings |
| 6 | Embedding projector router + hybrid router |
| 7 | Neo4j + Qdrant adapters |
| 8 | API + observability + evaluation report |
| 9 | KQA Pro integration |
| 10 | Final experiments, report, demo polish |

# Updated staged build order with adapter gates

The safest build order is not "build everything then test." Build a vertical slice first, then replace local adapters with product adapters.

## Adapter gate 1: fixture-only system

Build this before MetaQA:

```text
TinyFixtureDatasetAdapter
InMemory/NetworkXGraphStore
NoVectorStore
NoLLMAnswerer
RuleBasedRouter
```

Goal:

```text
Question -> route -> fetch subgraph -> answer evidence
```

This proves your ports and application services are correct.

## Adapter gate 2: local research system

Replace only the dataset and router pieces:

```text
MetaQADatasetAdapter
NetworkXGraphStore
FaissVectorStore
SentenceTransformerEmbedder
MLPClassifierRouter
LocalArtifactStore
InMemoryCache
```

Goal:

```text
Train and evaluate first router locally.
```

## Adapter gate 3: versioned workflow system

Add:

```text
WorkflowRunner
ArtifactManifest
JsonModelRegistry
CacheKeyBuilder
LocalArtifactStore
```

Goal:

```text
Rerunning the same config reuses expensive artifacts.
```

## Adapter gate 4: product storage system

Swap providers only through config:

```text
NetworkXGraphStore -> Neo4jGraphStore
FaissVectorStore -> QdrantVectorStore
InMemoryCache -> RedisCache
```

Goal:

```text
Same QueryService works with production-like infrastructure.
```

## Adapter gate 5: advanced experiments

Add optional providers:

```text
BGEEmbedder
E5Embedder
RGCNGraphEncoder
Node2VecGraphEncoder
EmbeddingProjectorRouter
HybridRouter
LLMEvidenceAnswerer
```

Goal:

```text
Run ablations without changing application code.
```

## Development commands to aim for

```bash
# 1. Check raw dataset conversion
python -m latent_graphrag.cli.dataset_stats --config configs/experiments_metaqa_mvp.yaml

# 2. Build graph snapshot
python -m latent_graphrag.cli.run_step --workflow configs/workflow_metaqa_mvp.yaml --step ingest

# 3. Build subgraphs
python -m latent_graphrag.cli.run_step --workflow configs/workflow_metaqa_mvp.yaml --step partition

# 4. Build labels
python -m latent_graphrag.cli.run_step --workflow configs/workflow_metaqa_mvp.yaml --step label

# 5. Train router
python -m latent_graphrag.cli.run_step --workflow configs/workflow_metaqa_mvp.yaml --step train_router

# 6. Run full workflow
python -m latent_graphrag.cli.run_workflow --workflow configs/workflow_metaqa_mvp.yaml

# 7. Serve API
uvicorn latent_graphrag.api.main:app --reload
```

## Caching build order

Implement caching in this exact order:

1. `CacheKeyBuilder` with deterministic SHA-256 keys.
2. `LocalArtifactStore` with `manifest.json`.
3. Question embedding artifact cache.
4. Subgraph registry artifact cache.
5. Router label artifact cache.
6. Runtime query embedding cache.
7. Runtime subgraph fetch cache.
8. Optional Redis adapter.

Do not start with Redis. First make cache keys correct.

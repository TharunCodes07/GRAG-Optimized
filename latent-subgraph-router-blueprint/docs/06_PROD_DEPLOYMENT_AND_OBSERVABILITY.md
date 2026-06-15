# 06 Production Deployment and Observability

## Recommended deployment

For final-year demo:

```text
Docker Compose:
- API service
- Neo4j
- Qdrant
- Redis
- Prometheus
- Grafana
```

For real product:

```text
Kubernetes:
- query-api deployment
- training worker deployment
- model registry / artifact storage
- Neo4j cluster or managed graph DB
- Qdrant cluster
- Redis cache
- Prometheus/Grafana/Loki
```

## Local deployment diagram

```mermaid
flowchart TD
    Browser[Web UI / API Client] --> API[FastAPI Query API]
    API --> Neo4j[(Neo4j Graph Store)]
    API --> Qdrant[(Qdrant Vector Store)]
    API --> Redis[(Redis Cache)]
    API --> Model[(Model Artifacts)]
    Worker[Training Worker] --> Neo4j
    Worker --> Qdrant
    Worker --> Model
    API --> Prom[Prometheus Metrics]
    Worker --> Prom
    Prom --> Grafana[Grafana Dashboard]
```

## API service responsibilities

The API should only serve inference and admin triggers. Heavy training should run in worker jobs.

Runtime API:

```text
POST /api/v1/query
GET  /api/v1/subgraphs/{subgraph_id}
GET  /api/v1/health
GET  /api/v1/metrics
```

Admin API:

```text
POST /api/v1/admin/ingest
POST /api/v1/admin/partition
POST /api/v1/admin/train/router
POST /api/v1/admin/evaluate
```

In production, admin endpoints must require authentication.

## Observability

Log every query with a request ID:

```json
{
  "request_id": "req_abc",
  "question_hash": "sha256:...",
  "router_model": "mlp_classifier_v3",
  "top_k": 3,
  "subgraph_ids": ["sg_17", "sg_22"],
  "retrieved_edges": 184,
  "latency_ms": 93,
  "answer_confidence": 0.88,
  "fallback_used": false
}
```

Do not log raw private user questions in production unless you have explicit permission. Store hashes or redacted text.

## Metrics

Expose Prometheus metrics:

```text
graphrag_query_latency_ms
graphrag_router_latency_ms
graphrag_graph_fetch_latency_ms
graphrag_answer_latency_ms
graphrag_retrieved_edges_count
graphrag_fallback_total
graphrag_router_top_score
graphrag_cache_hit_total
graphrag_cache_miss_total
graphrag_provider_error_total
```

## Caching

Cache:

1. Question embeddings for repeated queries.
2. Subgraph fetch results.
3. Traversal results for common entity/relation pairs.
4. LLM answer only if evidence hash is identical.

Cache key:

```text
cache_key = sha256(question_normalized + router_version + graph_snapshot_id)
```

## Fallback strategy

If router confidence is low:

```text
if top_score < threshold:
    use seed-node k-hop fallback
```

If graph store fails:

```text
return graceful error with request_id
```

If LLM fails:

```text
return extractive answer from triples
```

## Security

Minimum:

- API key or OAuth for admin endpoints.
- Rate limiting.
- Input size limits.
- No raw Cypher from user input.
- Parameterized queries for Neo4j.
- Secrets in environment variables or secret manager.
- Dataset and model artifact checksums.

## Versioning

Every answer should be reproducible from:

```text
graph_snapshot_id
subgraph_registry_version
embedding_model_version
graph_encoder_version
router_model_version
answer_generator_version
```

Include these in debug mode.

## Model registry

Track:

```text
model name
model type
dataset version
graph snapshot
training config
evaluation metrics
artifact path
created_at
promoted_to_prod flag
```

## Docker Compose services

Minimum services:

```yaml
services:
  api:
    build: .
    ports: ["8000:8000"]
  neo4j:
    image: neo4j:latest
    ports: ["7474:7474", "7687:7687"]
  qdrant:
    image: qdrant/qdrant:latest
    ports: ["6333:6333"]
  redis:
    image: redis:latest
    ports: ["6379:6379"]
```

## Production adapter composition

Runtime production composition should look like this:

```mermaid
flowchart TD
    API[API route] --> QS[QueryService]
    QS --> CE[CachedTextEmbedder]
    CE --> STE[SentenceTransformer/BGE Adapter]
    QS --> CR[CachedRouter]
    CR --> HR[HybridRouter]
    HR --> CLS[ClassifierRouter]
    HR --> VSR[VectorSimilarityRouter]
    VSR --> QD[QdrantVectorStore]
    QS --> CG[CachedGraphStore]
    CG --> N4J[Neo4jGraphStore]
    QS --> ANS[NoLLM or LLM Evidence Answerer]
    QS --> LOG[Structured Logger]
    QS --> MET[Prometheus Metrics]
```

## Runtime version fields

Every `/query` response in debug mode should include:

```json
{
  "versions": {
    "graph_snapshot_id": "graph_snapshot/metaqa/movie_kg/v1+8f12ac91",
    "subgraph_registry_id": "subgraph_registry/metaqa/hybrid/v3+0c91fa22",
    "question_embedder_id": "embedder/minilm_l6_v2/pinned_revision",
    "question_embeddings_id": "question_embeddings/metaqa/minilm/v1+d1f03a55",
    "subgraph_embeddings_id": "subgraph_embeddings/metaqa/rgcn/v2+71a4b028",
    "router_model_id": "router/metaqa/hybrid/v4+be19dd02",
    "vector_index_id": "vector_index/qdrant/metaqa/v1+102caa98",
    "answerer_id": "answerer/no_llm/v1"
  }
}
```

This is essential for reproducibility.

## Runtime cache invalidation

Use version IDs in every key. Example:

```text
route:{router_model_id}:{graph_snapshot_id}:{subgraph_registry_id}:{question_hash}:{top_k}
```

If you deploy a new router or graph snapshot, old routes naturally stop matching.

## Offline cache invalidation

Offline artifact cache should compare:

```text
input artifact IDs
+ config hash
+ code version
+ provider version
+ random seed
```

If any changes, generate a new artifact.

## Recommended artifact storage layout

```text
artifacts/
├── manifests/
├── graph_snapshots/
├── subgraph_registries/
├── question_embeddings/
├── graph_encoder_models/
├── node_embeddings/
├── subgraph_embeddings/
├── router_records/
├── router_models/
├── vector_indexes/
└── evaluation_reports/
```

## Observability for experiments

For every workflow run, log:

```json
{
  "run_id": "run_20260615_001",
  "workflow": "metaqa_router_mvp",
  "step": "train_router",
  "input_artifacts": ["router_records/...", "question_embeddings/..."],
  "output_artifacts": ["router/metaqa/hybrid/v4+..."],
  "cache_hit": false,
  "duration_ms": 123456,
  "metrics": {
    "train_loss": 0.0,
    "valid_top3_accuracy": 0.0
  }
}
```

This will make your final report stronger because every result can be traced.

# 04 Code Structure and Advanced Patterns

## Design goal

The project must be easy to modify. You should be able to replace the graph store, vector DB, embedding model, graph encoder, partitioner, or LLM without rewriting application services.

Use:

- Hexagonal architecture.
- Ports and adapters.
- Strategy pattern.
- Factory/registry pattern.
- Pipeline pattern.
- Decorator pattern for boundary expansion, caching, logging.
- Repository pattern for persisted subgraphs and model metadata.
- Unit of Work for graph write transactions.

## Recommended project structure

```text
src/latent_graphrag/
├── core/
│   ├── entities.py
│   ├── ports.py
│   ├── errors.py
│   └── types.py
├── application/
│   ├── ingest_service.py
│   ├── partition_service.py
│   ├── label_service.py
│   ├── train_graph_encoder_service.py
│   ├── train_router_service.py
│   ├── query_service.py
│   └── evaluation_service.py
├── adapters/
│   ├── datasets/
│   │   ├── metaqa.py
│   │   ├── kqapro.py
│   │   ├── lcquad.py
│   │   └── grailqa.py
│   ├── graph_store/
│   │   ├── networkx_store.py
│   │   └── neo4j_store.py
│   ├── vector_store/
│   │   ├── faiss_store.py
│   │   └── qdrant_store.py
│   ├── embeddings/
│   │   ├── sentence_transformers_embedder.py
│   │   ├── bge_embedder.py
│   │   └── openai_embedder.py
│   ├── partitioners/
│   │   ├── relation_slice.py
│   │   ├── k_hop_ego.py
│   │   ├── louvain.py
│   │   └── decorators.py
│   ├── graph_encoders/
│   │   ├── rgcn_gae.py
│   │   ├── node2vec_encoder.py
│   │   └── relation_histogram_encoder.py
│   ├── routers/
│   │   ├── mlp_classifier.py
│   │   ├── embedding_projector.py
│   │   └── hybrid_router.py
│   └── llm/
│       ├── no_llm_answerer.py
│       ├── openai_answerer.py
│       └── ollama_answerer.py
├── infra/
│   ├── config.py
│   ├── logging.py
│   ├── metrics.py
│   ├── registry.py
│   └── dependency_container.py
└── api/
    ├── main.py
    ├── routes_query.py
    └── routes_admin.py
```

## Core ports

```python
from typing import Protocol, Iterable, Sequence

class DatasetPort(Protocol):
    def triples(self) -> Iterable[KnowledgeTriple]: ...
    def questions(self, split: str) -> Iterable[QuestionExample]: ...

class GraphStorePort(Protocol):
    def upsert_triples(self, triples: Iterable[KnowledgeTriple]) -> None: ...
    def fetch_subgraph(self, subgraph_id: str) -> Subgraph: ...
    def k_hop(self, entity_id: str, hops: int) -> Subgraph: ...
    def find_paths(self, source: str, target: str, max_hops: int) -> list[Path]: ...

class SubgraphPartitionerPort(Protocol):
    def partition(self, graph: GraphSnapshot) -> Iterable[SubgraphRef]: ...

class TextEmbedderPort(Protocol):
    @property
    def dimension(self) -> int: ...
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...

class GraphEncoderPort(Protocol):
    def train(self, graph: GraphSnapshot) -> GraphEncoderArtifact: ...
    def encode_subgraphs(self, subgraphs: Sequence[SubgraphRef]) -> list[list[float]]: ...

class RouterPort(Protocol):
    def train(self, records: Sequence[RouterTrainingRecord]) -> RouterArtifact: ...
    def route(self, request: RouteRequest) -> list[RouteResult]: ...

class VectorStorePort(Protocol):
    def upsert(self, points: Sequence[VectorPoint]) -> None: ...
    def search(self, vector: list[float], top_k: int, filters: dict | None = None) -> list[VectorHit]: ...
```

## Dependency injection

Use a container to wire concrete adapters.

```python
container.register(GraphStorePort, Neo4jGraphStore(settings.neo4j))
container.register(VectorStorePort, QdrantVectorStore(settings.qdrant))
container.register(TextEmbedderPort, SentenceTransformerEmbedder(settings.embedding_model))
container.register(RouterPort, HybridRouter(...))
```

The application service receives ports, not concrete classes:

```python
class QueryService:
    def __init__(
        self,
        embedder: TextEmbedderPort,
        router: RouterPort,
        graph_store: GraphStorePort,
        answerer: AnswerGeneratorPort,
    ):
        self.embedder = embedder
        self.router = router
        self.graph_store = graph_store
        self.answerer = answerer
```

## Adapter registry pattern

```mermaid
flowchart TD
    Config[config.yaml] --> Factory[Provider Factory]
    Factory --> A[Dataset Adapter]
    Factory --> B[Graph Store Adapter]
    Factory --> C[Vector Store Adapter]
    Factory --> D[Embedder Adapter]
    Factory --> E[Router Adapter]
```

Example config:

```yaml
dataset:
  provider: metaqa
  path: data/raw/metaqa

graph_store:
  provider: neo4j
  uri: bolt://localhost:7687

vector_store:
  provider: qdrant
  url: http://localhost:6333

embedder:
  provider: sentence_transformers
  model_name: sentence-transformers/all-MiniLM-L6-v2

router:
  provider: hybrid
  classifier_weight: 0.55
  projector_weight: 0.30
```

## Decorator pattern examples

### Cached graph store

```python
class CachedGraphStore(GraphStorePort):
    def __init__(self, inner: GraphStorePort, cache: CachePort):
        self.inner = inner
        self.cache = cache

    def fetch_subgraph(self, subgraph_id: str) -> Subgraph:
        key = f"subgraph:{subgraph_id}"
        if cached := self.cache.get(key):
            return cached
        value = self.inner.fetch_subgraph(subgraph_id)
        self.cache.set(key, value, ttl=3600)
        return value
```

### Boundary expansion decorator

```python
class BoundaryExpansionPartitioner(SubgraphPartitionerPort):
    def __init__(self, inner: SubgraphPartitionerPort, graph_store: GraphStorePort, hops: int):
        self.inner = inner
        self.graph_store = graph_store
        self.hops = hops

    def partition(self, graph: GraphSnapshot) -> Iterable[SubgraphRef]:
        for sg in self.inner.partition(graph):
            yield self.graph_store.expand_subgraph(sg, hops=self.hops)
```

## Strategy pattern

Routing strategies:

```text
ClassifierRoutingStrategy
EmbeddingProjectionStrategy
EntityHintStrategy
HybridWeightedStrategy
FallbackFullGraphStrategy
```

At runtime:

```python
strategy = router_strategy_registry.get(settings.router.strategy)
results = strategy.route(route_request)
```

## Pipeline pattern

Offline pipeline should be a chain of typed steps:

```text
LoadDatasetStep
NormalizeTriplesStep
BuildGraphStep
PartitionGraphStep
TrainGraphEncoderStep
BuildLabelsStep
TrainRouterStep
EvaluateStep
PublishArtifactsStep
```

Every step should read/write versioned artifacts.

## Error handling

Create domain-specific errors:

```text
DatasetFormatError
GraphImportError
SubgraphNotFoundError
NoGoldPathFoundError
RouterModelNotLoadedError
ProviderUnavailableError
```

Do not throw random generic exceptions from deep adapters.

## Testing strategy

Unit tests:

- Dataset adapter parsing.
- Entity normalization.
- Relation normalization.
- Subgraph deduplication.
- Gold path overlap scoring.
- Router top-k output shape.

Integration tests:

- NetworkX graph store.
- Neo4j graph store using Docker.
- Qdrant upsert/search.
- Full query flow on tiny fixture graph.

Golden test fixture:

```text
Titanic -> directed_by -> James Cameron
Titanic -> starred_actor -> Leonardo DiCaprio
Leonardo DiCaprio -> born_in -> Los Angeles
```

Expected tests:

```text
Who directed Titanic? -> James Cameron
Where was the actor of Titanic born? -> Los Angeles
```

## Updated folder additions for product-grade experimentation

Add these modules:

```text
src/latent_graphrag/
├── core/
│   ├── versioning.py
│   └── workflow.py
├── application/
│   ├── workflow_runner.py
│   └── artifact_service.py
├── adapters/
│   ├── cache/
│   │   ├── in_memory_cache.py
│   │   └── redis_cache.py
│   ├── artifacts/
│   │   ├── local_artifact_store.py
│   │   └── manifest_store.py
│   └── registries/
│       ├── json_model_registry.py
│       └── mlflow_model_registry.py
├── infra/
│   ├── provider_factory.py
│   ├── dependency_container.py
│   └── config_loader.py
└── pipelines/
    ├── steps.py
    ├── workflow_runner.py
    └── cache_keys.py
```

## Artifact manifest pattern

Every expensive output must be a first-class artifact:

```python
@dataclass(frozen=True)
class ArtifactManifest:
    artifact_id: str
    artifact_type: str
    version: str
    created_at: str
    code_version: str
    config_hash: str
    content_hash: str
    depends_on: list[str]
    metrics: dict[str, float]
    path: str
```

Application services should pass artifact IDs, not anonymous file paths.

## Cache-as-decorator pattern

Do not put cache logic inside concrete providers.

```python
class CachedTextEmbedder(TextEmbedderPort):
    def __init__(self, inner: TextEmbedderPort, cache: CachePort, version: str):
        self.inner = inner
        self.cache = cache
        self.version = version

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        # Check per-text cache, call inner only for misses, then restore order.
        ...
```

The same pattern applies to graph stores and routers.

## Workflow step pattern

```python
class BuildSubgraphRegistryStep(WorkflowStepPort):
    name = "build_subgraph_registry"

    def input_signature(self, ctx: WorkflowContext) -> dict:
        return {
            "graph_snapshot_id": ctx.get_artifact_id("graph_snapshot"),
            "partitioning_config": ctx.config.partitioning,
            "code_version": ctx.code_version,
        }

    def run(self, ctx: WorkflowContext) -> StepResult:
        graph = ctx.graph_store.snapshot()
        refs = ctx.partition_service.partition(graph)
        artifact = ctx.artifact_store.write_jsonl("subgraph_registry", refs)
        return StepResult(outputs={"subgraph_registry": artifact})
```

The workflow runner can skip the step when the same signature already exists.

## Factory + registry pattern

```python
class ProviderFactory:
    def __init__(self):
        self._providers = {}

    def register(self, kind: str, name: str, builder):
        self._providers[(kind, name)] = builder

    def create(self, kind: str, cfg):
        key = (kind, cfg["provider"])
        if key not in self._providers:
            raise ProviderUnavailableError(f"No provider registered for {key}")
        return self._providers[key](cfg)
```

## Unit of Work pattern for graph writes

Use this for Neo4j imports so partial writes do not corrupt snapshots.

```python
class GraphUnitOfWork(Protocol):
    def __enter__(self): ...
    def __exit__(self, exc_type, exc, tb): ...
    def upsert_triples(self, triples: Iterable[KnowledgeTriple]) -> None: ...
    def commit(self) -> None: ...
```

NetworkX can fake this in memory. Neo4j should use transactions.

## Repository pattern for metadata

Keep metadata separate from heavy graph/vector stores.

```text
SubgraphRegistryRepository
ArtifactManifestRepository
ModelRegistryRepository
EvaluationReportRepository
```

This makes it easy to show debug info in the UI without querying the full graph.

## Coding standards

- No concrete provider imports in `core/` or `application/`.
- No global clients.
- No hidden environment reads inside business logic.
- Every adapter has a small integration test.
- Every workflow step has an input signature.
- Every artifact write is atomic: write temp file, checksum, then rename.
- Every model/vector index is tied to a manifest.
- Every public method returns typed domain objects, not raw provider responses.

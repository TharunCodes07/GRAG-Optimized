# 08 Adapters, Workflow Plug-and-Play, Versioning, and Caching

This document is the most important engineering document in the project. The product must not become a hard-coded research script. Every major dependency and every major workflow stage must be replaceable.

## Non-negotiable engineering rule

Application services must depend only on **ports**, never on concrete tools.

Bad:

```python
from neo4j import GraphDatabase
from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer
```

inside query/training business logic.

Good:

```python
class QueryService:
    def __init__(
        self,
        embedder: TextEmbedderPort,
        router: RouterPort,
        graph_store: GraphStorePort,
        answerer: AnswerGeneratorPort,
        cache: CachePort,
    ):
        ...
```

Concrete libraries are allowed only inside adapters.

## Adapter boundary map

```mermaid
flowchart TD
    subgraph Domain[Core domain]
        E[Entities]
        P[Ports / protocols]
        V[Version metadata]
    end

    subgraph App[Application services]
        QS[QueryService]
        IS[IngestService]
        PS[PartitionService]
        LS[LabelService]
        TS[TrainRouterService]
        ES[EvaluationService]
        WF[WorkflowRunner]
    end

    subgraph Providers[Replaceable adapters]
        DS[Dataset adapters]
        GS[Graph store adapters]
        VS[Vector store adapters]
        TE[Text embedder adapters]
        GE[Graph encoder adapters]
        PT[Partitioner adapters]
        RT[Router adapters]
        AG[Answer generator adapters]
        CA[Cache adapters]
        AR[Artifact store adapters]
        MR[Model registry adapters]
    end

    Domain --> App
    App --> P
    Providers --> P
```

## Mandatory ports

| Port | Purpose | Local adapter | Product adapter | Possible future adapter |
|---|---|---|---|---|
| `DatasetPort` | Load triples and QA examples | MetaQA files | KQA Pro files | Hugging Face dataset |
| `GraphStorePort` | Store/fetch graph and subgraphs | NetworkX | Neo4j | Memgraph, Neptune |
| `VectorStorePort` | Store/search embeddings | FAISS | Qdrant | Milvus, Weaviate, pgvector |
| `TextEmbedderPort` | Convert question text to vectors | SentenceTransformers | BGE/E5/OpenAI-compatible | domain fine-tuned encoder |
| `GraphEncoderPort` | Train/serve graph embeddings | Node2Vec fallback | R-GCN GAE | ComplEx, RotatE, GraphSAGE |
| `SubgraphPartitionerPort` | Produce subgraph refs | relation slice | Louvain/k-hop hybrid | learned pooling |
| `RouterPort` | Route query to subgraphs | classifier | hybrid router | GNN/transformer router |
| `AnswerGeneratorPort` | Generate final answer | no-LLM exact | LLM evidence answerer | tool-calling answerer |
| `CachePort` | Avoid recomputation | in-memory | Redis | disk cache |
| `ArtifactStorePort` | Store versioned files | local folder | S3/MinIO | MLflow artifacts |
| `ModelRegistryPort` | Track active versions | JSON file | MLflow | custom DB table |
| `WorkflowStepPort` | Run experiment steps | Python step | worker job | Airflow/Prefect step |

## Provider factory pattern

The config decides providers. Code should not.

```yaml
graph_store:
  provider: neo4j
  uri: bolt://localhost:7687

vector_store:
  provider: qdrant
  url: http://localhost:6333

embedder:
  provider: sentence_transformers
  model_name: sentence-transformers/all-MiniLM-L6-v2
```

The factory maps provider names to constructors.

```python
factory.register("graph_store", "networkx", lambda cfg: NetworkXGraphStore(cfg))
factory.register("graph_store", "neo4j", lambda cfg: Neo4jGraphStore(cfg))
factory.register("vector_store", "faiss", lambda cfg: FaissVectorStore(cfg))
factory.register("vector_store", "qdrant", lambda cfg: QdrantVectorStore(cfg))
```

Then the workflow asks for:

```python
graph_store = factory.create("graph_store", cfg.graph_store)
```

No workflow step should directly instantiate Neo4j/Qdrant/SentenceTransformer.

## Workflow plug-and-play layer

Experiments should be configurable as a pipeline DAG.

Example workflow:

```yaml
workflow:
  name: metaqa_router_v1
  graph_snapshot_id: auto
  steps:
    - id: ingest
      uses: ingest_dataset
      inputs: [raw_dataset]
      outputs: [graph_snapshot]
      cache_policy: content_hash

    - id: partition
      uses: build_subgraph_registry
      inputs: [graph_snapshot]
      outputs: [subgraph_registry]
      cache_policy: content_hash
      params:
        partitioners: [relation_slice, k_hop_ego, louvain]
        boundary_hops: 1

    - id: encode_text
      uses: encode_questions
      inputs: [questions, text_embedder_version]
      outputs: [question_embeddings]
      cache_policy: content_hash

    - id: encode_graph
      uses: train_graph_encoder
      inputs: [graph_snapshot, graph_encoder_config]
      outputs: [node_embeddings, subgraph_embeddings]
      cache_policy: code_and_data_hash

    - id: labels
      uses: build_gold_labels
      inputs: [questions, graph_snapshot, subgraph_registry]
      outputs: [router_records]
      cache_policy: content_hash

    - id: train_router
      uses: train_router
      inputs: [router_records, question_embeddings, subgraph_embeddings]
      outputs: [router_model]
      cache_policy: code_and_data_hash

    - id: evaluate
      uses: evaluate_router
      inputs: [router_model, test_records]
      outputs: [evaluation_report]
      cache_policy: never
```

The goal is simple: to test a new partitioner, change only the workflow config.

## Workflow runner pattern

```mermaid
flowchart LR
    Config[Experiment config] --> Planner[Workflow planner]
    Planner --> Resolver[Artifact resolver]
    Resolver --> Cache{Cached output valid?}
    Cache -- yes --> Load[Load artifact]
    Cache -- no --> Run[Run step]
    Run --> Store[Store versioned artifact]
    Load --> Next[Next step]
    Store --> Next
```

Each step has the same shape:

```python
class WorkflowStepPort(Protocol):
    name: str
    def input_signature(self, ctx: WorkflowContext) -> dict: ...
    def run(self, ctx: WorkflowContext) -> StepResult: ...
```

`input_signature()` is used to generate deterministic cache keys.

## Version everything that affects outputs

Do not version only models. Version all expensive and reproducibility-critical artifacts.

| Artifact | Version input must include |
|---|---|
| Raw dataset pointer | dataset name, source URL, checksum, download date |
| Normalized triples | raw dataset checksum, normalization code version |
| Graph snapshot | normalized triples hash, schema version |
| Subgraph registry | graph snapshot ID, partitioner names, partitioner params, code version |
| Question embeddings | text model name, model revision, pooling mode, normalization, question text hash |
| Graph encoder | graph snapshot ID, model type, hyperparameters, random seed, code version |
| Node embeddings | graph encoder artifact ID, graph snapshot ID |
| Subgraph embeddings | node embedding ID, pooling config, subgraph registry ID |
| Router records | dataset split, gold path strategy, label scoring config, registry ID |
| Router model | router records ID, question embedding ID, subgraph embedding ID, training config |
| Vector index | vector collection name, embedding artifact ID, vector store type, index params |
| Evaluation report | router version, test split, graph snapshot, answerer version |

## Version ID format

Use stable, readable IDs:

```text
{artifact_type}/{dataset}/{name}/{semantic_version}+{short_hash}
```

Examples:

```text
graph_snapshot/metaqa/movie_kg/v1+8f12ac91
subgraph_registry/metaqa/hybrid_louvain_ego/v3+0c91fa22
question_embeddings/metaqa/minilm_l6_v2/v1+d1f03a55
subgraph_embeddings/metaqa/rgcn_pool_v2/v2+71a4b028
router/metaqa/hybrid_router/v4+be19dd02
```

## Artifact manifest

Every artifact directory must contain `manifest.json`.

```json
{
  "artifact_id": "router/metaqa/hybrid_router/v4+be19dd02",
  "artifact_type": "router_model",
  "created_at": "2026-06-15T00:00:00Z",
  "code_version": "git:abc1234",
  "dataset_version": "metaqa/v1",
  "depends_on": [
    "router_records/metaqa/v3+91cd0012",
    "question_embeddings/metaqa/minilm/v1+d1f03a55",
    "subgraph_embeddings/metaqa/rgcn/v2+71a4b028"
  ],
  "config_hash": "sha256:...",
  "metrics": {
    "routing_top3_accuracy": 0.0,
    "gold_path_coverage_at_3": 0.0
  }
}
```

## Caching strategy

Caching must be deterministic and invalidated safely.

### Cache levels

| Level | What to cache | Store | Invalidated by |
|---|---|---|---|
| L1 runtime memory | hot subgraphs, recent query embeddings | process memory | TTL / process restart |
| L2 runtime shared | repeated question embeddings, graph fetch, traversal | Redis | graph/router/embedder version change |
| L3 offline artifacts | normalized data, embeddings, labels, models | artifact store | content/code/config hash change |
| L4 vector index | subgraph embedding ANN index | Qdrant/FAISS | embedding artifact version change |

### Runtime cache keys

Question embedding cache:

```text
qemb:{embedder_version}:{sha256(normalized_question)}
```

Route cache:

```text
route:{router_version}:{embedder_version}:{graph_snapshot_id}:{top_k}:{sha256(normalized_question)}
```

Subgraph fetch cache:

```text
subgraph:{graph_snapshot_id}:{subgraph_registry_version}:{subgraph_id}
```

Traversal cache:

```text
trav:{graph_snapshot_id}:{subgraph_registry_version}:{subgraph_ids_hash}:{intent_hash}
```

Answer cache:

```text
answer:{answerer_version}:{evidence_hash}:{question_hash}
```

Do **not** cache final answers if the evidence changes.

## Cache safety rules

1. Cache question embeddings aggressively.
2. Cache subgraph fetch results aggressively.
3. Cache traversal only with graph snapshot and subgraph registry IDs.
4. Cache final LLM answer only when evidence hash is identical.
5. Never reuse a vector index across different embedding model versions.
6. Never reuse router labels after changing partitioner settings.
7. Never overwrite an artifact path in-place; create a new version.

## Decorator stack

Adapters should be wrapped using decorators instead of mixing concerns.

```mermaid
flowchart LR
    App[Application Service] --> Obs[Observed Adapter]
    Obs --> Cached[Cached Adapter]
    Cached --> Retried[Retry Adapter]
    Retried --> Concrete[Concrete Provider Adapter]
```

Example:

```python
graph_store = Neo4jGraphStore(cfg)
graph_store = RetryingGraphStore(graph_store, retry_policy)
graph_store = CachedGraphStore(graph_store, cache)
graph_store = ObservedGraphStore(graph_store, metrics, logger)
```

This is cleaner than putting cache, logging, retries, and Neo4j code inside one class.

## Experiment matrix

Your workflow must support running controlled experiments:

| Experiment | Change only this config |
|---|---|
| Relation-slice vs ego subgraphs | `partitioning.enabled` |
| 1-hop vs 2-hop boundary | `partitioning.boundary_hops` |
| MiniLM vs BGE | `embedder.model_name` |
| Classifier vs projector | `router.provider` |
| FAISS vs Qdrant | `vector_store.provider` |
| NetworkX vs Neo4j | `graph_store.provider` |
| No-LLM vs LLM answerer | `answerer.provider` |

If an experiment requires editing core business logic, the architecture is wrong.

## Minimum production-grade checklist

Before calling the product build clean:

- [ ] All providers are created by factory/registry.
- [ ] Application layer imports only core ports and domain entities.
- [ ] Every expensive step writes a manifest.
- [ ] Every artifact has a deterministic dependency list.
- [ ] Every cache key includes version IDs.
- [ ] Every experiment can be reproduced from one YAML file.
- [ ] Graph store can switch from NetworkX to Neo4j without changing `QueryService`.
- [ ] Vector store can switch from FAISS to Qdrant without changing `RouterService`.
- [ ] Router can switch from classifier to hybrid without changing API routes.
- [ ] Logs contain graph/model/version IDs for each answer.

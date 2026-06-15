# 01 Architecture

## High-level system

```mermaid
flowchart TD
    U[User Question] --> API[Query API]
    API --> QP[Question Processing]
    QP --> EL[Entity Linker Adapter]
    QP --> TE[Text Embedding Adapter]
    TE --> R[Router Service]
    EL --> R
    R --> VS[Vector Store / Router Index]
    R --> SR[Top-k Subgraph IDs]
    SR --> GS[Graph Store Adapter]
    GS --> TR[Local Traversal Service]
    TR --> CC[Context Composer]
    CC --> ANS[Answer Service]
    ANS --> U

    subgraph Offline Pipeline
        DS[Dataset Adapter] --> KG[Graph Builder]
        KG --> PART[Subgraph Partitioner]
        PART --> REG[Subgraph Registry]
        KG --> GE[Graph Encoder Trainer]
        GE --> SGEMB[Subgraph Embeddings]
        DS --> GL[Gold Label Builder]
        GL --> RT[Router Trainer]
        SGEMB --> RT
        RT --> RM[Router Model]
        REG --> GS
        SGEMB --> VS
    end

    RM --> R
```

## Data plane vs control plane

### Data plane

Handles high-volume runtime requests:

```text
question -> router -> subgraph retrieval -> traversal -> context -> answer
```

### Control plane

Handles offline or scheduled work:

```text
import data -> build graph -> partition -> train -> evaluate -> publish models
```

Separate them because training jobs should never block user query latency.

## Runtime query sequence

```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI Query API
    participant QP as QuestionProcessor
    participant TE as TextEmbedder
    participant Router as SubgraphRouter
    participant Vec as VectorStore
    participant Graph as GraphStore
    participant Trav as Traverser
    participant LLM as AnswerGenerator

    User->>API: Ask question
    API->>QP: normalize + extract entities
    QP->>TE: embed question
    TE-->>QP: query vector
    QP->>Router: route(question vector, entity hints)
    Router->>Vec: optional ANN lookup over subgraph embeddings
    Vec-->>Router: candidate subgraphs
    Router-->>API: top-k subgraph IDs + scores
    API->>Graph: fetch original subgraphs
    Graph-->>API: nodes + edges + metadata
    API->>Trav: local traversal over selected subgraphs
    Trav-->>API: candidate answer triples
    API->>LLM: answer from grounded triples
    LLM-->>API: final answer + evidence
    API-->>User: answer
```

## Offline training pipeline

```mermaid
flowchart LR
    A[Download Dataset] --> B[Dataset Adapter]
    B --> C[Normalize Triples]
    C --> D[Build KG]
    D --> E[Partition Graph]
    E --> F[Subgraph Registry]
    D --> G[Train R-GCN GAE]
    G --> H[Node Embeddings]
    H --> I[Pool Subgraph Embeddings]
    B --> J[Parse QA Supervision]
    J --> K[Map Gold Path to Subgraph]
    K --> L[Training Records]
    I --> L
    L --> M[Train MLP Router]
    M --> N[Evaluate Routing]
    N --> O[Publish Model Version]
```

## Internal domain model

```mermaid
classDiagram
    class KnowledgeTriple {
        +str subject
        +str relation
        +str object
        +dict properties
    }

    class SubgraphRef {
        +str id
        +str type
        +list node_ids
        +list edge_ids
        +dict metadata
    }

    class QuestionExample {
        +str id
        +str question
        +list answers
        +list gold_triples
        +dict program
    }

    class RouteResult {
        +str subgraph_id
        +float score
        +str router_name
        +dict debug
    }

    class AnswerEvidence {
        +str answer
        +list triples
        +list subgraph_ids
        +float confidence
    }

    KnowledgeTriple --> SubgraphRef
    QuestionExample --> KnowledgeTriple
    RouteResult --> SubgraphRef
    AnswerEvidence --> KnowledgeTriple
```

## Ports and adapters architecture

Use hexagonal architecture.

```mermaid
flowchart TD
    subgraph Core[Core Domain + Use Cases]
        P1[DatasetPort]
        P2[GraphStorePort]
        P3[VectorStorePort]
        P4[TextEmbedderPort]
        P5[GraphEncoderPort]
        P6[SubgraphPartitionerPort]
        P7[RouterPort]
        P8[AnswerGeneratorPort]
    end

    subgraph Adapters
        A1[MetaQAAdapter]
        A2[KQAProAdapter]
        A3[Neo4jGraphStore]
        A4[NetworkXGraphStore]
        A5[QdrantVectorStore]
        A6[FaissVectorStore]
        A7[SentenceTransformerEmbedder]
        A8[RGCNGraphEncoder]
        A9[LouvainPartitioner]
        A10[MLPClassifierRouter]
        A11[EmbeddingProjectorRouter]
        A12[OpenAI/Ollama/NoLLM Answerers]
    end

    A1 --> P1
    A2 --> P1
    A3 --> P2
    A4 --> P2
    A5 --> P3
    A6 --> P3
    A7 --> P4
    A8 --> P5
    A9 --> P6
    A10 --> P7
    A11 --> P7
    A12 --> P8
```

## Why this architecture is product-grade

The application layer never directly imports Neo4j, Qdrant, PyG, OpenAI, or dataset-specific code. It depends only on ports.

That means you can swap:

```text
Neo4j -> NetworkX
Qdrant -> FAISS
MiniLM -> BGE/E5
R-GCN -> Node2Vec/ComplEx
MetaQA -> KQA Pro
MLP router -> GNN router
```

without changing query orchestration.

## Fine-grained subgraph registry

Each subgraph should be stored with metadata:

```json
{
  "subgraph_id": "sg_movie_actor_00042",
  "type": "relation_slice+entity_boundary",
  "community_id": 17,
  "node_count": 184,
  "edge_count": 392,
  "relations": ["acted_in", "starred_actors", "directed_by"],
  "seed_entities": ["Titanic", "Leonardo DiCaprio"],
  "boundary_hops": 1,
  "embedding_version": "rgcn_gae_v3",
  "graph_snapshot_id": "kg_2026_06_15",
  "quality": {
    "conductance": 0.21,
    "gold_path_coverage": 0.94
  }
}
```

This registry is the backbone of fine-grained product behavior.

## Adapter-first runtime architecture

The runtime must never know whether the graph is coming from NetworkX, Neo4j, Memgraph, or another graph database.

```mermaid
flowchart TD
    API[FastAPI route] --> QS[QueryService]
    QS --> EPort[TextEmbedderPort]
    QS --> RPort[RouterPort]
    QS --> GPort[GraphStorePort]
    QS --> APort[AnswerGeneratorPort]
    QS --> CPort[CachePort]

    EPort -.implemented by.-> E1[SentenceTransformerEmbedder]
    EPort -.implemented by.-> E2[BGEEmbedder]
    EPort -.implemented by.-> E3[OpenAICompatibleEmbedder]

    RPort -.implemented by.-> R1[MLPClassifierRouter]
    RPort -.implemented by.-> R2[EmbeddingProjectorRouter]
    RPort -.implemented by.-> R3[HybridRouter]

    GPort -.implemented by.-> G1[NetworkXGraphStore]
    GPort -.implemented by.-> G2[Neo4jGraphStore]

    APort -.implemented by.-> A1[NoLLMAnswerer]
    APort -.implemented by.-> A2[LLMEvidenceAnswerer]

    CPort -.implemented by.-> C1[InMemoryCache]
    CPort -.implemented by.-> C2[RedisCache]
```

## Config-driven workflow architecture

Research experimentation should happen by editing YAML, not rewriting services.

```mermaid
flowchart TD
    CFG[Experiment YAML] --> WF[WorkflowRunner]
    WF --> StepFactory[Workflow Step Registry]
    StepFactory --> S1[IngestStep]
    StepFactory --> S2[PartitionStep]
    StepFactory --> S3[LabelStep]
    StepFactory --> S4[EncodeQuestionStep]
    StepFactory --> S5[TrainGraphEncoderStep]
    StepFactory --> S6[EncodeSubgraphStep]
    StepFactory --> S7[TrainRouterStep]
    StepFactory --> S8[EvaluateStep]

    WF --> AR[ArtifactStorePort]
    WF --> CR[CachePort]
    WF --> MR[ModelRegistryPort]

    AR --> Disk[LocalArtifactStore]
    AR --> S3[S3/MinIOArtifactStore]
    MR --> JSON[JsonModelRegistry]
    MR --> MLflow[MLflowModelRegistry]
```

## Clean provider switching

Provider selection belongs in `infra/provider_factory.py`.

Bad service code:

```python
if cfg.graph_store.provider == "neo4j":
    graph_store = Neo4jGraphStore(...)
else:
    graph_store = NetworkXGraphStore(...)
```

Good service code:

```python
graph_store = provider_factory.create("graph_store", cfg.graph_store)
query_service = QueryService(embedder, router, graph_store, answerer, cache)
```

This makes the application layer stable while experiments change.

## Versioned artifact flow

```mermaid
flowchart LR
    Raw[Raw dataset] --> N[Normalized triples]
    N --> G[Graph snapshot]
    G --> SG[Subgraph registry]
    G --> GE[Graph encoder artifact]
    GE --> NE[Node embeddings]
    NE --> SE[Subgraph embeddings]
    Raw --> Q[Questions]
    Q --> QE[Question embeddings]
    Q --> L[Router labels]
    SG --> L
    QE --> RM[Router model]
    SE --> RM
    L --> RM
    SE --> VI[Vector index]
    RM --> EV[Evaluation report]
    VI --> EV
```

Each box is a stored artifact with a manifest and dependency list. If one dependency changes, only downstream artifacts are invalidated.

## Runtime cache flow

```mermaid
sequenceDiagram
    participant API as Query API
    participant Cache as CachePort
    participant Embed as TextEmbedderPort
    participant Router as RouterPort
    participant Graph as GraphStorePort
    participant Ans as AnswerGeneratorPort

    API->>Cache: get qemb:{embedder}:{question_hash}
    alt embedding cached
        Cache-->>API: question vector
    else missing
        API->>Embed: embed(question)
        Embed-->>API: question vector
        API->>Cache: set embedding
    end

    API->>Cache: get route:{router}:{graph}:{question_hash}
    alt route cached
        Cache-->>API: route results
    else missing
        API->>Router: route(vector)
        Router-->>API: top-k subgraphs
        API->>Cache: set route results
    end

    API->>Cache: get subgraph:{graph_snapshot}:{registry}:{id}
    alt subgraph cached
        Cache-->>API: subgraph
    else missing
        API->>Graph: fetch_subgraph(id)
        Graph-->>API: original triples
        API->>Cache: set subgraph
    end

    API->>Ans: answer(question, evidence)
    Ans-->>API: grounded answer
```

## Workflow modification examples

### Experiment 1: no graph encoder

Use only text classifier:

```yaml
router:
  provider: classifier

graph_encoder:
  enabled: false
```

### Experiment 2: Qdrant product mode

```yaml
vector_store:
  provider: qdrant
  url: http://localhost:6333
```

### Experiment 3: different partitioning

```yaml
partitioning:
  enabled: [relation_slice, k_hop_ego]
  boundary_hops: 0
```

Only the config changes. The service code remains unchanged.

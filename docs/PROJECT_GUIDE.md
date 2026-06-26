# Project Guide

This project implements a fine-grained latent subgraph router for GraphRAG.
The main idea is simple: instead of sending a whole k-hop graph neighborhood to
the answerer, the system learns which smaller subgraphs are likely to contain
the evidence for a question.

The folder `latent-subgraph-router-blueprint/` is the design reference. The root
project is the working implementation.

## Mental Model

```mermaid
flowchart LR
    Q[Question] --> E[Question embedding]
    E --> R[Subgraph router]
    R --> S[Top-k subgraphs]
    S --> G[Fetch evidence triples]
    G --> A[Grounded answer]
```

The router is the important part. It can be rule-based, vector-only, a trained
classifier, an embedding projector, or a weighted hybrid of multiple signals.

## Offline Workflow

The local workflow is implemented in `src/latent_graphrag/cli/workflow_support.py`
and driven by `configs/workflow_metaqa_mvp.yaml`.

```mermaid
flowchart TD
    I[ingest] --> P[partition]
    I --> Q[encode_questions]
    P --> L[label]
    I --> G[train_graph_encoder]
    P --> G
    G --> S[encode_subgraphs]
    P --> S
    S --> V[build_vector_index]
    L --> T[train_router]
    Q --> T
    S --> T
    T --> E[evaluate]
    V --> E
    E --> M[publish]
```

| Step                  | What It Does                                                               | Main Output                                             |
| --------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------- |
| `ingest`              | Loads dataset triples/questions and writes a graph snapshot.               | `graph_snapshot`                                        |
| `partition`           | Builds relation-slice, ego, and optional community subgraphs.              | `subgraph_registry`                                     |
| `label`               | Maps questions to positive subgraphs using gold triples or graph paths.    | `router_records`                                        |
| `encode_questions`    | Embeds question text.                                                      | `question_embeddings`                                   |
| `train_graph_encoder` | Trains deterministic graph features or R-GCN and pools subgraph vectors.   | `graph_encoder_model`, `subgraph_graph_embeddings`      |
| `encode_subgraphs`    | Writes text subgraph embeddings and ensures graph embeddings exist.        | `subgraph_text_embeddings`, `subgraph_graph_embeddings` |
| `build_vector_index`  | Upserts graph-space subgraph embeddings into FAISS/Qdrant/in-memory store. | `vector_index`                                          |
| `train_router`        | Trains classifier and projector routers, then builds the hybrid router.    | `router_models`                                         |
| `evaluate`            | Measures classifier, projector, and hybrid routing metrics.                | `evaluation_reports`                                    |
| `publish`             | Registers the hybrid router manifest under a model-registry stage.         | `published_model_version`                               |

Run the full local workflow:

```powershell
$env:PYTHONPATH = "src"
python -m latent_graphrag.cli.run_workflow `
  --workflow configs/workflow_metaqa_mvp.yaml `
  --config configs/fixture_local.yaml
```

Run one step:

```powershell
python -m latent_graphrag.cli.run_step `
  --workflow configs/workflow_metaqa_mvp.yaml `
  --config configs/fixture_local.yaml `
  --step train_router
```

## Runtime Query Flow

The runtime is assembled in `src/latent_graphrag/infra/runtime.py`. Provider
selection comes from YAML config, so the application services do not need to
know whether the graph store is NetworkX or Neo4j, or whether the vector store
is local FAISS or Qdrant.

```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI
    participant QS as QueryService
    participant Emb as TextEmbedder
    participant Router
    participant Graph as GraphStore
    participant Ans as Answerer

    Client->>API: POST /api/v1/query
    API->>QS: ask(question, top_k)
    QS->>Emb: embed question
    Emb-->>QS: vector
    QS->>Router: route(vector, filters)
    Router-->>QS: top-k subgraph ids
    QS->>Graph: fetch selected subgraphs
    Graph-->>QS: original triples
    QS->>Ans: answer from evidence only
    Ans-->>QS: answer + confidence
    QS-->>API: answer, evidence, debug data
    API-->>Client: JSON response
```

Supported runtime router providers:

| Provider                            | Current Behavior                                                                        |
| ----------------------------------- | --------------------------------------------------------------------------------------- |
| `rule_based`                        | Uses entity/relation overlap against local subgraphs.                                   |
| `vector` / `vector_similarity`      | Embeds subgraph text at runtime and searches the vector store.                          |
| `trained` / `router_model`          | Loads a pickled trained router from manifest, artifact ID, or registry stage.           |
| `classifier` / `mlp_classifier`     | Loads a trained classifier router artifact.                                             |
| `projector` / `embedding_projector` | Loads a trained embedding projector router artifact.                                    |
| `hybrid`                            | Combines optional classifier/projector artifacts with entity and relation hint routers. |

## Hybrid Router

The blueprint target is a hybrid router that fuses learned and symbolic signals.
That is now implemented in the local workflow and runtime.

```mermaid
flowchart LR
    QE[Question embedding] --> C[Classifier router]
    QE --> P[Embedding projector]
    QT[Question text/entities] --> EH[Entity hint]
    QT --> RH[Relation hint]
    C --> H[Weighted score fusion]
    P --> H
    EH --> H
    RH --> H
    H --> K[Top-k subgraphs]
```

Default smoke weights:

```yaml
router:
  provider: hybrid
  weights:
    classifier: 0.55
    projector: 0.30
    entity_hint: 0.10
    relation_hint: 0.05
```

## Storage And Adapters

The implementation follows the blueprint's port/adapter shape.

```mermaid
flowchart TD
    App[Application services] --> Ports[Core ports]
    Ports --> Dataset[Fixture / MetaQA]
    Ports --> Graph[NetworkX / Neo4j]
    Ports --> Vector[In-memory / FAISS / Qdrant]
    Ports --> Embed[Hashing / SentenceTransformers / OpenAI-compatible]
    Ports --> Cache[In-memory / Redis]
    Ports --> Answer[No-LLM / OpenAI Responses]
    Ports --> Artifacts[Local artifact store / JSON registry]
```

What this means in practice:

- Local development can run without Neo4j, Qdrant, Redis, or OpenAI.
- Product-mode config can switch to Neo4j, Qdrant, and Redis.
- The core query, labeling, training, and evaluation services stay provider-neutral.

## Main Commands

Validate tests:

```powershell
python -m pytest -q
```

Check MetaQA layout:

```powershell
$env:PYTHONPATH = "src"
python -m latent_graphrag.cli.download_metaqa --root data/raw/metaqa --check-only
```

Run the API:

```powershell
$env:PYTHONPATH = "src"
$env:LATENT_GRAPHRAG_CONFIG = "configs/fixture_local.yaml"
uvicorn latent_graphrag.api.main:app --reload
```

Query the API:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d "{\"question\":\"Who directed Titanic?\",\"top_k\":3}"
```

## What To Read Next

- `docs/ARCHITECTURE.md`: trainable components, architecture, and what file changes affect.
- `docs/IMPLEMENTATION_STATUS.md`: checkboxed done/left report.
- `docs/RGCN_TRAINING.md`: graph encoder and router training pipeline.
- `configs/fixture_local.yaml`: smallest working local config.
- `configs/metaqa_smoke.yaml`: capped MetaQA smoke config.
- `configs/product_docker.yaml`: Neo4j/Qdrant/Redis product-mode config.

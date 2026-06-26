# Architecture And Trainable Parts

This document explains the moving parts in plain terms, especially the R-GCN
graph encoder and the MLP router.

## Short Answer

Yes, both are implemented and trainable.

| Component                      | Done? |               Trainable? | What It Learns                                                             |
| ------------------------------ | ----: | -----------------------: | -------------------------------------------------------------------------- |
| R-GCN + DistMult graph encoder |   Yes |                      Yes | Entity/node embeddings from graph triples, then subgraph embeddings.       |
| MLP classifier router          |   Yes |                      Yes | A mapping from question embeddings to positive subgraph IDs.               |
| Embedding projector router     |   Yes |                      Yes | A mapping from question embeddings into graph-subgraph embedding space.    |
| Hybrid router                  |   Yes | Built from trained parts | A weighted mix of classifier, projector, entity hints, and relation hints. |

The R-GCN is not itself the router. It creates graph-space subgraph vectors.
The MLP is a router. In the full workflow, the hybrid router uses the MLP plus
the projector and hint routers.

## Simple Architecture

```mermaid
flowchart TD
    API[API / CLI] --> Infra[Runtime and provider factory]
    Infra --> App[Application services]
    App --> Ports[Core ports and entities]
    Ports --> Adapters[Concrete adapters]

    Adapters --> Data[Fixture / MetaQA]
    Adapters --> Graph[NetworkX / Neo4j]
    Adapters --> Vector[In-memory / FAISS / Qdrant]
    Adapters --> Embed[Hashing / SentenceTransformers / OpenAI]
    Adapters --> Cache[In-memory / Redis]
    Adapters --> Models[Graph encoders and routers]
```

The important rule is: application services depend on ports, not concrete tools.
That is why the same workflow can use local adapters for development and product
adapters later.

## How Training Works

```mermaid
flowchart TD
    D[Dataset triples and questions] --> I[ingest]
    I --> P[partition graph into subgraphs]
    P --> L[label questions with positive subgraphs]
    I --> QE[encode question text]
    I --> GE[train graph encoder]
    P --> GE
    GE --> SE[subgraph graph embeddings]
    QE --> MLP[train MLP router]
    L --> MLP
    QE --> PROJ[train projector router]
    L --> PROJ
    SE --> PROJ
    MLP --> HY[build hybrid router]
    PROJ --> HY
    P --> HINTS[entity and relation hint routers]
    HINTS --> HY
    HY --> E[evaluate and publish]
```

## R-GCN Graph Encoder

The R-GCN trains from graph triples only.

Input:

```text
Titanic --directed_by--> James Cameron
Titanic --starred_actor--> Leonardo DiCaprio
...
```

Training:

- Converts entities and relations to numeric IDs.
- Runs R-GCN message passing over directed and inverse edges.
- Uses DistMult scoring to separate real triples from corrupted negative triples.
- Saves trained node embeddings and relation embeddings.
- Pools node embeddings inside each subgraph to create one vector per subgraph.

Output artifacts:

```text
graph_encoder_models/...
subgraph_embeddings/...
```

Train just the graph encoder:

```powershell
$env:PYTHONPATH = "src"
python -m latent_graphrag.cli.run_step `
  --workflow configs/workflow_metaqa_mvp.yaml `
  --config configs/fixture_rgcn.yaml `
  --step train_graph_encoder
```

Use R-GCN in config:

```yaml
graph_encoder:
  provider: rgcn
  embedding_dim: 64
  hidden_dim: 64
  epochs: 5
  device: auto
```

## R-GCN Block Design

The implemented R-GCN model is `RGCNDistMultModel`.

```mermaid
flowchart TD
    T[Graph triples] --> ID[Entity and relation ID mapping]
    ID --> NE[Node embedding table]
    ID --> EDGE[Message edges with inverse edges]
    NE --> L1[R-GCN layer 1]
    EDGE --> L1
    L1 --> RELU[ReLU]
    RELU --> DROP[Dropout]
    DROP --> L2[R-GCN layer 2]
    EDGE --> L2
    L2 --> Z[Node embeddings]
    Z --> DEC[DistMult decoder]
    ID --> RE[Relation embedding table]
    RE --> DEC
    DEC --> LOSS[BCE loss against real and corrupted triples]
```

Inside each R-GCN layer:

```mermaid
flowchart LR
    X[Input node vectors] --> MSG[Relation-specific message weights]
    MSG --> AGG[Destination aggregation]
    AGG --> NORM[Degree normalization]
    X --> LOOP[Self-loop linear layer]
    NORM --> SUM[Add self-loop and bias]
    LOOP --> SUM
    SUM --> OUT[Output node vectors]
```

Concrete blocks:

| Block                    | Code Shape                         | Purpose                                    |
| ------------------------ | ---------------------------------- | ------------------------------------------ |
| Node embedding table     | `node_count x embedding_dim`       | Initial learnable vector for every entity. |
| Message graph            | original edges + inverse edges     | Lets information flow both directions.     |
| R-GCN layer 1            | `embedding_dim -> hidden_dim`      | Relation-aware message passing.            |
| Activation/dropout       | ReLU + configured dropout          | Adds non-linearity and regularization.     |
| R-GCN layer 2            | `hidden_dim -> embedding_dim`      | Produces final node vectors.               |
| Relation embedding table | `relation_count x embedding_dim`   | Used by DistMult scoring.                  |
| DistMult decoder         | `sum(subject * relation * object)` | Scores whether a triple is likely true.    |

Training objective:

```text
positive examples = real graph triples
negative examples = triples with corrupted subject or object
loss = binary cross entropy over DistMult scores
optimizer = Adam
gradient clipping = max norm 1.0
```

After training, the encoder turns each subgraph into one vector:

```mermaid
flowchart LR
    SG[Subgraph] --> NODES[Node embeddings in subgraph]
    NODES --> MEAN[Mean pool]
    NODES --> MAX[Max pool]
    SG --> REL[Relation histogram]
    SG --> STRUCT[Structural features]
    MEAN --> CAT[Concatenate]
    MAX --> CAT
    REL --> CAT
    STRUCT --> CAT
    CAT --> NORM[Normalize]
    NORM --> V[Subgraph vector]
```

Subgraph vector:

```text
mean(node_embeddings)
+ max(node_embeddings)
+ normalized relation histogram
+ structural features
```

Structural features:

```text
log(1 + node_count)
log(1 + edge_count)
edge_count / node_count
active_relation_count / relation_count
```

Vector dimension:

```text
2 * embedding_dim + relation_count + 4
```

## MLP Router

The MLP router trains from question embeddings and labels.

Input:

```text
question embedding -> positive subgraph id
```

Example:

```text
"Who directed Titanic?" -> sg_relation_directed_by_...
```

Training:

- Embeds each training question.
- Takes the first positive subgraph ID from each router training record.
- Trains `sklearn.neural_network.MLPClassifier`.
- Saves the trained router as a `router_models/...` artifact.

Important constraint:

```text
The MLP needs at least two different positive subgraph classes.
```

Train the router stack:

```powershell
$env:PYTHONPATH = "src"
python -m latent_graphrag.cli.run_step `
  --workflow configs/workflow_metaqa_mvp.yaml `
  --config configs/fixture_local.yaml `
  --step train_router
```

In the full workflow, `train_router` trains the MLP classifier and embedding
projector, then creates the hybrid router.

## MLP Router Block Design

The implemented MLP router wraps `sklearn.neural_network.MLPClassifier`.

```mermaid
flowchart LR
    Q[Question text] --> EMB[Text embedder]
    EMB --> X[Question vector]
    X --> H1[MLP hidden layer or layers]
    H1 --> OUT[Subgraph class probabilities]
    OUT --> TOP[Top-k subgraph IDs]
```

Concrete blocks:

| Block               | Code Shape                                          | Purpose                                    |
| ------------------- | --------------------------------------------------- | ------------------------------------------ |
| Text embedder       | hashing, SentenceTransformers, or OpenAI-compatible | Converts question text to a fixed vector.  |
| MLP hidden layers   | `router.classifier.hidden_dims`                     | Learns question patterns.                  |
| Output classes      | unique positive subgraph IDs                        | Each class is a possible subgraph.         |
| Probability ranking | `predict_proba`                                     | Returns top-k subgraph IDs by probability. |

Training rows look like this:

```text
X = question embedding
y = first positive subgraph id for that question
```

Config example:

```yaml
router:
  classifier:
    hidden_dims: [128]
    epochs: 200
    solver: lbfgs
```

Notes:

- `epochs` maps to scikit-learn `max_iter`.
- `hidden_dims` maps to `hidden_layer_sizes`.
- The current trainer uses the first positive subgraph ID as the class label.
- The model must see at least two unique positive subgraph IDs.

## Embedding Projector Block Design

The embedding projector is a second trainable router. It does not classify into
fixed labels. It predicts a graph-space vector and then searches nearby subgraph
vectors.

```mermaid
flowchart LR
    Q[Question text] --> QE[Question embedding]
    QE --> RIDGE[Ridge regression projector]
    RIDGE --> PRED[Predicted graph-space vector]
    SG[Subgraph embeddings from graph encoder] --> COS[Cosine search]
    PRED --> COS
    COS --> TOP[Top-k subgraphs]
```

Training rows:

```text
X = question embedding
y = graph-space embedding of the positive subgraph
```

Concrete blocks:

| Block          | Code Shape                                 | Purpose                                                  |
| -------------- | ------------------------------------------ | -------------------------------------------------------- |
| Projector      | `sklearn.linear_model.Ridge(alpha=1.0)`    | Maps question vectors into subgraph-vector space.        |
| Target vectors | R-GCN or deterministic subgraph embeddings | Teaches the projector what relevant subgraphs look like. |
| Scorer         | cosine similarity                          | Ranks every subgraph against the predicted vector.       |

This is the part that directly depends on R-GCN subgraph embeddings. If R-GCN
config or graph data changes, retrain the projector.

## Hybrid Router Block Design

The hybrid router is not a neural model. It is a weighted score fusion layer.

```mermaid
flowchart TD
    REQ[Route request] --> CLS[MLP classifier router]
    REQ --> PROJ[Embedding projector router]
    REQ --> ENT[Entity hint router]
    REQ --> REL[Relation hint router]
    CLS --> FUSE[Weighted score sum]
    PROJ --> FUSE
    ENT --> FUSE
    REL --> FUSE
    FUSE --> RANK[Sort by fused score]
    RANK --> TOP[Top-k subgraphs]
```

Default weights:

```yaml
router:
  weights:
    classifier: 0.55
    projector: 0.30
    entity_hint: 0.10
    relation_hint: 0.05
```

Fusion formula:

```text
final_score(subgraph) =
  classifier_weight * classifier_score
+ projector_weight * projector_score
+ entity_hint_weight * entity_hint_score
+ relation_hint_weight * relation_hint_score
```

Hint router details:

| Router               | Score Signal                                                    |
| -------------------- | --------------------------------------------------------------- |
| Entity hint router   | Exact topic-entity overlap plus lexical entity-token overlap.   |
| Relation hint router | Overlap between detected relation hints and subgraph relations. |

The hybrid router keeps debug scores per component, so failed routes can be
inspected later.

## How R-GCN And MLP Work Together

They are separate but complementary.

```mermaid
flowchart LR
    Q[Question text] --> QE[Question embedding]
    QE --> MLP[MLP classifier router]
    QE --> PR[Projector router]

    KG[Knowledge graph] --> RGCN[R-GCN graph encoder]
    RGCN --> SG[Subgraph embeddings]
    SG --> PR

    MLP --> H[Hybrid router]
    PR --> H
    EH[Entity hint] --> H
    RH[Relation hint] --> H
    H --> TOP[Top-k subgraphs]
```

The MLP does not need R-GCN output. The projector does. The hybrid router can
combine both, which gives you a stable classifier path plus graph-space routing.

## What Happens When You Add Files

Adding a file only matters if config or imports point to it.

| What You Add Or Change                                      | What Happens                                                                                                              | What To Rerun                                                                                                                 |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| New raw triples/questions under the configured dataset path | Ingest sees different data. Graph snapshot changes. Downstream labels, embeddings, routers, and evaluations become stale. | Full workflow, or at least from `ingest` onward.                                                                              |
| New MetaQA files outside the configured path                | Nothing changes. The adapter will not read them.                                                                          | Update `dataset.path`, then rerun workflow.                                                                                   |
| New config YAML                                             | Nothing changes until you pass that config to a CLI/API command.                                                          | Run commands with `--config path/to/file.yaml`.                                                                               |
| Change partitioning config                                  | Subgraph IDs and labels can change. Routers trained on old subgraphs become stale.                                        | `partition`, `label`, `train_graph_encoder`, `encode_subgraphs`, `build_vector_index`, `train_router`, `evaluate`, `publish`. |
| Change embedder config                                      | Question embeddings change. MLP/projector routers become stale.                                                           | `encode_questions`, `train_router`, `evaluate`, `publish`.                                                                    |
| Change R-GCN config                                         | Graph/subgraph embeddings change. Projector and vector index become stale.                                                | `train_graph_encoder`, `encode_subgraphs`, `build_vector_index`, `train_router`, `evaluate`, `publish`.                       |
| Add a new Python adapter file                               | Nothing changes automatically. It must be imported/registered in `provider_factory.py` and selected in config.            | Add tests, update config, rerun the relevant workflow.                                                                        |
| Change router or graph encoder code                         | Old artifacts on disk still exist. Retrain to produce new artifacts.                                                      | Rerun training/evaluation for the changed component.                                                                          |
| Add docs or tests                                           | No runtime/training effect.                                                                                               | Run tests if code changed.                                                                                                    |

## Adding A New Provider

Most new implementation files follow this path:

```mermaid
flowchart LR
    File[New adapter file] --> Port[Implement the matching port]
    Port --> Factory[Register in provider_factory.py]
    Factory --> Config[Select provider in YAML]
    Config --> Test[Add or update tests]
    Test --> Run[Run workflow/API]
```

Example for a new graph encoder:

1. Add `src/latent_graphrag/adapters/graph_encoders/my_encoder.py`.
2. Implement the graph encoder port methods: `fit`, `encode_subgraphs`, and `dump`.
3. Register it in `src/latent_graphrag/infra/provider_factory.py`.
4. Select it in config:

```yaml
graph_encoder:
  provider: my_encoder
```

5. Rerun training and evaluation.

## Which Command Should I Use?

| Goal                                 | Command                                                                                        |
| ------------------------------------ | ---------------------------------------------------------------------------------------------- |
| Train only R-GCN/subgraph embeddings | `run_step --step train_graph_encoder --config configs/fixture_rgcn.yaml`                       |
| Train MLP/projector/hybrid routers   | `run_step --step train_router --config configs/fixture_local.yaml`                             |
| Run everything end to end            | `run_workflow --workflow configs/workflow_metaqa_mvp.yaml --config configs/fixture_local.yaml` |
| Verify current code                  | `python -m pytest -q`                                                                          |

## Current Limitations To Remember

- R-GCN needs PyTorch from the `ml` extra.
- MLP training needs at least two positive subgraph classes.
- The local CLI writes content-addressed artifacts, but it does not yet skip all
  completed steps from a persistent artifact cache across separate CLI runs.
- Code changes do not invalidate old model files automatically. Retrain and
  evaluate after model, label, partitioning, or data changes.

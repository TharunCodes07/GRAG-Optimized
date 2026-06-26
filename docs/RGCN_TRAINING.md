# R-GCN And Training Pipeline

This guide explains the graph encoder path and how it fits into the router
training workflow.

## Where R-GCN Fits

The graph encoder produces graph-space subgraph embeddings. Those embeddings are
used by the embedding projector router and by the vector index. The original
graph triples remain the runtime evidence.

The MLP classifier router is also implemented and trainable, but it is separate
from the R-GCN. The MLP learns `question embedding -> subgraph id`; the R-GCN
learns graph/subgraph embeddings. The full workflow trains both paths and then
builds a hybrid router.

```mermaid
flowchart TD
    KG[Knowledge triples] --> IDs[Entity and relation IDs]
    IDs --> RGCN[R-GCN encoder]
    RGCN --> DIST[DistMult decoder training]
    DIST --> NODE[Trained node embeddings]
    NODE --> POOL[Subgraph pooling]
    KG --> POOL
    POOL --> SG[Subgraph graph embeddings]
    SG --> PROJ[Embedding projector router]
    SG --> IDX[Vector index]
```

Subgraph pooling concatenates:

```text
mean(node embeddings)
+ max(node embeddings)
+ normalized relation histogram
+ structural features
```

## Full Training Workflow

The full local workflow is:

```mermaid
flowchart LR
    A[ingest] --> B[partition]
    B --> C[label]
    A --> D[encode_questions]
    A --> E[train_graph_encoder]
    B --> E
    E --> F[encode_subgraphs]
    F --> G[build_vector_index]
    C --> H[train_router]
    D --> H
    F --> H
    H --> I[evaluate]
    I --> J[publish]
```

`train_router` trains:

- classifier router: question embedding -> subgraph class scores.
- embedding projector router: question embedding -> predicted graph-space vector.
- hybrid router: classifier + projector + entity hints + relation hints.

## Provider Toggle

Deterministic graph features:

```yaml
graph_encoder:
  provider: deterministic
```

R-GCN + DistMult:

```yaml
graph_encoder:
  provider: rgcn
  embedding_dim: 64
  hidden_dim: 64
  dropout: 0.1
  epochs: 5
  learning_rate: 0.001
  weight_decay: 0.00001
  negative_samples_per_positive: 2
  max_edges_per_epoch: 20000
  device: auto
```

Available configs:

- `configs/fixture_local.yaml`: deterministic fixture path.
- `configs/fixture_rgcn.yaml`: small fixture R-GCN validation.
- `configs/metaqa_smoke.yaml`: deterministic capped MetaQA path.
- `configs/metaqa_rgcn_smoke.yaml`: capped MetaQA R-GCN path.

## Prerequisites

The R-GCN path requires PyTorch:

```powershell
python -c "import torch; print(torch.__version__); print(torch.cuda.is_available())"
```

Install ML extras if PyTorch is missing:

```powershell
python -m pip install -e ".[ml]"
```

`device: auto` selects CUDA when available and CPU otherwise. Explicit `cuda`
fails fast if CUDA is unavailable.

## Train Only The Graph Encoder

Set the source package path when running from a checkout:

```powershell
$env:PYTHONPATH = "src"
```

Fixture validation:

```powershell
python -m latent_graphrag.cli.run_step `
  --workflow configs/workflow_metaqa_mvp.yaml `
  --config configs/fixture_rgcn.yaml `
  --step train_graph_encoder
```

MetaQA smoke training:

```powershell
python -m latent_graphrag.cli.run_step `
  --workflow configs/workflow_metaqa_mvp.yaml `
  --config configs/metaqa_rgcn_smoke.yaml `
  --step train_graph_encoder
```

This step performs ingest, partitioning, graph encoder training, subgraph
pooling, and artifact writes. It does not train the text-to-subgraph routers.

## Run The Complete Pipeline

```powershell
python -m latent_graphrag.cli.run_workflow `
  --workflow configs/workflow_metaqa_mvp.yaml `
  --config configs/metaqa_rgcn_smoke.yaml
```

The complete workflow additionally creates labels, question embeddings, text
subgraph embeddings, a vector index, classifier/projector/hybrid router
artifacts, evaluation reports, and a published model-registry entry.

## Artifacts

R-GCN model artifact:

```text
artifacts/graph_encoder_models/<dataset>_rgcn_distmult+<hash>/
  data.bin
  manifest.json
```

`data.bin` contains:

- R-GCN and DistMult model weights.
- Entity and relation ID mappings.
- Final node and relation embeddings.
- Training config and graph snapshot ID.
- Final training metrics.

Subgraph embedding artifact:

```text
artifacts/subgraph_embeddings/<dataset>_rgcn_distmult+<hash>/
  data.json
  manifest.json
```

Each row contains:

```json
{
  "subgraph_id": "subgraph-id",
  "embedding": [0.0, 0.1, 0.2]
}
```

Vector index artifact:

```text
artifacts/vector_indexes/<dataset>_<collection>+<hash>/
  data.json
  manifest.json
```

The vector index uses graph-space subgraph embeddings, not the text subgraph
embeddings. Text subgraph embeddings are still written for inspection and future
retrieval experiments.

## Hyperparameters

`embedding_dim`
: Final entity embedding size. Start with 64; increase to 128 after smoke runs are stable.

`hidden_dim`
: First R-GCN layer width. Matching `embedding_dim` is the simplest baseline.

`epochs`
: Full message-passing iterations. Use 3-5 for smoke runs and 20-50 for measured experiments.

`negative_samples_per_positive`
: Corrupted subject/object triples per positive triple. Start with 1-2.

`max_edges_per_epoch`
: Limits decoder training examples, not message-passing edges. Lower it for CPU smoke runs.

`device`
: `auto`, `cpu`, or `cuda`.

## Metrics

The graph encoder manifest records:

- `train_loss`: binary link-prediction loss.
- `positive_score`: average sigmoid score for observed triples.
- `negative_score`: average sigmoid score for corrupted triples.
- `trained_edge_count`: decoder positives sampled in the final epoch.
- `node_count`, `relation_count`, and `embedding_dim`.

Healthy graph training should generally move positive scores above negative
scores. Router quality must still be judged from routing top-k accuracy,
gold-path coverage, retrieved-edge count, and final answer quality.

## Recommended Experiment Order

1. Run `fixture_rgcn.yaml` and confirm artifact creation.
2. Run `metaqa_rgcn_smoke.yaml` for 3-5 epochs.
3. Compare projector and hybrid metrics against `metaqa_smoke.yaml`.
4. Increase dimensions and epochs only after smoke results are reproducible.
5. Run the uncapped MetaQA configs for final measurements.
6. Record graph encoder config, graph snapshot ID, router config, artifact IDs, and all metrics in the final report.

## Current Limitations

- Training recomputes full-graph message passing each epoch.
- Negative sampling may include rare false negatives.
- The CLI does not yet resume optimizer state from an interrupted run.
- The concrete local workflow CLI does not yet skip completed graph-encoder steps from a persistent signature index.
- Full MetaQA CPU training can take substantial time; use `max_edges_per_epoch` and low smoke epochs before larger experiments.

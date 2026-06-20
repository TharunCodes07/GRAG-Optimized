# R-GCN Training Guide

## Pipeline

The graph encoder is selected entirely from config. Downstream projector and
hybrid router code receives the same `subgraph_id -> vector` mapping from either
provider.

```text
Knowledge triples
  -> entity/relation ID mappings
  -> directed edges + inverse message-passing edges
  -> learned entity embeddings
  -> two relation-specific graph convolution layers
  -> DistMult positive/negative triple scoring
  -> trained node embeddings
  -> mean/max node pooling
  -> relation histogram + structural features
  -> normalized subgraph embeddings
  -> embedding projector router
```

The implementation uses PyTorch directly and does not require PyTorch
Geometric. Original graph triples remain the runtime evidence; R-GCN vectors are
used only for routing.

## Toggle Providers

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
- `configs/fixture_rgcn.yaml`: small end-to-end R-GCN validation.
- `configs/metaqa_smoke.yaml`: deterministic MetaQA smoke path.
- `configs/metaqa_rgcn_smoke.yaml`: R-GCN MetaQA smoke path.

## Prerequisites

The R-GCN path requires PyTorch:

```powershell
python -c "import torch; print(torch.__version__); print(torch.cuda.is_available())"
```

Install the project ML extras if PyTorch is missing:

```powershell
python -m pip install -e ".[ml]"
```

The current machine has PyTorch available but no CUDA device, so `device: auto`
selects CPU.

## Train Only the Graph Encoder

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

This step performs ingest, partitioning, R-GCN training, subgraph pooling, and
artifact writes. It does not train the text-to-subgraph routers.

## Run the Complete Pipeline

```powershell
python -m latent_graphrag.cli.run_workflow `
  --workflow configs/workflow_metaqa_mvp.yaml `
  --config configs/metaqa_rgcn_smoke.yaml
```

The complete workflow additionally creates question embeddings, labels,
classifier/projector/hybrid routers, and evaluation reports.

## Artifacts

R-GCN model artifact:

```text
artifacts/graph_encoder_models/metaqa_rgcn_distmult+<hash>/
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
artifacts/subgraph_embeddings/metaqa_rgcn_distmult+<hash>/
  data.json
  manifest.json
```

Every subgraph vector concatenates:

```text
mean(node embeddings)
+ max(node embeddings)
+ normalized relation histogram
+ structural features
```

## Hyperparameters

`embedding_dim`
: Final entity embedding size. Start with 64; increase to 128 after the pipeline is stable.

`hidden_dim`
: First R-GCN layer width. Matching `embedding_dim` is the simplest baseline.

`epochs`
: Full message-passing iterations. Use 3-5 for smoke runs and 20-50 for measured experiments.

`negative_samples_per_positive`
: Corrupted subject/object triples per positive triple. Start with 1-2.

`max_edges_per_epoch`
: Limits decoder training examples, not message-passing edges. Lower it for CPU smoke runs.

`device`
: `auto`, `cpu`, or `cuda`. Explicit `cuda` fails fast when CUDA is unavailable.

## Metrics

The model manifest records:

- `train_loss`: binary link-prediction loss.
- `positive_score`: average sigmoid score for observed triples.
- `negative_score`: average sigmoid score for corrupted triples.
- `trained_edge_count`: decoder positives sampled in the final epoch.
- `node_count`, `relation_count`, and `embedding_dim`.

Healthy training should generally move positive scores above negative scores.
Router quality must still be judged from routing top-k accuracy and gold-path
coverage, not graph-encoder loss alone.

## Recommended Experiment Order

1. Run `fixture_rgcn.yaml` and confirm artifact creation.
2. Run `metaqa_rgcn_smoke.yaml` for 3-5 epochs.
3. Compare its projector/hybrid metrics with `metaqa_smoke.yaml`.
4. Increase dimensions and epochs only after the smoke comparison is reproducible.
5. Record graph encoder config, graph snapshot ID, router config, and all metrics in the final report.

## Current Limitations

- Training recomputes full-graph message passing each epoch.
- Negative sampling may include rare false negatives.
- The CLI does not yet resume optimizer state from an interrupted run.
- Full MetaQA CPU training can take substantial time; use `max_edges_per_epoch`
  and low smoke epochs before larger experiments.

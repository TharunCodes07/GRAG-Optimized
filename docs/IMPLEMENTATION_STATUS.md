# Implementation Status

This file tracks the root implementation against `latent-subgraph-router-blueprint/`.
The blueprint folder remains a reference artifact.

## Implemented

- Stage 0: core domain contracts and tiny fixture dataset.
- Stage 1: MetaQA file adapter for `kb.txt` and common `qa_<split>.txt` layouts.
- Stage 2: NetworkX graph store with snapshot, k-hop, subgraph fetch, and path search.
- Stage 3: relation-slice, k-hop ego, Louvain/community, boundary expansion, and deduplication.
- Stage 4: gold label generation from explicit gold triples or graph path discovery.
- Stage 5: question embeddings, MLP classifier router training, versioned router artifact, and evaluation report.
- Stage 6: JSON/binary local artifact manifests, cache helpers, model registry, and ignored artifact layout.
- Stage 7: toggleable deterministic graph features or pure-PyTorch R-GCN + DistMult training, node embeddings, and pooled subgraph embeddings.
- Stage 8 partial: embedding projector router plus hybrid classifier/projector reports.
- Stage 9 partial: persistent local FAISS-compatible vector index, optional Neo4j graph store, Qdrant vector store, and Redis cache adapters.
- Stage 10 partial: FastAPI query/subgraph/health/metrics endpoints, request IDs, config loading.
- OpenAI-compatible adapters: embeddings via `/embeddings`, grounded answering via `/responses`.

## Remaining

- Larger measured R-GCN runs and hyperparameter selection beyond the fixture validation pipeline.
- Larger MetaQA experiment configs without smoke caps, plus runtime/performance tuning for full-scale runs.
- Persistent loaded-router serving from trained model manifests.
- Cache-hit metrics and broader Redis integration tests.
- Structured JSON logging.
- KQA Pro adapter and KoPL/SPARQL-based label extraction.
- Final experiment runner for all ablations and report tables.

## MetaQA Expected Layout

The official dataset is expected at `data/raw/metaqa` or a config-provided path:

```text
data/raw/metaqa/**/kb.txt
data/raw/metaqa/**/1-hop/vanilla/qa_train.txt
data/raw/metaqa/**/2-hop/vanilla/qa_train.txt
data/raw/metaqa/**/3-hop/vanilla/qa_train.txt
```

Check readiness with:

```powershell
$env:PYTHONPATH = "src"
python -m latent_graphrag.cli.download_metaqa --root data/raw/metaqa --check-only
```

Current local readiness check against `data/raw/metaqa`:

```text
triple_count: 134741
question_count: 407513
ready: true
```

The capped smoke workflow in `configs/metaqa_smoke.yaml` completed with 2,999
labeled records and classifier routing metrics:

```text
routing_top1_accuracy: 0.9896632210736912
routing_top3_accuracy: 1.0
gold_path_coverage_at_3: 1.0
average_retrieved_edges: 11.561853951317106
```

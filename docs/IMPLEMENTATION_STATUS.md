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
- Stage 8 partial: hybrid runtime router combining rule-based hints and vector similarity over embedded subgraph text.
- Stage 9 partial: optional Neo4j graph store and Qdrant vector store adapters.
- Stage 10 partial: FastAPI query/subgraph/health/metrics endpoints, request IDs, config loading.
- OpenAI-compatible adapters: embeddings via `/embeddings`, grounded answering via `/responses`.

## Remaining

- Full MetaQA dataset placement/download: the official GitHub repo cloned, but the linked Google Drive folder returned 401 through `gdown` in this environment.
- R-GCN graph autoencoder and graph-space subgraph embeddings.
- Embedding projector router and measured classifier/projector/hybrid ablations.
- Persistent FAISS adapter instead of the current in-memory local vector store fallback.
- Redis cache adapter and cache-hit metrics.
- Authenticated admin API endpoints for ingest, partition, train, evaluate, and publish.
- Prometheus client integration and structured JSON logging.
- KQA Pro adapter and KoPL/SPARQL-based label extraction.
- Final experiment runner for all ablations and report tables.

## MetaQA Expected Layout

Place the official dataset at either `data/raw/metaqa_full` or update config paths:

```text
data/raw/metaqa_full/kb.txt
data/raw/metaqa_full/1-hop/vanilla/qa_train.txt
data/raw/metaqa_full/2-hop/vanilla/qa_train.txt
data/raw/metaqa_full/3-hop/vanilla/qa_train.txt
```

Check readiness with:

```powershell
$env:PYTHONPATH = "src"
python -m latent_graphrag.cli.download_metaqa --root data/raw/metaqa_full --check-only
```

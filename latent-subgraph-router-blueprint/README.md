# Latent Subgraph Router GraphRAG

A product-grade implementation blueprint for a fine-grained GraphRAG system that routes natural-language questions to small, stored knowledge-graph subgraphs using supervised query-to-subgraph learning.

## Core idea

Instead of traversing the full graph for every question:

1. Build/import a clean knowledge graph.
2. Split it into fine-grained reusable subgraphs.
3. Encode subgraphs using graph representation learning.
4. Train a router that maps question embeddings to the right subgraph IDs/embeddings.
5. At runtime, retrieve only top-k original subgraphs, traverse locally, and answer from grounded context.

## Important product principle

This project must be built as a **plug-and-play workflow system**, not a one-off notebook.

The graph store, vector store, embedder, partitioner, graph encoder, router, answerer, cache, and artifact registry must all be adapters behind clean ports.

You should be able to change this:

```yaml
graph_store:
  provider: networkx
vector_store:
  provider: faiss
embedder:
  provider: sentence_transformers
```

to this:

```yaml
graph_store:
  provider: neo4j
vector_store:
  provider: qdrant
embedder:
  provider: bge
```

without rewriting query/training services.

## Recommended first dataset

Start with MetaQA for the MVP because it is movie-domain, manageable, and organized into 1-hop, 2-hop, and 3-hop QA. Then move to KQA Pro for stronger supervision with programs and SPARQL.

## Repository layout

```text
latent-subgraph-router-blueprint/
├── docs/
│   ├── 00_EXECUTIVE_ANALYSIS.md
│   ├── 01_ARCHITECTURE.md
│   ├── 02_DATASETS.md
│   ├── 03_IMPLEMENTATION_STEPS.md
│   ├── 04_CODE_STRUCTURE_AND_PATTERNS.md
│   ├── 05_TRAINING_AND_EVALUATION.md
│   ├── 06_PROD_DEPLOYMENT_AND_OBSERVABILITY.md
│   ├── 07_ROADMAP.md
│   ├── 08_ADAPTERS_WORKFLOWS_VERSIONING_CACHE.md
│   └── 09_DEVELOPMENT_STAGES.md
├── src/latent_graphrag/
│   ├── core/
│   ├── application/
│   ├── adapters/
│   ├── infra/
│   └── pipelines/
├── configs/
│   ├── local.yaml
│   ├── experiments_metaqa_mvp.yaml
│   └── workflow_metaqa_mvp.yaml
├── tests/
├── docker-compose.yml
└── pyproject.toml
```

## Main docs

Read in this order:

1. `docs/00_EXECUTIVE_ANALYSIS.md`
2. `docs/01_ARCHITECTURE.md`
3. `docs/02_DATASETS.md`
4. `docs/03_IMPLEMENTATION_STEPS.md`
5. `docs/04_CODE_STRUCTURE_AND_PATTERNS.md`
6. `docs/08_ADAPTERS_WORKFLOWS_VERSIONING_CACHE.md`
7. `docs/09_DEVELOPMENT_STAGES.md`
8. `docs/05_TRAINING_AND_EVALUATION.md`
9. `docs/06_PROD_DEPLOYMENT_AND_OBSERVABILITY.md`
10. `docs/07_ROADMAP.md`

## Build stages

```text
Stage 0: Core contracts + tiny fixture
Stage 1: MetaQA adapter
Stage 2: NetworkX baseline retrieval
Stage 3: Fine-grained subgraph registry
Stage 4: Gold label builder
Stage 5: Text embeddings + classifier router
Stage 6: Artifact versioning + cache
Stage 7: R-GCN graph encoder + subgraph embeddings
Stage 8: Hybrid router
Stage 9: Neo4j + Qdrant adapters
Stage 10: API + observability
Stage 11: KQA Pro upgrade
Stage 12: final experiments + report
```

## What makes it product-grade

- Hexagonal architecture: domain and application code depend on ports, not providers.
- Adapter registry: providers are selected from config.
- Workflow runner: experiments are defined as YAML DAGs.
- Versioned artifacts: graph snapshots, embeddings, labels, routers, and vector indexes are reproducible.
- Multi-level caching: avoid recomputing normalized triples, embeddings, labels, routes, and subgraph fetches.
- Evaluation-first: every router version must produce routing, coverage, compression, latency, and QA metrics.
- Safe runtime evidence: final answers use original stored graph triples, not lossy reconstructed edges.

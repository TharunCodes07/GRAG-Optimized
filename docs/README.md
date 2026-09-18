> Schema-6 update: this detailed document describes the earlier architecture. The current run order and model attribution are in the repository-root `Run.md` and `README.md`. The notebooks now delegate to shared corrected CLIs; old reported metrics and projector instructions are historical.

# Complete Project Textbook

This is the ground-up teaching manual for the repository. It assumes you know
nothing about RAG, graphs, embeddings, PyTorch, the datasets, or the codebase.
It also distinguishes three things that are often mixed together:

1. what the raw dataset contains;
2. what this project creates from it;
3. what is used only for training or evaluation.

The handbook is code-backed. When prose and code disagree, the current code is
the source of truth. Concrete experiment numbers are identified as saved-run
facts, not timeless claims.

## How to study it

Read these in order the first time:

1. [First principles](01-first-principles.md) - vocabulary from zero.
2. [Whole-system map](02-whole-system-map.md) - every component and connection.
3. [Datasets field by field](03-datasets-field-by-field.md) - real shapes,
   examples, counts, missing values, and transformations.
4. [Common objects and chunking](04-common-objects-and-chunking.md) - how
   incompatible raw records become `Document`, `EvaluationSample`, `Chunk`,
   `GraphNode`, and `GraphEdge`.
5. [Baseline RAG systems](05-baseline-rag-systems.md) - dense, BM25, and hybrid.
6. [Normal GraphRAG](06-normal-graphrag.md) - indexing and query execution.
7. [Graph construction](07-graph-construction.md) - native graph, extracted
   graph, chunk graph, and sparse-data fallback.
8. [Capsule construction](08-capsule-construction.md) - how capsules are
   generated offline, including every repair and coverage path.
9. [Optimized query execution](09-optimized-query-execution.md) - exact routing,
   projector fallback, bounded path search, snippets, and prompt construction.
10. [Models and training](10-models-and-training.md) - embeddings, R-GCN,
    semantic capsule targets, query projector, loss, validation, and artifacts.
11. [Storage, caching, and updates](11-storage-caching-and-updates.md).
12. [Evaluation and results](12-evaluation-and-results.md).
13. [Runbook and troubleshooting](13-runbook-and-troubleshooting.md).
14. [Viva mastery](14-viva-mastery.md).

Use the appendices when you need exact lookup:

- [Configuration reference](appendices/configuration-reference.md)
- [Data audit](appendices/data-audit.md)
- [Failure and missing-data matrix](appendices/failure-and-missing-data-matrix.md)
- [Glossary](appendices/glossary.md)
- [Runtime branch atlas](appendices/branch-atlas.md)
- [Code symbol index](appendices/symbol-index.md)
- [Trace cards](appendices/trace-cards.md)

## What “complete” means here

The narrative explains intent, algorithms, object shapes, formulas, examples,
and trade-offs. The generated branch atlas covers every explicit `if`, `elif`,
conditional expression, `try`/`except`, `match`, and `assert` in runtime Python
under `src/`, `scripts/`, and `logger/`. Regenerate it after code changes:

```powershell
python scripts/build_documentation_indexes.py
```

Tests and notebook JSON are not in that atlas. Tests are evidence about expected
behavior and are discussed in the runbook; notebooks are training programs
whose important algorithms and exported artifacts are explained in Chapter 10.

## Four truth labels used throughout

- **Raw**: physically present in a dataset file or Arrow table.
- **Adapter-created**: made by `src/adapters/datasets/`.
- **Pipeline-created**: made by chunking, embedding, graph, capsule, retrieval,
  generation, cache, or evaluation code.
- **Gold-only**: correct answer/evidence annotation used to train or judge a
  system. It must not be given to the runtime retriever as a hidden hint.

## The shortest accurate project description

The project compares normal GraphRAG with a bounded capsule-based GraphRAG for
multi-hop question answering. MetaQA supplies a native movie knowledge graph;
2WikiMultiHopQA and MultiHop-RAG supply text/evidence and receive constructed
graphs. Normal GraphRAG retrieves source chunks, links seed entities, expands a
graph neighborhood, and ranks graph facts. Optimized GraphRAG preprocesses the
graph into bounded overlapping capsules, routes exact linked entities through
an inverted index, uses a learned projection when exact linking is unavailable,
performs bounded relation-aware path search, ranks source snippets, and builds a
smaller evidence prompt. Generation is optional; retrieval can be evaluated by
itself.

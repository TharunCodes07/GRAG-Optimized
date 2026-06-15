# Latent Subgraph Router GraphRAG

Implementation of the staged blueprint in `latent-subgraph-router-blueprint/`.

The root project is the working codebase. The blueprint folder is kept as a
reference and should remain untouched.

## Implemented Stages

- Stage 0: core contracts, fixture dataset, exact fixture QA tests.
- Stage 1: MetaQA adapter for `kb.txt` and common `qa_<split>.txt` layouts.
- Stage 2: local `NetworkXGraphStore` with k-hop retrieval and path search.
- Stage 3: relation-slice, k-hop ego, Louvain/community, boundary expansion, and edge-hash deduplication.
- Stage 4: gold label builder from explicit gold triples or graph-discovered shortest paths.
- Stage 5: deterministic local embedder, rule-based router, and scikit-learn MLP classifier adapter.
- Stage 6: local artifact manifests, model registry scaffold, cache decorators, and in-memory cache.
- Stage 10 slice: FastAPI query, subgraph, and health endpoints for the local runtime.

Neo4j, Qdrant, R-GCN, and full benchmark training are intentionally left as later adapter gates. The current implementation proves the vertical slice first.

## Project Layout

```text
src/latent_graphrag/
  core/            domain entities, ports, errors, versioning
  application/     ingest, partition, label, query, evaluation services
  adapters/        datasets, graph stores, partitioners, routers, cache, artifacts
  infra/           provider factory and runtime wiring
  api/             FastAPI app
  cli/             dataset stats and local workflow commands
  support/         hashing and text helpers
configs/           fixture/local and MetaQA workflow configs
tests/             staged MVP tests
```

## Local Validation

```bash
python -m pytest -q
```

For CLI commands from a source checkout, either install the package with
`python -m pip install -e .` or set `PYTHONPATH=src`.

PowerShell example:

```powershell
$env:PYTHONPATH = "src"
python -m latent_graphrag.cli.dataset_stats --config configs/fixture_local.yaml
python -m latent_graphrag.cli.run_step --workflow configs/workflow_metaqa_mvp.yaml --config configs/fixture_local.yaml --step ingest
python -m latent_graphrag.cli.run_workflow --workflow configs/workflow_metaqa_mvp.yaml --config configs/fixture_local.yaml
```

## Run API

```bash
uvicorn latent_graphrag.api.main:app --reload
```

From a source checkout, run the API after `python -m pip install -e .` or with
`PYTHONPATH=src` set in the shell.

Query:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/query ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"Who directed Titanic?\",\"top_k\":3}"
```

Expected answer:

```json
{
  "answer": "James Cameron",
  "evidence": [["Titanic", "directed_by", "James Cameron"]]
}
```

## MetaQA

Place MetaQA under `data/raw/metaqa` with a `kb.txt` and question files such as:

```text
data/raw/metaqa/kb.txt
data/raw/metaqa/1-hop/vanilla/qa_train.txt
data/raw/metaqa/2-hop/vanilla/qa_train.txt
data/raw/metaqa/3-hop/vanilla/qa_train.txt
```

Then run:

```bash
python -m latent_graphrag.cli.dataset_stats --config configs/experiments_metaqa_mvp.yaml
```

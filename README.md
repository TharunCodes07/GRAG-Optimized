# Corrected GraphRAG experiment (schema 6)

The project compares this repository's dense-plus-graph baseline with custom capsule retrieval. This is not a reproduction of Microsoft's GraphRAG implementation.

Capsules use deterministic sampled shortest-path betweenness, marginal neighborhood coverage, bounded connected growth, and relation/direction-balanced expansion. No Leiden or PageRank is used. Hubs remain available. Every capsule is connected and budget-valid; boundary facts preserve the edges omitted from capsule contents.

The default architecture supports native graphs and document corpora without a dataset-specific planner. MetaQA, MultiHop-RAG and 2Wiki use shared capsule construction and evidence handling; see [the shared architecture](docs/shared_retrieval_architecture.md).

The optional fast MetaQA branch predicts a directed relation plan from question text and executes it on the native KB. It can return the endpoints as an answer set without an embedding or LLM call. This is a trained planner with symbolic execution. The R-GCN is an optional structural reconstruction experiment; it is not credited for the fast branch's QA results. Document QA uses dense source retrieval fused with capsule sources and an LLM.

See [Run.md](Run.md) for reproducible commands and [the correction report](docs/corrected_implementation_report.md) for measured results and remaining limitations. Earlier reports are historical: their substring metrics, sampling, graph construction, and cached-query timing are not directly comparable with schema 6.

## MetaQA web interface

The [Next.js + FastAPI studio](frontend/README.md) adds LLM chat with selectable Ollama, Groq and Gemini models, a force-directed evidence network, and light/dark themes. Live research shows both pipelines' generated answers side by side, with retrieval/generation timing and analytics; saved experiments have a separate view. See the linked guide for setup and measurement protocols.

## Quick verification

```powershell
python -m pytest -q
python scripts/train_relation_plan.py
python scripts/benchmark_native_qa.py --split test --questions 500 --modes planned capsule_only generic
```

The native benchmark runs on CPU and requires the local MetaQA data. It reports actual answer-set precision/recall/F1/exact match, directed supporting-path recall, mean/p50/p95 latency, capsule statistics, and source/data/model fingerprints.

The `planned` mode includes boundary facts. `capsule_only` restricts all traversal to selected capsule edges. `generic` disables the planner and measures retrieval only. Compare degree and betweenness with `--anchor-strategy degree` or `--anchor-strategy betweenness_coverage` on development data before fixing a test configuration.

## Training and evaluation

```powershell
python scripts/train_capsule_rgcn.py --dataset metaqa --epochs 30
python scripts/train_capsule_rgcn.py --dataset multihop_rag --epochs 30
python scripts/run_grag_evaluation.py --dataset metaqa_3hop --system both --max-questions 200
```

The graph trainer deduplicates facts before splitting and filters known true tails from negatives. Its ranking metrics are explicitly **sampled filtered-tail** metrics, not full-ranking metrics or QA accuracy.

Answer cardinality is explicit: MetaQA requests complete answer sets in both systems; other presets use automatic handling. `--answer-cardinality` overrides the contract without using gold question labels.

For generation with the same local model in both systems, add `--run-generation --answer-mode llm`. Default `--answer-mode auto` permits native-KB symbolic execution in the optimized system; that is a separate system comparison, not a controlled same-generator ablation. Uncached question embeddings are included in default latency; `--warm-query-cache` explicitly opts into the cached timing ablation.

Dependencies are in `requirements.txt`. Datasets stay under `data/datasets/`; generated caches stay under `artifacts/cache/`. The four notebooks delegate to shared CLI implementations to avoid inconsistent training and evaluation logic.

## Current limits

The architecture supports MetaQA, MultiHop-RAG and 2Wiki through shared components. The native MetaQA symbolic benchmark exceeds 70% exact match; document QA has not met that target (20-question generated-answer diagnostics: 55% MultiHop-RAG and 30% 2Wiki). The 2Wiki run uses a small article corpus. Document speedups are not established across datasets. Betweenness did not consistently outperform degree-based anchors. See the correction report for complete protocols and comparisons.

## Run the UI demo
```
powershell.exe -ExecutionPolicy Bypass -File "./Start-Studio.ps1" -StartOllama
```
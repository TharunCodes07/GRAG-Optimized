# 13. Runbook and Troubleshooting

## 13.1 Verify code first

```powershell
python -m pytest -q
```

The suite covers adapters, caches, vector persistence, ranking depth balance,
seed preservation, capsule coverage, artifact compatibility, projector labels,
path search, and evaluation semantics.

## 13.2 Install and local models

```powershell
python -m pip install -r requirements.txt
ollama pull nomic-embed-text
ollama pull qwen3:4b-instruct
```

Start Ollama before model-backed commands.

## 13.3 Optional batched embedding server

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_batched_embedding_server.ps1
```

Then add:

```text
--embedding-backend llama_cpp --embedding-batch-size 128
```

The CLI clamps llama.cpp batch size to 16 through 256. For Ollama it uses the
supplied batch size directly.

## 13.4 Clean training order

1. Run R-GCN notebook once for MetaQA shared graph.
2. Build semantic capsule artifact.
3. Run unified query projection notebook.
4. Evaluate projector standalone.
5. Smoke-test end-to-end retrieval.
6. Run final held-out evaluation.

If compatible weights exist but v4 pooled manifest is missing:

```powershell
python scripts/repool_rgcn_artifact.py --artifact-name metaqa_shared_graph_train
```

## 13.5 Build semantic targets

```powershell
python scripts/build_capsule_semantic_artifact.py --embedding-batch-size 8
```

It is persistent/resumable via embedding cache.

## 13.6 Projector evaluation

```powershell
python scripts/evaluate_query_projection.py --dataset metaqa_1hop --max-questions 500
python scripts/evaluate_query_projection.py --dataset metaqa_2hop --max-questions 500
python scripts/evaluate_query_projection.py --dataset metaqa_3hop --max-questions 500
```

Raw semantic ablation:

```powershell
python scripts/evaluate_query_projection.py --dataset metaqa_2hop --max-questions 500 --scoring-mode raw_semantic
```

## 13.7 Retrieval evaluation

Fast smoke:

```powershell
python scripts/run_grag_evaluation.py --dataset metaqa_2hop --system both --max-hops 3 --max-questions 50
```

Default 500:

```powershell
python scripts/run_grag_evaluation.py --dataset metaqa_2hop --system both --max-hops 3
```

Full test:

```powershell
python scripts/run_grag_evaluation.py --dataset metaqa_2hop --system both --max-hops 3 --full-eval
```

Generation:

```powershell
python scripts/run_grag_evaluation.py --dataset metaqa_2hop --system both --max-hops 3 --run-generation
```

Other datasets:

```powershell
python scripts/run_grag_evaluation.py --dataset 2wiki --system both
python scripts/run_grag_evaluation.py --dataset multihop_rag --system both
```

## 13.8 What each output means

Per report directory:

- `retrieval_records.jsonl`: raw contexts/evidence/answers/details;
- `query_metrics.csv`: one row per system/question;
- `summary_metrics.json`: aggregate per system;
- `run_config.json`: exact data/code/model/config/artifact/index fingerprints.

Start failure analysis at query metrics, then inspect the matching raw record.

## 13.9 Diagnose a wrong answer

Follow this order:

1. Is gold answer nonempty and valid?
2. Does corpus coverage contain it?
3. Was query entity extracted?
4. Did normalized ID exist in graph?
5. Which capsule route mode was used?
6. Did selected capsules cover the seed?
7. Was path mode direct or fallback?
8. Did any evidence path reach an answer endpoint?
9. Was relevant source snippet ranked?
10. Did context cap render it?
11. If context has answer, did LLM phrase it correctly?

This separates data, linker, router, path, context, and generator failures.

## 13.10 Common failures

### Dataset file not found

Check root, hop, variant, split, and local archive layout. MetaQA recursive
resolution requires exact trailing segments.

### Hugging Face split missing

Inspect `dataset_dict.json` and use `train`, `validation`, or `test` exactly.

### Ollama connection error

Start Ollama, verify URL/model. Adapter translates URL errors.

### Embedding timeout/OOM

Lower Ollama batch size to 8 or 4, increase timeout, close GPU applications, or
use bundled llama.cpp server. Keep evaluation workers at 1 on 6 GB GPU unless
measured safe.

### Vector dimension mismatch

Wrong cache namespace/model/index combination. The store rejects inconsistent
dimensions. Use a correctly fingerprinted cache; do not manually mix files.

### Trained space disabled

Inspect runtime/artifact/projector fingerprints and ID match rate. Rebuild
capsules with identical config or retrain/re-export artifacts. Do not rename an
old file to force compatibility.

### No exact seeds

Inspect extractor output and normalized IDs. The runtime falls back to learned
or semantic routing.

### Empty optimized context

Check graph/capsule count, selected capsule count, path mode, text-bearing chunk
nodes, and context cap. Native MetaQA capsules may have graph paths but no chunk
`text` nodes; path evidence should still render.

### Low context recall but high MRR

Top evidence is good but total budget misses some answers, especially multi-
answer questions. Increase/ablate final paths/capsules only with recorded fair
comparison.

### Evaluation unexpectedly does no work

Fingerprint cache is complete. Use `--refresh-cache` only when deliberately
rerunning identical inputs.

### Cache says hit but latency nonzero

Records store original latency. Cache hit describes this invocation’s reuse.

## 13.11 Documentation maintenance

After runtime code changes:

```powershell
python scripts/build_documentation_indexes.py
```

Then verify internal Markdown links and run tests. Update narrative chapters
when algorithm intent/formulas/configs change; the generated atlas updates
control-flow facts but cannot replace conceptual explanation.


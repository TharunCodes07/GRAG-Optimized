# Run the corrected experiment

Run commands from the repository root with Python 3.12 and the local datasets installed.

## 1. Check and train

```powershell
python -m pytest -q
python scripts/train_relation_plan.py
python scripts/train_capsule_rgcn.py --dataset metaqa --epochs 30
python scripts/train_capsule_rgcn.py --dataset multihop_rag --epochs 30
```

The MetaQA-specific planner is optional; document datasets need no planner training. The planner uses 30,000 stratified official training questions and 3,000 development questions. All three hops share one runtime model; inference sees question text only. Graph training exports to `artifacts/rgcn/*_corrected_v6`. The graph models are optional for the fast native-KB branch.

## 2. Development ablations, then held-out QA

```powershell
python scripts/benchmark_native_qa.py --split dev --questions 200 --anchor-strategy betweenness_coverage
python scripts/benchmark_native_qa.py --split dev --questions 200 --anchor-strategy degree
python scripts/benchmark_native_qa.py --split test --questions 500 --modes planned capsule_only generic
```

`planned` answers through a predicted relation sequence and rendered witness endpoints. `capsule_only` disallows all facts outside selected capsules. `generic` disables the planner. Only the first two modes attempt answers. The report separates full answer-set exact match from set F1 and any-answer retrieval hit.

## 3. Model-backed baseline and document QA

The local Ollama URL defaults to `http://127.0.0.1:11434` to avoid a measured Windows `localhost` connection delay. Use `--ollama-url` to override it.

Start Ollama with the existing local `nomic-embed-text` and `qwen3:4b-instruct` models. For batched corpus embedding, start **one** helper in a separate terminal:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_batched_embedding_server.ps1
```

The helper uses the locally installed model and runtime. Its default is 16 slots, 32768 total context tokens (2048 per slot), 8192 batch tokens, and 4 CPU threads; tune explicitly for other hardware. Do not start duplicate servers on the same port. GPU warmup and the first corpus embedding pass can be slow; completed document embeddings persist across interrupted runs.

```powershell
python scripts/run_grag_evaluation.py --dataset metaqa_1hop --system both --max-questions 200 --embedding-backend llama_cpp --embedding-batch-size 128 --embedding-request-workers 2
python scripts/run_grag_evaluation.py --dataset metaqa_2hop --system both --max-questions 200 --embedding-backend llama_cpp --embedding-batch-size 128 --embedding-request-workers 2
python scripts/run_grag_evaluation.py --dataset metaqa_3hop --system both --max-questions 200 --embedding-backend llama_cpp --embedding-batch-size 128 --embedding-request-workers 2
python scripts/run_grag_evaluation.py --dataset multihop_rag --system both --max-questions 40 --embedding-backend llama_cpp --embedding-batch-size 128
python scripts/run_grag_evaluation.py --dataset 2wiki --system both --max-questions 40 --embedding-backend llama_cpp --embedding-batch-size 128
```

MetaQA uses official test questions. 2Wiki uses stratified validation rows and their deduplicated article corpus. MultiHop-RAG uses the full 609-document corpus and stable normalized-question hash partitions (80/10/10), because the local dataset has one physical question split. Retrieval evidence uses full source chunks; title-only matches do not count as supporting facts.

Document retrieval skips expensive co-occurrence path enumeration by default while retaining capsule source routing. Add `--document-path-search` for that ablation.

Answer cardinality is a runtime contract: `auto` for ordinary questions, `set` for exhaustive lists. MetaQA presets select `set` for both systems. Override with `--answer-cardinality auto` or `--answer-cardinality set`; this setting never comes from per-question gold labels. When replaying older MetaQA reports that lack the setting, pass `--answer-cardinality set` explicitly.

For a controlled same-generator comparison add `--run-generation --answer-mode llm`. For optimized symbolic answer testing use `benchmark_native_qa.py`. Always state which answer mode was measured.

Default query latency includes uncached question embedding inference, traversal and context assembly. Offline indexing is reported separately. Use `--warm-query-cache` only for an explicitly labelled ablation. Use `--refresh-cache` to re-execute unchanged questions; otherwise reports may reuse stored timings. `run_config.json` records the protocol and fingerprints.

Legacy projector/repool scripts and old artifact directories are retained for historical research. They are not prerequisites for this run order. The notebooks now call the shared corrected CLIs instead of maintaining separate training/evaluation implementations.

## 4. Compare generation on saved contexts

```powershell
python scripts/evaluate_saved_generation.py --input reports/corrected_v6/documents_fast/multihop_rag_test_sample --system normal_grag --questions 20 --output reports/corrected_v6/generation/multihop_normal
python scripts/evaluate_saved_generation.py --input reports/corrected_v6/documents_fast/multihop_rag_test_sample --system optimized_grag --questions 20 --output reports/corrected_v6/generation/multihop_optimized
```

Use a report directory containing `run_config.json`, `retrieval_records.jsonl` and `query_metrics.csv`. This works across registered datasets, validates saved question IDs/answers against their source split, and uses dataset metadata only for scoring. Latency is generation-only; the first request may include model loading.

## Capsule-generation research workflow

Use the LAYA environment and its pinned base/checkpoint described in `docs/laya_finalization.md`. The study never retrains or quantizes the model. Only capsule-generation choices change; semantic embeddings and R-GCN are disabled consistently, and every traversal stays in selected capsule facts.

```powershell
python -m pip install -e ".[capsule-study]"
python scripts/capsule_generation_ablation.py --data <metaqa-root> --base <laya-base> --checkpoint <adapter_best.safetensors> --questions 100 --seeds 42 43 44
python scripts/report_capsule_generation_ablation.py --input artifacts/cache/capsule_generation
python -m pytest -q tests/test_capsule_generation_ablation.py
```

The versioned historical-ID audit fixes the test exclusions. Use a new `--output` directory when construction code or inputs change: saved build caches are signed and stale caches fail rather than silently loading. Raw builds and per-question results remain under ignored `artifacts/cache/capsule_generation/`; compact metrics, the full protocol, and reports live in `docs/`. See `docs/capsule_generation_report.md` for selection, budgets, uncertainty and limitations.

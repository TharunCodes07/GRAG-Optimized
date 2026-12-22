# Corrected GraphRAG experiment (schema 6)

## Final paper: CapsulePath

The [final eight-page IEEE paper](final%20paper/CapsulePath_IEEE.pdf),
[editable LaTeX/TikZ source](final%20paper/latex%20source/main.tex), and
[Overleaf ZIP](final%20paper/CapsulePath_IEEE_Source.zip) report the completed
MetaQA multi-hop study. The selected coverage-repair variant reaches 87.82%
three-hop answer-set F1 on the historical regression panel and 86.83% on the
separate 500-question cohort. Timings cover retrieval plus the shared symbolic
reader; planner inference and answer generation are excluded.

The [paper reproduction guide](docs/capsulepath_reproduction.md) maps the final
implementation, staged ablations, Microsoft indexed hop extensions, tests, and
frozen evidence. All paper-specific code is included alongside the existing
graph construction, LAYA planner, and shared reader code. Verify the release
without datasets, model weights, or API access:

```powershell
python scripts/capsulepath_release.py verify
# NumPy is required only when regenerating the five paper tables:
python scripts/capsulepath_release.py verify --tables
```

The project compares this repository's dense-plus-graph baseline with custom capsule retrieval. This is not a reproduction of Microsoft's GraphRAG implementation.

## Latest planner-free framework study

The [final analysis](docs/framework_final_report.md), [method and settings guide](docs/framework_method.md), and [combined PDF](output/pdf/GraphRAG_Framework_Final_Report.pdf) report the completed `framework_v8` study: 500 fresh paired questions, semantic routing on, planner and R-GCN off, one shared optimized profile, and separate component controls.

**The cross-dataset objective is not met.** MultiHop-RAG retains 47.3% of baseline F1 and bounded-corpus 2Wiki retains 28.6%, below the required 80%. Native-graph F1 improves against a weak baseline, but complete-answer accuracy is only 16%, 25% and 4% across the three hops. Observed total latency is lower, largely through reduced generator work; RAM pressure and model-state variation limit timing claims. CPU/model-service measurements are proxies, not GPU FLOPs or energy.

Use `general_framework_config()` from `src/optimized_grag/profiles.py` or `scripts/benchmark_framework.py` for this generic profile. Legacy dataset-preset CLIs and UI settings remain separate. All jobs finished serially. Exact configurations, question IDs, raw answers, compute records and paired intervals are in [the study artifacts](reports/framework_v8/analysis.json).

Capsules use deterministic sampled shortest-path betweenness, marginal neighborhood coverage, bounded connected growth, and relation/direction-balanced expansion. No Leiden or PageRank is used. Hubs remain available. Every capsule is connected and budget-valid; boundary facts preserve the edges omitted from capsule contents.

The default architecture supports native graphs and document corpora without a dataset-specific planner. MetaQA, MultiHop-RAG and 2Wiki use shared capsule construction and evidence handling; see [the shared architecture](docs/shared_retrieval_architecture.md).

The optional fast MetaQA branch predicts a directed relation plan from question text and executes it on the native KB. It returns plan endpoints as an answer set without an LLM call; disabling semantic routing also removes the embedding call. This is a trained planner with symbolic execution. The R-GCN is an optional structural reconstruction experiment; it is not credited for the fast branch's QA results. Document QA uses dense source retrieval fused with capsule sources and an LLM.

See [Run.md](Run.md) for reproducible commands and [the correction report](docs/corrected_implementation_report.md) for measured results and remaining limitations. Earlier reports are historical: their substring metrics, sampling, graph construction, and cached-query timing are not directly comparable with schema 6.

## Semantic retrieval and optional R-GCN

Semantic routing is enabled by default for native KBs and document graphs. Capsule-summary similarity now contributes alongside seed, entity, and supergraph signals; embedded relation labels also guide bounded path search. The native benchmark uses `nomic-embed-text` through Ollama by default and includes uncached question embeddings in query latency. Use `--embedding none` for the embedding-free ablation.

Capsule summaries describe their content, overlapping capsules are linked in the supergraph, and symbolic answers include every predicted-plan endpoint even when only a bounded number of witness paths fit the context. Dense document hits remain fused with capsule sources; extra dense snippet weighting defaults to zero because it reduced development evidence recall.

A matching R-GCN export can add capsule-to-capsule structural similarity without a query projector. Missing or incompatible exports leave semantic retrieval active. Rebuild the export after changing the graph, capsule construction settings, or anchor strategy; the runtime checks exact capsule membership before using it. R-GCN link-reconstruction metrics are separate from QA accuracy.

## Historical matched baseline comparison (v7)

The [matched comparison report](docs/matched_comparison_v7.md) audits and repairs the regular baseline, then measures both systems on the same held-out questions with uncached query embeddings, matched context budgets and the same Qwen2 1.5B generator. It includes latency percentiles, exact-match/F1 scores, paired confidence intervals, planner ablations and observed index costs.

The measured advantage is dataset-dependent: the planned MetaQA pipeline is faster and more accurate, while MultiHop-RAG generated-answer accuracy regresses despite faster total responses. The report keeps symbolic KB answers separate from same-generator accuracy. This compares the repository hybrid baseline, not Microsoft GraphRAG.

```powershell
conda run --no-capture-output -n torch-gpu python -u scripts/benchmark_matched_grag.py --output reports/matched_v7
conda run -n torch-gpu python scripts/summarize_matched_grag.py --input reports/matched_v7
```

## MetaQA web interface

The [Next.js + FastAPI studio](frontend/README.md) adds LLM chat with selectable Ollama, Groq and Gemini models, a force-directed evidence network, and light/dark themes. Live research shows both pipelines' generated answers side by side, with retrieval/generation timing and analytics; saved experiments have a separate view. See the linked guide for setup and measurement protocols.

## Quick verification

```powershell
python -m pytest -q
python scripts/train_relation_plan.py
python scripts/benchmark_native_qa.py --split test --questions 500 --modes planned capsule_only generic
```

The native benchmark requires the local MetaQA data and an Ollama server with `nomic-embed-text` (`ollama pull nomic-embed-text`). Graph traversal runs on CPU; embedding inference uses the configured backend. It reports actual answer-set precision/recall/F1/exact match, directed supporting-path recall, mean/p50/p95 latency, capsule statistics, and source/data/model fingerprints.

The `planned` mode includes boundary facts. `capsule_only` restricts all traversal to selected capsule edges. `generic` disables the planner and measures retrieval only. Compare degree and betweenness with `--anchor-strategy degree` or `--anchor-strategy betweenness_coverage` on development data before fixing a test configuration.

## Training and evaluation

```powershell
python scripts/train_capsule_rgcn.py --dataset metaqa --epochs 400
python scripts/benchmark_native_qa.py --split dev --questions 200 --structural-artifact metaqa_corrected_v7
python scripts/run_grag_evaluation.py --dataset metaqa_3hop --system both --max-questions 200
```

The MetaQA trainer uses the same native graph and capsule settings as the runtime preset and exports to `artifacts/rgcn/metaqa_corrected_v7/`. It uses CUDA when available. Select the trained artifact explicitly with `--structural-artifact` in the native benchmark; that command fails if the export cannot bind. In a 200-question-per-hop MetaQA development ablation, the export left planned QA unchanged and had mixed capsule-only effects, so it remains opt-in.

The graph trainer deduplicates facts before splitting and filters known true tails from negatives. Its ranking metrics are explicitly **sampled filtered-tail** metrics, not full-ranking metrics or QA accuracy.

Answer cardinality is explicit: MetaQA requests complete answer sets in both systems; other presets use automatic handling. `--answer-cardinality` overrides the contract without using gold question labels.

For generation with the same local model in both systems, add `--run-generation --answer-mode llm`. Default `--answer-mode auto` permits native-KB symbolic execution in the optimized system; that is a separate system comparison, not a controlled same-generator ablation. Uncached question embeddings are included in default latency; `--warm-query-cache` explicitly opts into the cached timing ablation.

Dependencies are in `requirements.txt`. Datasets stay under `data/datasets/`; generated caches stay under `artifacts/cache/`. The four notebooks delegate to shared CLI implementations to avoid inconsistent training and evaluation logic.

## Current limits

The generic capsule framework has not achieved 80% relative accuracy retention across document datasets. The latest report separates this from the earlier trained-planner/symbolic MetaQA results. The baseline is the repository hybrid, not a validated canonical GRAG reproduction. 2Wiki uses a bounded article pool; deployment latency, full GPU work, energy and throughput are not established. See the latest analysis for accuracy, resource flags, repeatability and component findings.

## Run the UI demo
```
powershell.exe -ExecutionPolicy Bypass -File "./Start-Studio.ps1" -StartOllama
```
## Finalized LAYA experiments

See [the finalization record](docs/laya_finalization.md) for the selected native relationship-path checkpoint, the separate mixed-data experiment, reproduction requirements and validation. LAYA is opt-in; documented document-transfer failures and the mixed-data construction shortcut remain explicit.


## Capsule-generation ablation

The [capsule study design](docs/capsule_ablation_design.md) declares a focused 16-configuration comparison of bounded growth, Louvain, label propagation, anchors, radius, capsule budgets, boundary allowances and expansion ordering. The [measured report](docs/capsule_generation_report.md) and [interactive comparison](docs/capsule_generation_comparison.html) compare only capsule-restricted arms with the same frozen BF16 LAYA plans.

This is a native MetaQA symbolic construction diagnostic. It does not measure LLM-generated answers or document QA, and it leaves production defaults unchanged. Install the optional community-detection dependency in the LAYA environment with `python -m pip install -e ".[capsule-study]"`; the report provides complete run commands and artifact requirements.

Read [the findings and recommendation](docs/capsule_generation_findings.md) for the verified quality/cost tradeoffs and the effective equivalence of two nominal arms.


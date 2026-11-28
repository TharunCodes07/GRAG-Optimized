# Frozen Laya evaluation on real document datasets

**Decision: back off from deploying this checkpoint as a general document selector.** The trained MetaQA path selector was tested on real 2WikiMultiHopQA and MultiHop-RAG answers. Neither document Laya condition retained 80% of baseline EM and F1. Queries were faster at the measured point estimates, but too much quality was lost. This is a result for this frozen checkpoint and source-bundle policy, not a general rejection of Laya or a claim that document-specific training cannot work.

The [training report](laya_followup_report.md) preserves the successful native-path learning experiment and its separate MetaQA QA gate. Together the experiments now cover **all three repository dataset families**: 18 MetaQA questions (six per hop), 20 2Wiki questions and 20 MultiHop-RAG questions. These are small fresh held-out samples, not an exhaustive benchmark of every question. There are 330 measured condition/query answers in total, including 240 new document answers.

## What was actually transferred

MetaQA has typed movie facts. The document graphs are built from source chunks, entities and co-occurrence links. Co-occurrence was never relabeled as a semantic predicate. The same selected adapter checkpoint was therefore used in a distinct **zero-shot source-bundle choice** role: select a small bundle of retrieved source text for the common generator. This is not trained document relation planning, multi-domain question training or evidence of unseen-schema path generalization. The earlier factual 2Wiki TRAIN-walk supplement did not train this document-bundle task.

The checkpoint was frozen before either document test: adapter best epoch 11, SHA256 `94ae1b0aa5642d4cafc4d53e82831d7f64dcfcf3f7a36e91d27af7efe1c4b16f`, merged reader adapters, persistent BF16 weights and SDPA. The pinned Laya model/source, isolated environment and learning curves remain those in the training report. No retraining, hyperparameter selection from document test scores or further integer quantization occurred.

- **2Wiki:** official labeled validation split; a fixed stratified 512-row corpus pool supplies 3,395 deduplicated articles and 4,168 chunks. Twenty fresh questions were sampled from this pool after excluding IDs present in historical repository evaluation reports. This is not full-Wikipedia retrieval or the unlabeled official test split.
- **MultiHop-RAG:** all 609 corpus documents, 9,501 chunks; 20 fresh questions from the repository's deterministic hash-based test partition, excluding historical evaluation IDs. That partition is not an official publisher test split.
- Sampling seed is 281327. Corpus/sampling settings were fixed before answering. Runtime retrieval, cues and Laya inputs use only the question and indexed source text. Gold answers/support annotations enter scoring after all measured answers are complete.
- The common generator is local `qwen2:1.5b` (existing Q4_0), Ollama 0.40.14, temperature 0, seed 42, 8,192-token context, 512-token output ceiling and batch 128. All conditions use the same evidence-only prompt and automatic answer format. Nomic provides uncached query embeddings. Model digests and exact configs are in the compact metrics and ignored raw protocol.

## Six matched conditions

| Condition | Source of candidates | Selection and evidence budget |
|---|---|---|
| Baseline | Corrected repository hybrid | Original graph/vector retrieval and up to 12,000 context characters |
| Framework | Existing optimized balanced framework | Original optimized retrieval/context, up to 6,000 characters; no Laya |
| Full | Baseline's returned dense source chunks | Fixed first bundle, up to 6,000 characters |
| Full + Laya | Same Full pool and bundle choices | Frozen Laya selects a bundle; same budget |
| Caps | Source text inside retrieved capsules | Fixed first bundle; same budget |
| Caps + Laya | Same Caps pool and bundle choices | Same frozen Laya selects a bundle; same budget |

The four fixed bundle layouts are `(0,1)`, `(0,2,3)`, `(0,4,5)` and `(1,2,3,4)`, clipped/deduplicated if the retrieved pool is shorter. At most eight chunks are retrieved for this policy; only positions zero through five occur in these bundles. Each choice receives extractive question-overlap sentence cues, up to 14 cue tokens plus five title tokens per source. The full original source chunks, rather than just cues, go to the generator after selection and budget clipping. This small-cue/fixed-bundle policy is a separate possible bottleneck.

Laya receives shuffled dynamic choice labels and an explicit `none` option. A `none` choice falls back to the same first bundle as the cheap control; it still pays retrieval, packing, inference and generation costs. Raw confidence is not calibrated for this new role. All 80 measured forwards had distinct option markers and untruncated question states; there were **zero packing rejections**.

Caps disables global dense-source candidates, document/direct seed path search and seed expansion. Source candidates and rendered sources are asserted to belong to selected capsules. All **80 capsule condition/query membership checks** passed. This isolates capsule **source membership**, not typed semantic path traversal on documents. Full/Caps also use different candidate suppliers, so that comparison is a system-scope comparison; the on/off pair within each scope isolates adding the selector. Most baseline-to-bundle savings and losses can come from the changed evidence policy and context size.

## Answer quality and total time

EM is normalized exact answer match. Document F1 is the repository's normalized **token F1**, including its boolean/null answer handling. It is distinct from MetaQA answer-set F1 and the selector's choice accuracy. Twenty questions supply each row.

| Dataset | Condition | EM | Token F1 | Mean total seconds | Median / p95 seconds |
|---|---|---:|---:|---:|---:|
| 2Wiki | Baseline | 15.0% | 25.2% | 0.836 | 0.816 / 0.993 |
| 2Wiki | Framework | 10.0% | 14.8% | 0.398 | 0.385 / 0.556 |
| 2Wiki | Full | 5.0% | 15.8% | 0.243 | 0.217 / 0.327 |
| 2Wiki | Full + Laya | 5.0% | 16.5% | 0.272 | 0.258 / 0.433 |
| 2Wiki | Caps | 5.0% | 16.9% | 0.247 | 0.238 / 0.381 |
| 2Wiki | Caps + Laya | 0.0% | 9.8% | 0.298 | 0.272 / 0.531 |
| MultiHop-RAG | Baseline | 55.0% | 55.1% | 0.898 | 0.728 / 0.792 |
| MultiHop-RAG | Framework | 30.0% | 30.0% | 0.409 | 0.387 / 0.642 |
| MultiHop-RAG | Full | 10.0% | 25.3% | 0.219 | 0.192 / 0.239 |
| MultiHop-RAG | Full + Laya | 5.0% | 13.0% | 0.252 | 0.266 / 0.391 |
| MultiHop-RAG | Caps | 10.0% | 18.3% | 0.208 | 0.197 / 0.288 |
| MultiHop-RAG | Caps + Laya | 20.0% | 29.0% | 0.393 | 0.214 / 0.484 |

| Dataset | Laya condition | EM retained | F1 retained | Total speedup | CPU ratio | Combined model-time ratio | Joint 80% quality/cost point check |
|---|---|---:|---:|---:|---:|---:|---|
| 2Wiki | Full + Laya | 33.3% | 65.3% | 3.07x | 0.873 | 0.245 | Fail: quality |
| 2Wiki | Caps + Laya | 0.0% | 38.8% | 2.81x | 0.943 | 0.301 | Fail: quality |
| MultiHop-RAG | Full + Laya | 9.1% | 23.6% | 3.57x | 0.695 | 0.188 | Fail: quality |
| MultiHop-RAG | Caps + Laya | 36.4% | 52.6% | 2.28x | 0.825 | 0.386 | Fail: quality |

Ratios use each dataset's own corrected hybrid baseline. Lower work ratios are better. These document baseline denominators are nonzero, unlike the MetaQA gate. The current optimized Framework control also misses the joint quality target on these fresh samples; this is not all attributable to Laya.

Adding Laya to its matched Full control changed F1 by **+0.7 points on 2Wiki and -12.3 points on MultiHop-RAG**; total time increased about 30/33 ms and CPU core-time increased 0.529/0.489 seconds. Within Caps, F1 changed **-7.1 / +10.7 points**, total time increased 50/185 ms and CPU core-time increased 0.514/0.563 seconds. The MultiHop capsule gain is inconsistent with a broad transfer improvement and still falls far below baseline quality. Restricting the same selector from Full to Caps changed F1 by -6.7/+16.0 points. The sample and memory limits prevent treating small timing differences as stable speedups.

## Candidate ceiling and abstention

Gold support is used here only to score the **supplied bundles after execution**. The best-bundle ceiling is supporting-evidence recall, not achievable answer F1. The oracle checks the complete pre-budget bundle; actual rendered evidence recall is also saved in each condition's summary. A selector cannot recover required evidence that its options omit.

| Dataset / pool | Questions with scored support | Best-bundle mean support recall | Complete-support bundle present | No support in any bundle | Cheap chosen recall | Laya chosen recall | Laya none/fallbacks |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2Wiki Full | 20 | 67.5% | 7/20 | 0/20 | 62.5% | 52.5% | 9/20 |
| 2Wiki Caps | 20 | 51.3% | 2/20 | 1/20 | 40.0% | 31.3% | 11/20 |
| MultiHop Full | 18 | 45.4% | 3/18 | 2/18 | 32.4% | 26.9% | 4/20 |
| MultiHop Caps | 18 | 22.2% | 1/18 | 9/18 | 14.8% | 15.3% | 7/20 |

Two MultiHop null-answer questions have no scored support; answer EM/F1 still uses all 20 questions. The answer-kind mix is 18 span/two boolean questions on 2Wiki, and eight span/ten boolean/two null on MultiHop. Evidence availability is poor, especially for capsule MultiHop, and the transferred model also often selects worse evidence than the cheap control. Thus this is a candidate-policy problem plus limited task transfer, rather than evidence of failed tensor packing or a proof that more head epochs cannot learn.

## Runtime, resources and limits

All six conditions were warmed and their starting order rotated per question. The selector stayed resident even for controls. Total time includes the complete underlying candidate retrieval, uncached query embedding, cue construction/tokenization/packing/transfers, synchronized Laya inference where called, context construction, fallback and common generation. Each dataset made 120 generator calls, 120 measured query-embedding calls and 40 Laya forwards. Warmups and corpus indexing are separate. CPU covers the driver and local Ollama process tree; the combined model-time proxy adds synchronized Laya inference time to reported embedding/generator evaluation time. These are timing/work proxies, not GPU FLOPs or energy.

Mean CPU/model-time proxies are 0.898/0.709 seconds for 2Wiki baseline, 0.784/0.174 for Full+Laya and 0.847/0.213 for Caps+Laya; on MultiHop they are 1.034/0.784, 0.719/0.147 and 0.853/0.303. Prompt tokens fall from 4,147 baseline to 407/444 for the two Laya conditions on 2Wiki, and from 3,835 to 697/663 on MultiHop. Most baseline savings are smaller evidence/prompt work. There were no output-limit hits on 2Wiki; MultiHop baseline and Caps+Laya each hit the common limit once.

The selector's measured peak Torch allocation was 846/848 MiB by dataset; this excludes Ollama and desktop allocations. Exact Ollama residency is saved separately. CUDA free-memory values reported under Windows WDDM are retained as API telemetry and are not treated as a reliable combined physical-VRAM peak.

**Host RAM constrained the tail.** 23/120 2Wiki runs and 26/120 MultiHop runs had less than 768 MiB free; the minima were 388 and 186 MiB. All answers completed, CPU counters stayed stable and no meaningful suspend was detected, but paging/thermal effects limit timing conclusions. The primary tables keep all rows. A post-hoc matched sensitivity excluding a whole question if any condition was RAM-flagged leaves 16 2Wiki and 15 MultiHop questions. Full/Caps+Laya then score 20.6%/12.2% F1 vs 25.3% baseline on 2Wiki, and 12.0%/18.7% vs 46.8% on MultiHop. Neither joint EM/F1 target passes there either. This sensitivity is not a replacement test set or a basis for tuning.

Index preparation took 34.4 s baseline +45.3 s optimized on 2Wiki, with 2,371/2,203 fresh local vectors beyond historical cache hits. MultiHop took 7.2+17.2 s with zero fresh vectors. These are cache-assisted preparation times, not full cold embedding costs or query costs.

All dataset jobs exited and both loaded models were verified unloaded. The earlier experiment-owned Ollama server remains absent. A different, already-running idle local server was reused for these document runs and left running because the experiment did not own it. No unrelated app was stopped. Eleven focused tests pass, including source-membership rejection and extractive-cue/bundle-policy checks; scripts compile. An initial pytest invocation encountered the sandbox's existing temp-directory permissions and was rerun with a new workspace-local temp directory.

## Reproduce and review

Use the existing isolated follow-up environment, selected weights and an available local Ollama service. Run sequentially:

```powershell
& .venv-laya/Scripts/python.exe scripts/laya_document_transfer.py --dataset 2wiki --questions 20 --wiki-rows 512
& .venv-laya/Scripts/python.exe scripts/laya_document_transfer.py --dataset multihop_rag --questions 20
& .venv-laya/Scripts/python.exe scripts/report_laya_document_transfer.py
& .venv-laya/Scripts/python.exe scripts/report_laya_followup.py
```

The data and historical seed cache are read-only absolute paths in the script, matching the training report. Each dataset writes a frozen protocol, checkpoint hash, sample IDs, index/config details, model residency, flushed per-answer rows, standard scores and scoring-only candidate oracle under ignored `artifacts/cache/laya_followup/run/document_transfer/`. The compact [metrics](laya_document_transfer_metrics.json), [chart](laya_document_transfer.png) and [inline HTML chart](laya_document_transfer.html) are committed; large weights, corpus caches, environments and raw natural questions remain ignored. Production defaults and all previous pilot/training records are preserved.

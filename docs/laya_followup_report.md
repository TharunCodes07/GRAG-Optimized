# Laya training and quantization follow-up

**Verdict: PURSUE the trained selector only as an opt-in native-graph experiment; BACK-OFF from a generic document/capsule production default. The complete objective is not established across datasets.**

Better supervision and reader adapters changed the result substantially: natural-development symbolic F1 rose from **21.2% to 87.6%**, and unseen-template choice accuracy reached **93.0%**. This supersedes any broad reading of the initial two-epoch no-go. It does not establish general cross-domain QA.

The fresh MetaQA matched LLM gate completed **18 questions x five conditions = 90 measured answers**. Both Laya conditions exceeded 80% relative baseline F1 and used less total time and lower measured CPU/model-time proxies at the point estimates. However, every sampled baseline EM was zero, so **relative EM retention is undefined**. All 30 three-hop condition/query rows were below the low-RAM threshold; their timing is resource-limited. Capsules did not consistently help: restricting the same planner lost substantial two-/three-hop quality.

At the user's request, a further **20 fresh questions each on real 2Wiki and MultiHop-RAG, six conditions each**, completed the three-dataset-family evaluation. The frozen checkpoint was tested in a separate zero-shot source-bundle role because document graphs lack typed movie-style predicates. Neither Laya document condition retained 80% of baseline EM/F1. Full+Laya token F1 was **16.5% vs 25.2% baseline on 2Wiki**, and **13.0% vs 55.1% on MultiHop-RAG**; capsule-source Laya scored **9.8% / 29.0%**. See the [document transfer report](laya_document_transfer_report.md) for all controls, total times, candidate ceilings and memory limits. These are small held-out samples, not exhaustive evaluations of every dataset question.

Integer quantization was stopped at the user's request after its measured pretrained slowdown. No trained INT8 result or general quantization no-go is claimed. Production defaults and the previous checkpoint remain unchanged.

This is an opt-in continuation of the preserved [two-epoch pilot](laya_path_pilot_report.md). Its question is whether a properly trained, efficient ModernBERT dynamic path selector improves this repository's accuracy/cost trade-off. The target remains **at least 80% relative baseline EM and F1**, faster **total** queries and less query work. It is not 80% absolute accuracy. A zero baseline denominator is undefined. The comparator is the corrected repository hybrid, not a verified reproduction of published GRAG.

## Audit findings and corrections

- The pilot really spent 120 updates, not an adequate convergence study. Its supported `items_from_rows` / `encode_item` helpers correctly map labels when options shuffle. The frozen head receives gradients. No reversed-target or checkpoint-key mismatch was found.
- **An execution defect was found.** The pilot set-frontier executor loses fact identity, permits going out and back along the same fact, and removes the starting entity at the end. This admits spurious paths while rejecting valid returns to an entity through different facts. The follow-up executor preserves KB source-line identity, forbids fact reuse and retains up to two distinct final-edge witnesses per endpoint, matching the repository planned executor. Inverse relation repeats remain legal. Old pilot code, metrics and raw records remain intact.
- Path validity and answer completeness are separate. A present annotated TRAIN path is a positive choice even when bounded execution does not exactly reproduce all annotated answers. Exact-answer-equivalent alternatives are also valid. Only if none is present does `none` become the target. Early diagnostics with the old executor and the stricter endpoint-only label definition are retained under `label_audit_v1/` and `label_audit_v2/`; their accuracy is not mixed with the final training data.
- An audit of 160 inputs checked distinct, untruncated option-marker spans; identical training/inference token IDs at the same token budgets; reversed option/target mapping; and equality with the actual SDK choice decoder. Inputs use the same instructions and option rendering at training and inference.
- `none` is a supplied dynamic option. Soft cross-entropy does **not** train Laya's action/escalation head; it is ignored here. No SDK risk-controlled routing or conformal guarantee is claimed. In matched QA, a missing/empty plan falls back to bounded graph search and still incurs the common generator call.
- Every training rung records finite gradient norms, exact optimizer updates, cosine learning rates, validation curves, sampled frozen-weight equality, changed trainable weights, best and last checkpoints. Gradients are clipped at 1.0; AdamW weight decay is 0.01. Micro-batch and the effective batch of 8 are recorded per rung. The final short window is weighted by its actual size.

## Supervision and holdouts

The read-only native KB and official MetaQA **TRAIN** questions/types supply supervision. TRAIN path types are converted to directed relations; this is still a dynamic option selector, not a 421M-parameter fixed-class classifier. Runtime receives only question text and indexed KB types. It never receives gold answers, hop/type/support labels or a gold-injected candidate.

Candidates use the pilot's question-only, depth-balanced schema enumeration, now with inverse repeats and a limit of 13 paths plus `none`. The selector sees entity-masked natural wording; candidate creation and graph execution link the actual bracketed name from the supplied question. About one fifth of training/validation rows deliberately omit **all** valid alternatives to supervise `none`. Candidate-recall metrics refer to the shortlist before that intervention; none-target counts include the intervention.

Final groups:

| Group | Questions | Separation |
|---|---:|---|
| Train | 1,280 | Natural TRAIN wording, 43 directed paths, 377 masked templates |
| Validation | 192 | TRAIN-held-out seed identities; template distribution can overlap training |
| Unseen templates | 128 | Masked templates absent from training; TRAIN source only |
| Unseen compositions | 128 | Four target paths containing the two declared held compositions; positives excluded from training |
| Natural development | 90 | Official DEV, 47 directed paths, no overlap with the prior pilot's 60 natural development IDs |

Held compositions' component relations and full path descriptions can still appear as negative options. This is positive-composition isolation, not ontology isolation. Validation tests entity-disjoint, largely in-distribution wording; the masked selector cannot use identities to establish entity generalization. The unseen-template group is the stronger wording test. None of these is a benchmark test score.

Natural development canonical-path recall is 90%; exact-answer candidate coverage is 87.78%, and the maximum available candidate averages 92.74% symbolic F1. These are ceilings/diagnostics computed with annotations **only for scoring**, never candidate creation. The remaining gap includes bounded execution and annotation/KB differences. The composition group's exact-answer coverage is lower (71.09%) than canonical-path recall (83.59%); do not attribute every miss to the neural selector.

Library and organization transfer uses the prior 120-question authored fictional fixtures per schema, with entirely unseen relation names. It is not real 2Wiki/MultiHop-RAG evidence. The document constructor's co-occurrence, `MENTIONS` and chunk links are not typed factual relations; no fictitious factual supervision was created from them.

The local 2Wiki TRAIN data does contain typed `evidences` annotations. A small adapter-training supplement uses 96 generated walk decisions over these annotated facts and 32 row-disjoint TRAIN validation decisions. Both endpoints must appear in the row's source context, and historical evaluation IDs are excluded. Source row, evidence index, copied fact lines and context hash are retained. This is factual schema-diversity supervision with explicit chain wording, not a 2Wiki QA result. Entity/relation names can overlap between its two groups; no unseen-domain generalization is inferred. Adapter-vs-head changes therefore combine reader adaptation and this small data supplement, rather than isolating adapter training as the sole cause. Native validation remains the checkpoint-selection criterion.

## Training and precision method

The official [fine-tuning guide](https://nandhakishorm.github.io/laya/finetune/), [pinned training source](https://github.com/NandhaKishorM/laya/blob/309f865eb2373ffaf1b9e375f30496841492d7b0/laya/train.py), [pinned checkpoint](https://huggingface.co/convaiinnovations/laya/tree/246177e5cb70334c9831c0730864a93c836aac8f), [LoRA explanation](https://huggingface.co/docs/peft/main/en/conceptual_guides/lora) and [Linear8bitLt API](https://huggingface.co/docs/bitsandbytes/main/en/reference/nn/linear8bit) were checked. The local adapter implements `W + 2 B A`, rank 8, zero-initialized B and Kaiming A, on the 112 ModernBERT linear projections. It does not install PEFT or alter the reader architecture. A functional test checks zero initial change and exact float adapter merging. The reader stays frozen; non-reentrant gradient checkpointing makes adapter training feasible. Adapters are merged before deployment timings.

Windows 11 / Python 3.12.16 / PyTorch 2.9.1+cu128 / Transformers 4.57.3 / Laya 0.5.6 / bitsandbytes 0.48.2 / Pillow 12.3.0 were used on RTX 4050 Laptop 6 GB with 16 GB host RAM. All rungs retain the 421,293,827-parameter ModernBERT Laya checkpoint. Training uses a BF16 frozen reader and FP32 trainable parameters with BF16 autocast. The limited-top-layer diagnostic trains 51,026,691 parameters. No full 421M fine-tune is attempted. The broader head run is capped at 16 epochs with validation/patience; the adapter continuation is capped at 12, rather than repeated unrestricted hyperparameter searches. Tiny-set checkpoints are never used to initialize these broader rungs.

Precision conditions reload the exact pinned base plus the **same selected trained delta** each time. They never cast BF16 back to FP32 and pretend to recover lost bits. Resident FP16/BF16 and the FP32-resident/FP16-autocast reference use supported SDPA; dispatch profiling confirms `aten::_scaled_dot_product_efficient_attention`. No unsupported FlashAttention/TileLang/Windows build campaign was attempted.

An earlier probe did round-trip resident dtypes. Its raw records remain in `label_audit_v2/probe*` and the compact diagnostic history, explicitly superseded by fresh per-condition checkpoint loads in the root probe. Its numerical comparisons are not used for the decision.

The **pretrained** CUDA INT8 probe uses bitsandbytes 0.48.2 `Linear8bitLt`, `has_fp16_weights=False`, outlier threshold 6.0, for all 112 encoder linears. Embeddings, normalizations and decision head retain floating point. Integer weight dtype, active CUDA quantized buffers and scale bytes are verified after real inference. Reload means loading the pinned float checkpoint/delta then quantizing on CUDA; serialized quantized-checkpoint loading is not benchmarked. After seeing the slowdown, the user explicitly requested stopping further quantization and prioritizing data/training. **The selected trained model is therefore measured in floating point only.** Its post-training INT8 accuracy/calibration/speed is unmeasured, not claimed to have failed.

In standalone selector/precision measurements, four varied warmups precede every block. Floating controls run in ABBA order; the earlier INT8 probe is repeated and followed by FP16 again. Cold loads and conversion are separate. Complete query timings include candidate generation, tokenization/packing/transfers, synchronized inference and graph execution. The 90 unique questions are repeated; 180/270 observations are not 180/270 independent questions. RAM/RSS and CUDA allocated/reserved peaks are retained. Windows process CPU is coarse; it is not GPU FLOPs or energy. Small timing differences on this shared laptop are not conclusive speedups.

Temperature scaling is fitted on the 192 TRAIN-held-out validation rows, also used for checkpoint selection, so calibration metrics there are optimistic. The pretrained INT8 probe uses the matching pretrained floating model's temperature; it is not compared with a trained checkpoint. Explicit `none` behavior and calibration changes are reported separately from final QA.

## Results

### Learnability and convergence

The first 32-case diagnostic exposed underfitting rather than a broken target permutation. Limited top-two-layer training reached only 37.5% after 480 updates. Rank-8 adapters reached 31/32 in 120 updates on the refined executor data; four additional updates after the final label refinement reached **32/32**, loss **0.102**. This is an overfit sanity check, not held-out evidence. Earlier label-audit records are preserved.

| Rung | Epochs / updates executed | Best epoch | Best / last validation loss | Best / last validation accuracy | Loop seconds | Peak allocated CUDA |
|---|---:|---:|---:|---:|---:|---:|
| Frozen reader + head | 16 / 2560 | 15 | 1.914 / 1.915 | 31.77% / 32.29% | 807.9 | 1298 MiB |
| Head + rank-8 reader adapters | 12 / 2064 | 11 | 0.323 / 0.328 | 97.92% / 97.40% | 1182.0 | 1820 MiB |

The head used LR 3e-4, micro-batch 2, effective batch 8; it remained substantially underfit. The adapter continuation started from the selected head checkpoint, used 1,376 rows (1,280 natural MetaQA + 96 factual-schema decisions), head LR 3e-4, adapter LR 1e-4, micro-batch/effective batch 8, and 30,110,467 parameters marked trainable. The unused action head is included in that nominal count but receives no soft-CE gradient. Original reader weights remain frozen. The selected adapter checkpoint is epoch 11, not the last epoch.

Full native training accuracy at the selected checkpoints was 38.20% for the head and 98.75% for adapters; the latter also scored 100% on its 96-row factual supplement. Last mixed-training accuracy was 98.84%, versus 97.40% last native validation accuracy. The final few validation epochs were near a plateau; no test-driven retraining or further parameter search followed.

| Held-out choice evaluation | n | Pretrained | Frozen head | Selected adapters |
|---|---:|---:|---:|---:|
| TRAIN-held-out seed identities | 192 | 18.75% | 31.77% | 97.92% |
| Unseen natural templates | 128 | 28.91% | 26.56% | 92.97% |
| Held compositions | 128 | 22.66% | 32.03% | 82.81% |
| Natural MetaQA DEV | 90 | 24.44% | 32.22% | 97.78% |
| Unseen fictional library | 120 | 37.50% | 37.50% | 53.33% |
| Unseen fictional organization | 120 | 66.67% | 57.50% | 73.33% |

The row-disjoint 2Wiki TRAIN-generated validation decisions improved from 15.63% with the selected frozen head to 96.88% after the adapter/data continuation. This uses explicit chain wording and shared relation names, so it is not natural 2Wiki QA or unseen-schema proof. The fictional-schema scores remain a material limit on generic transfer.

Data auditing checked all 1,818 native rows and 128 source-grounded 2Wiki rows. There were zero TRAIN/validation seed overlaps, zero exact template-holdout overlaps, and zero conflicting canonical labels for identical meaningful inputs. The 1,280 natural training rows contain **648 distinct masked-question/option sets** and 142 multi-positive rows. Training has 26.64% none targets versus 10% in natural DEV: the omission intervention is intentionally harder and does not match deployment prevalence. These repetitions and that distribution difference remain limitations, rather than being counted as independent wording diversity.

### Natural symbolic development gate and precision

These rows execute a selected path over the native diagnostic KB, with no generator. They are not common-LLM answers or the corrected baseline. The diagnostic preserves exact-string identities and seven declared relations (43,230 entities / 134,291 facts); repository QA uses normalized identities and all nine relations (40,124 / 134,741). These protocols must not be merged.

| Condition, same 90 natural DEV questions | Set EM | Set F1 | Complete-query median / p95 |
|---|---:|---:|---:|
| Pretrained FP16 | 18.89% | 21.21% | 50.931 / 64.553 ms |
| Trained BF16 | 86.67% | 87.56% | 33.630 / 39.495 ms |
| Specialist NumPy planner | 97.78% | 99.76% | 0.042 / 0.131 ms |
| Question-only lexical control | 40.00% | 40.00% | 0.501 / 1.763 ms |

BF16 was selected before test QA: all trained floating modes had identical symbolic quality, and BF16 had the lower median among the two half-precision modes. The same trained FP32-resident/autocast reference measured 30.04 ms median with 2,319 MiB peak allocation; FP16 measured 35.45 ms, BF16 33.63 ms, both with about 843 MiB peak allocation and 960 MiB reserved. This demonstrates the memory saving, not a reliable floating-point speedup. Before/after-checkpoint timing occurred in different sessions; its difference is not a causal neural speedup from training. Graph edge visits fell from roughly 550 to 11.5 as choices improved.

Merging the real trained adapters preserved both tested choices, with maximum FP32 logit difference 9.12e-6. The merged model remains 421,293,827 parameters. The ontology-specific NumPy specialist is still much faster and stronger on MetaQA. It is a control, **not** the generic corrected-hybrid baseline used for the objective.

**Actual quantization evidence, pretrained only:** CUDA INT8 activated all 112 encoder linears, reduced parameter storage from about 804 to 476 MiB plus 1.1 MiB scales, and peak allocation from 840 to 519 MiB. Median complete query time increased from **50.93 to 187.68 ms** (3.69x slower); symbolic F1 changed from 21.21% to 20.38%. This real supported Windows backend worked but did not help latency in this probe. The later user instruction stopped further integer work, so the trained model was not quantized.

On native validation, FP16 temperature 1.413 lowered NLL from 0.321 to 0.286, but ECE worsened from 0.040 to 0.067 and Brier from 0.0645 to 0.0660. It was not promoted to a risk guarantee or used to tune a test rejection threshold. QA uses the model's explicit none choice and a fixed zero plan-confidence threshold.

### Matched same-LLM test QA

Six fresh TEST questions per hop exclude prior framework_v8/matched_v7 evaluation IDs. Sampling, checkpoint, BF16 precision and all configurations were frozen before test answering. Every condition uses the same pre-existing **qwen2:1.5b Q4_0**, temperature 0, seed 42, context capacity 8,192 and output ceiling 512, with nomic-embed-text F16 query embeddings. Full model digests and Ollama 0.40.14 are in the compact metrics. No new generator quantization, paid API or remote GPU was used.

QA warms every retrieval condition on synthetic questions and makes two generator warmups before timing. The starting system rotates for each measured question. Automatic Ollama prefix/KV reuse can remain; this is a warm, sequential, co-resident service comparison, not an isolated cold-start or concurrency study.

The baseline is the corrected dense-plus-graph pipeline with 12,000 context characters. The four optimized controls use the same 6,000-character context builder and capsule routing/index; `Full` permits full-graph path access, while `Caps` restricts traversal to selected capsule edges. Thus `Full+L` is a full-graph planner control within the optimized implementation, **not** an otherwise identical hybrid baseline with one component switched. The 2x2 comparisons isolate incremental planner and traversal-scope effects within that implementation. Overall speedup over baseline also includes avoiding redundant dense native-fact scans and changing evidence budgets.

| Hop | Condition | Answer EM | Answer F1 | Total mean | Median / p95 |
|---|---|---:|---:|---:|---:|
| 1hop | Corrected hybrid baseline | 0.0% | 28.6% | 4.323 s | 4.585 / 4.729 s |
| 1hop | Full, no Laya | 16.7% | 34.7% | 0.971 s | 0.386 / 3.530 s |
| 1hop | Full + Laya | 50.0% | 50.0% | 0.285 s | 0.239 / 0.514 s |
| 1hop | Caps, no Laya | 0.0% | 38.7% | 0.334 s | 0.292 / 0.476 s |
| 1hop | Caps + Laya | 50.0% | 58.3% | 0.275 s | 0.256 / 0.335 s |
| 2hop | Corrected hybrid baseline | 0.0% | 5.4% | 4.152 s | 4.664 / 4.709 s |
| 2hop | Full, no Laya | 16.7% | 45.6% | 0.387 s | 0.295 / 0.555 s |
| 2hop | Full + Laya | 33.3% | 68.9% | 0.431 s | 0.303 / 0.783 s |
| 2hop | Caps, no Laya | 16.7% | 32.2% | 0.266 s | 0.260 / 0.323 s |
| 2hop | Caps + Laya | 16.7% | 34.4% | 0.854 s | 0.294 / 3.386 s |
| 3hop | Corrected hybrid baseline | 0.0% | 4.4% | 3.495 s | 4.609 / 4.811 s |
| 3hop | Full, no Laya | 0.0% | 31.0% | 0.366 s | 0.335 / 0.449 s |
| 3hop | Full + Laya | 33.3% | 46.0% | 0.410 s | 0.429 / 0.559 s |
| 3hop | Caps, no Laya | 16.7% | 23.8% | 0.834 s | 0.309 / 3.402 s |
| 3hop | Caps + Laya | 16.7% | 23.8% | 0.833 s | 0.288 / 3.435 s |

| Hop | Same-planner condition | F1 retained vs baseline | Total speedup | CPU ratio | Combined model-time proxy ratio | EM retention |
|---|---|---:|---:|---:|---:|---|
| 1hop | Full + Laya | 175.1% | 15.16x | 0.127 | 0.049 | undefined |
| 1hop | Caps + Laya | 204.3% | 15.73x | 0.131 | 0.049 | undefined |
| 2hop | Full + Laya | 1281.3% | 9.63x | 0.126 | 0.089 | undefined |
| 2hop | Caps + Laya | 640.7% | 4.86x | 0.231 | 0.196 | undefined |
| 3hop | Full + Laya | 1053.7% | 8.52x | 0.224 | 0.092 | undefined |
| 3hop | Caps + Laya | 545.8% | 4.19x | 0.345 | 0.230 | undefined |

Ratios below one mean less measured work. CPU includes the Python driver and the local Ollama process tree. The combined model-time proxy adds synchronized Laya inference time to reported embedding/generator evaluation time; it mixes timing indicators and is not a FLOP or energy count. Laya candidate creation, packing, transfers, graph execution, fallback and context construction are all inside total query time. All conditions retain the selector in memory, including controls that do not call it, so these rows do not establish baseline-only deployment memory.

**The joint target is not established.** All baseline EM values were zero, so none of the EM ratios can be assessed. F1/cost point checks pass against this weak baseline on these samples; they are not an absolute 80% accuracy result or a broad GRAG claim. Output-limit hits and RAM flags are retained in the metrics. Thirty late three-hop rows were below 768 MiB free host RAM (minimum 283 MiB); CPU counters remained stable, but three-hop timing is memory-limited. The sample is too small for strong statistical conclusions, and sub-10 ms differences are not evidence of a speedup.

### What planner and capsules contributed

- Adding Laya to the Full control raised answer F1 by **15.3 / 23.3 / 15.0 percentage points** for one/two/three hops. The two-/three-hop full-graph controls used slightly more time and CPU than their planner-free counterparts; the gain is a quality/cost trade-off, not free computation.
- With capsules, planner F1 gains were **19.7 / 2.2 / 0.0 points**. Two-hop Caps+Laya was slower and did more CPU work than Caps without Laya; three-hop F1 did not improve. This does not justify a universal capsule+Laya default.
- Restricting the **same** planner from Full to Caps changed LLM F1 by **+8.3 / -34.4 / -22.2 points**. The one-hop total-time difference was only about 10 ms and is inconclusive; two-/three-hop restrictions also increased mean generation time. Missing useful facts and bounded fallback matter more than model choice alone.
- Runtime scope assertions checked **28 planned executions**, including **14 genuinely capsule-constrained executions**, with zero violations. Capsule fallback also forbids a full seed graph and asserts that returned edges belong to selected capsules. No unrestricted legacy executor was mislabeled as capsule-constrained.

| Hop | Full + Laya planned-endpoint F1 | Caps + Laya planned-endpoint F1 |
|---|---:|---:|
| 1hop | 100.0% | 75.0% |
| 2hop | 83.3% | 58.3% |
| 3hop | 50.0% | 16.7% |

This last table is a **separate symbolic diagnostic on the same test questions**, not common-LLM QA or a separately timed answer protocol. The generator can lose correct endpoints or recover partial answers through fallback. Full+Laya used 4 fallback searches; Caps+Laya used 8. The measured gate made 36 selector forwards, 90 uncached query-embedding calls and 90 generator calls; two additional generator warmups were outside query measurements. No answer cache or gold query-planning input was used.

Most overall savings came from smaller evidence and output, rather than cheaper kernel arithmetic. For example, one-hop baseline prompts averaged 4,950 tokens and outputs 465; Caps+Laya averaged 118 and 22. Both had the same 512-token output ceiling. The baseline hit that ceiling on **14/18** questions (5/6, 5/6 and 4/6 by hop); Full+Laya had zero hits and Caps+Laya had two. The small generator and its output-limit behavior make this repository baseline weak; this is not a canonical published GRAG comparison.

### Cost, limits and stopping decision

The two broad training loops took 807.9 + 1,182.0 seconds including epoch validation/checkpointing. Including the preserved diagnostic loops, measured training-loop time was about **48.6 minutes**. Setup, task preparation, cold loads and final full evaluations are additional and not all separately timed. Baseline index preparation took 180.0 s and capsule preparation 47.5 s, using cached historical corpus vectors with zero fresh corpus-embedding calls; these are not full cold embedding costs.

Real document QA subsequently ran through the frozen source-bundle transfer gate described above. A trained factual relation-extraction/path-planning interface for documents is still missing; that zero-shot bundle role does not supply one. The factual 2Wiki TRAIN supplement is training/controlled-walk evidence only, and fictional library/organization fixtures remain diagnostics. The model can learn on this laptop; the older two-epoch result cannot rule it out. Current evidence supports the opt-in native selector while backing off from a general document/capsule default. The joint target is unassessable on sampled MetaQA EM and misses document quality at the measured point estimates.

Validation: eleven focused functional tests pass, input/source/label/split audits pass, real adapter-merge checks pass, and all new Python scripts compile. All experiment Python jobs exited. Both Ollama models were verified unloaded; the native gate's owned server PID/path/start time were verified before stopping it, and its hidden console also exited. The document gate reused a different idle existing server and left it running without loaded models. No unrelated app was stopped, no PR was created and no large artifact was pushed.

## Reproduction and artifacts

From this checkout, run jobs sequentially:

```powershell
./scripts/setup_laya_followup.ps1
& .venv-laya/Scripts/python.exe scripts/laya_followup.py --stage prepare
# Tiny diagnostic history is retained in the ignored label-audit directories.
& .venv-laya/Scripts/python.exe scripts/laya_followup.py --stage sanity-adapter
& .venv-laya/Scripts/python.exe scripts/laya_followup.py --stage probe --skip-quant
& .venv-laya/Scripts/python.exe scripts/laya_followup.py --stage train
& .venv-laya/Scripts/python.exe scripts/laya_followup_wiki_train.py
& .venv-laya/Scripts/python.exe scripts/laya_followup.py --stage adapter --wiki-train --micro-batch 8
& .venv-laya/Scripts/python.exe scripts/laya_followup.py --stage precision --skip-quant
& .venv-laya/Scripts/python.exe scripts/laya_followup.py --stage controls
& .venv-laya/Scripts/python.exe scripts/audit_laya_followup_data.py
& .venv-laya/Scripts/python.exe scripts/laya_followup_qa.py
& .venv-laya/Scripts/python.exe scripts/laya_document_transfer.py --dataset 2wiki --questions 20 --wiki-rows 512
& .venv-laya/Scripts/python.exe scripts/laya_document_transfer.py --dataset multihop_rag --questions 20
& .venv-laya/Scripts/python.exe scripts/report_laya_document_transfer.py
& .venv-laya/Scripts/python.exe scripts/report_laya_followup.py
```

The recorded earlier INT8 probe used `--stage probe` before the user's stop request; reproducing it is optional and is not part of the remaining training-focused sequence above.

Setup copies the prior pinned source and checkpoint into this checkout before any library can repair a tokenizer config or produce build metadata. It creates a separate `.venv-laya` using the existing CUDA packages, installs Laya without dependency resolution, and installs only the pinned INT8 backend. Shared CUDA/Pillow packages are preserved. The shared environment was not upgraded. The local Ollama service had stopped before QA; a tracked hidden instance was started with one parallel slot and two resident-model slots, then unloaded/stopped after measurement. The data path can be overridden with `--data`; base and output paths are also configurable. `--init` resumes experimental weights with an explicitly restarted optimizer/scheduler, rather than claiming an exact optimizer-state resume.

Compact outputs are [metrics](laya_followup_metrics.json) and [learning/precision curves](laya_followup_curves.png). Generated tasks, provenance, source hashes, per-request rows, recoverable best/last deltas and intermediate diagnostic records remain ignored under `artifacts/cache/laya_followup/run/`. Large weights, environments and caches are not committed or pushed. Production defaults and the original pilot remain unchanged.

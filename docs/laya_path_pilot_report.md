# Laya path-selector feasibility experiment

**Verdict: BACK-OFF after the bounded head-only experiment.** ModernBERT runs comfortably on the laptop GPU, but this training run did not improve held-out decisions or natural-question answers. It added substantial query work compared with the existing cheap planner. The requested combination of faster total QA, less work, and at least 80% corrected-baseline answer retention is **not demonstrated**. Production behavior is unchanged.

## What actually ran

On 28 November 2026, in the isolated `t3/laya-graphrag-path-selector` checkout:

- Current Laya package **0.5.6**, source commit `309f865eb2373ffaf1b9e375f30496841492d7b0`.
- Explicit English checkpoint `convaiinnovations/laya`, revision `246177e5cb70334c9831c0730864a93c836aac8f`, rather than an implicit package default.
- Measured architecture: **421,293,827 parameters**: 394,781,696 in ModernBERT-large and 26,512,131 outside the encoder. The decision head has two transformer layers and scores dynamically supplied option markers; it is not a fixed MetaQA label classifier.
- Windows 11, Python 3.12.16, PyTorch 2.9.1+cu128, Transformers 4.57.3, RTX 4050 Laptop 6 GB, 16 GB host RAM. Eager SDPA, fp32 resident weights with CUDA fp16 autocast, explicit synchronization, four host threads, compilation disabled.
- Isolated `.venv-laya` reusing existing CUDA packages; Laya installed without dependency upgrades. Pillow remains **12.3.0**. No Vega, vision, TileLang, paid API, remote GPU or cloud training was used.
- One training run: 960 decisions, two epochs, micro-batch 1, accumulation 16, **120 optimizer updates**, soft cross-entropy, head LR 0.0001, option-order augmentation. Encoder gradients disabled and excluded from the optimizer. Sampled encoder values stayed unchanged; head parameters demonstrably changed.

The official [model card](https://huggingface.co/convaiinnovations/laya/tree/246177e5cb70334c9831c0730864a93c836aac8f), [pinned package source](https://github.com/NandhaKishorM/laya/tree/309f865eb2373ffaf1b9e375f30496841492d7b0), [fine-tuning documentation](https://nandhakishorm.github.io/laya/finetune/) and [notebook](https://github.com/NandhaKishorM/laya/blob/309f865eb2373ffaf1b9e375f30496841492d7b0/notebooks/laya_finetune_typed_decisions_2xT4_kaggle.ipynb) were checked. Classic checkpoint/package licensing is Apache-2.0. Current package defaults can also select a Vega engine using a 0.8B reader; that engine was not benchmarked here. The final user preference was to prioritize ModernBERT. No measured Vega speed or accuracy claim is made.

## Training data and honest holdouts

The only factual training source was the read-only native `kb.txt`, SHA-256 `9b4d3b3066266075ad1577b4beed68e6e112e76e1a29ed2cb00a2896d2b792af`. The prototype uses seven declared relations: 134,291 facts and 43,230 exact-string entity identities. Rating/vote relations are omitted. These counts differ from the repository graph because its adapter normalizes entity IDs; this diagnostic adjacency is not a replacement baseline index.

Questions were generated from actual directed KB walks. Every task records original KB line numbers, and all **1,200** native task paths passed provenance checks. No natural benchmark question, answer, question-type label or gold hop label trained the head. Generated task text explicitly asks for a chain; that is an intentionally easier learning diagnostic.

The native development sets contain 120 held-out relation-composition tasks and 120 held-out target-relation tasks. Training excludes the target relations `has_genre`, `has_tags`, `release_year` and two declared relation compositions. Seed identities and question-construction templates are disjoint. Those held-out relation names can still appear as negative options during training, so this is not complete ontology isolation. A separate frozen probe uses **two entirely unseen schemas**, library and organization, 120 tasks each. Its source graphs are explicitly fictional authored fixtures, not evidence of real cross-domain QA quality.

Each request gets up to seven schema-valid directed paths plus `none`. Options include competing relations, directions and lengths; their positions and meaningless IDs are shuffled. Generation uses question text and indexed KB types, at most three hops and 256 schema states. Gold paths are never injected into a shortlist. There were 192 initial shortlist misses across the native tasks; additional deliberate omissions test abstention. This is also a candidate-generation limitation, not purely a model failure.

The complete input layout is `[CLS] choice question: instructions [SEP] [MASK] option ... [SEP] question state [SEP]`. The configured maximum is 512 tokens, with a 256-token head allowance to preserve options. Native task means were 102–117 tokens. All measured inputs passed checks for distinct option spans and untruncated states. Exact token IDs, masks, text and marker positions are saved in the compact metrics file.

## Learning and transfer results

These percentages score candidate selection, not final QA:

| Evaluation | n | Pretrained | Head tuned | Cheap lexical control |
|---|---:|---:|---:|---:|
| Training tasks, inference evaluation | 960 | 68.65% | 68.85% | 72.92% |
| Held-out compositions | 120 | 54.17% | 54.17% | 53.33% |
| Held-out target relations | 120 | 81.67% | 81.67% | 82.50% |
| Unseen fictional library schema | 120 | 37.50% | 37.50% | 83.33% |
| Unseen fictional organization schema | 120 | 62.50% | 62.50% | 85.00% |

The model often follows a supplied matching path but fails to abstain when it is absent: tuned abstention accuracy is 1.79% on composition tasks and 19.05% on held-out relation tasks. All held-out decision scores were unchanged by training. This demonstrates no useful gain from **this budget and dataset**, not that all fine-tuning is impossible. Calibration was not fitted: there is no improvement worth deploying or threshold-tuning.

## Natural-question development gate

Twenty natural MetaQA **development** questions per hop were selected with fixed seeds, 60 total. The head was frozen before scoring. Only question text and KB contents enter candidate generation and execution; answers and hop grouping are consulted after execution for scoring. There are zero generator calls and zero fallback calls. Consequently these scores are **symbolic endpoint diagnostics**, not the corrected hybrid GraphRAG baseline or an end-to-end QA comparison.

| Selector, common full-KB executor | Set EM | Set F1 | Mean selection + execution | Median / p95 | Mean graph edge visits |
|---|---:|---:|---:|---:|---:|
| Pretrained Laya | 18.33% | 22.81% | 99.94 ms | 97.43 / 108.53 ms | 254.55 |
| Head-tuned Laya | 18.33% | 22.81% | 94.60 ms | 94.62 / 106.01 ms | 254.55 |
| Existing MetaQA-trained NumPy planner | 83.33% | 97.94% | 0.225 ms | 0.151 / 0.494 ms | 23.10 |
| Question-only lexical selector | 36.67% | 45.34% | 1.845 ms | 1.827 / 2.654 ms | 205.82 |

The cheap trained planner is ontology-specific; its strength does not establish domain generalization. Nevertheless Laya did not improve this native development gate and visited roughly eleven times as many edges. Its measured process CPU averaged 86.46 ms/query. The cheap planner's per-query CPU timer returned zeros because Windows process CPU resolution is coarse; this must not be read as literally zero work. No GPU FLOP or energy count was measured.

An earlier development diagnostic excluded immediate inverse repeats. Code inspection showed those can represent valid co-actor/co-author queries, so the natural gate was rerun with repeated relations allowed, with **no retraining or threshold changes**. The earlier pretrained/tuned F1 was 41.59% for both; it is retained in the metrics, not silently discarded. The final broader candidate pool made selection harder. Candidate screening and wording transfer therefore remain material blockers. This was development debugging; no test set was used or tuned against.

## Runtime and memory

Training took **131.30 seconds**. Epoch losses changed from 0.9992 to 0.9594. Peak training allocation was 2,025 MiB, reserved CUDA memory 2,506 MiB. Frozen inference probes peaked around 2,417 MiB allocated and 2,600 MiB reserved. Free host RAM remained roughly 3.9–4.1 GiB in later probes; process RSS was about 1.9–2.3 GiB. Platform and memory feasibility passed.

On the diverse native generated tasks, tuned complete selector plus graph execution averaged 49–52 ms, median 49–50 ms, p95 62–67 ms. Candidate creation was about 0.25 ms, packing/transfers 1.6 ms, synchronized inference 47–50 ms, graph execution about 0.02–0.03 ms. Each neural query uses one forward pass. Four warmup requests precede each evaluation; raw per-request data and median/p95 are retained. Sequential condition order, a shared laptop and different candidate lengths can change timings. The small before/after timing differences are not evidence of a training speedup.

Model download was 842,609,210 bytes and took 284.77 seconds. Cold model loads took about 12–18 seconds, outside warm query measurements. The original model and trained head stay in ignored experiment storage.

## Why stop before full QA and capsules

Around 50–100 ms of added planning could fit within the previous repository's second-scale total latency. **Runtime alone does not prove a no-go.** The failed value gate is the absence of learned improvement, weak real-question transfer, more graph work, and no document grounding path. It does not justify spending more laptop time on generator benchmarks, quantization or larger training.

The repository document constructor/extractor provides co-occurrence, `MENTIONS` and `NEXT_CHUNK` links. These are not facts such as `authored_by` or `born_in`. No factual labels were invented from those walks and no new extraction system was built. Source-grounded document relation extraction would be separate work before real cross-domain path-selector supervision is possible.

No fresh matched baseline/full-graph versus capsule-constrained **LLM QA** study ran, because the pilot did not pass the gate. Corrected-baseline EM/F1 retention, total QA speedup and genuine capsule contribution are therefore **unmeasured**, not zero or successful. The old planner can traverse full-KB adjacency unless `allowed_edge_ids` restricts it. The new standalone executor has an explicit allowed-source-line constraint, covered by a functional check, but it was not benchmarked as capsules. No full-graph symbolic gain is attributed to capsules.

## Reproduce and locate outputs

Run from this checkout, sequentially. The setup script downloads only pinned source/checkpoint files and never upgrades the shared environment:

```powershell
./scripts/setup_laya_pilot.ps1
$kb = 'D:/Coding/S7/Final - yr - multi sub/data/datasets/metaqa/MetaQA-20260620T102858Z-3-006/MetaQA/kb.txt'
& .venv-laya/Scripts/python.exe scripts/laya_path_pilot.py --kb $kb --stage prepare
& .venv-laya/Scripts/python.exe scripts/laya_path_pilot.py --kb $kb --stage pilot
& .venv-laya/Scripts/python.exe scripts/laya_path_pilot.py --kb $kb --stage train
& .venv-laya/Scripts/python.exe scripts/laya_schema_probe.py
& .venv-laya/Scripts/python.exe scripts/laya_native_dev_gate.py --kb $kb
& .venv-laya/Scripts/python.exe scripts/report_laya_pilot.py --kb $kb
```

The report aggregator retains the earlier no-repeat development result when present, for audit. A clean rerun does not require it. Seeds, effective configs, environment, artifact hashes and compact measurements are committed in `docs/laya_path_pilot_metrics.json`. Full generated tasks, provenance, sample IDs, per-request rows, exact packing and `head.safetensors` are under `artifacts/cache/laya/run/`. Weights, raw output and the environment are ignored. No original input or prior worktree was edited.

Validation: three focused functional tests pass (dynamic unseen schema, direction/scope restrictions, shuffled IDs, valid inverse-repeat paths); all experiment scripts compile; provenance/split audit passes. All training/inference processes exited normally. A final read-only Windows process inventory found **no Python processes**; models are unloaded and no Ollama model was loaded by this experiment. No PR or large-artifact push was made.

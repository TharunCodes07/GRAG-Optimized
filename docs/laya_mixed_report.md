# Mixed Laya V1: measured training and matched QA

All three dataset families completed. The near-perfect choice validation is **not persuasive evidence of reasoning**: a question/evidence-blind passage-reference-frequency rule reaches 100% on document validation and 91.8% on MetaQA. The curriculum has a strong candidate-construction shortcut. These small held-out answer tests therefore determine the practical result. The quality target is at least 80% relative baseline EM **and** F1, with zero denominators undefined.

**Verdict: BACK OFF from adopting this selector. The all-source objective failed.** Full+Laya retained only 33.2% of baseline F1 on 2Wiki and 53.5% on MultiHop. Caps+Laya retained 67.2% / 90.6% F1, but EM retention was 33.3% / 77.8%, below 80% on both. MetaQA beat the weak common-generator baseline, yet Laya lost substantial two-/three-hop F1 against the matched no-selector evidence control. Better source candidates account for much of the native gain. Choice learning did not establish useful general evidence selection.

## Training

Fresh pinned pretrained base 246177e5cb70334c9831c0730864a93c836aac8f; SDK 0.5.6 source 309f865eb2373ffaf1b9e375f30496841492d7b0. Rank-8 reader adapters plus decision head; BF16 reader/autocast, FP32 trainables; no new integer quantization. All 19,093 TRAIN records used, no filtering; full 2,085 validation records assessed at the selected checkpoint. Per-record 128–2048 budgets and head256 preserve complete state/options. Source-weighted soft CE, shuffled choices and matching probability permutation; effective batch16; AdamW, clipping1, LR warmup/cosine. Config in metrics records microbatch sizes, exact hashes, source weights, IDs and epoch cap.

Executed at least 2000 updates (last logged count; fewer than 2200); selected/saved update 1800, about 1.5 dataset passes. The user stopped the active run after about 1.7 passes and requested testing; unsaved later updates were discarded. Selected checkpoint reached after 68.8 training/validation-loop minutes. Checkpoint SHA256 `3208260c8c4a3e4896575602334db7f2ee91f050937153a8c17f3e3134a673ed`; pinned base file SHA256 `891102d372688fc2a094dac56a384bc537b87c63f21f9f3dac0be2b7cbc8d86c`. Validation checkpoint selection uses the same fixed category-stratified sample (120 MetaQA,120 2Wiki,119 MultiHop); full validation is a separate fuller diagnostic, not QA. Loss includes target entropy for multiple valid bundles.

The largest-bundle rule scores only 34.5–38.4%, since construction equalizes fact counts. A stronger content-blind rule sums each option's passage-reference frequencies across choices: 100% on all 1,329 2Wiki and 119 MultiHop validation decisions; 91.8% on 637 MetaQA (92.2% expected random tie handling). It reads neither the question nor evidence text. This explains why perfect validation can coexist with weak real QA. No dataset rebuild or additional training was attempted after this diagnostic.

| Source | Curve n | Pretrained accuracy | Selected curve accuracy | Full val n | Full val accuracy | Full val CE |
|---|---:|---:|---:|---:|---:|---:|
| metaqa | 120 | 45.0% | 100.0% | 637 | 99.8% | 0.735 |
| 2wiki | 120 | 36.7% | 100.0% | 1329 | 100.0% | 0.697 |
| multihop_rag | 119 | 36.1% | 100.0% | 119 | 100.0% | 0.697 |

![Learning curves](laya_mixed_curves.png)

## Fresh common-generator answers

Corrected repository dense+graph hybrid baseline; same local qwen2:1.5b, temperature0, seed42, output limit512, context8192 and evidence-only prompt in every condition. Existing generator file is Q4_0; Laya itself is floating point throughout. MetaQA uses answer-set EM/F1; document datasets use answer EM/token F1. No symbolic endpoints replace the generator. Conditions rotate per question, two retrieval/selector warmups plus generator warmup; CUDA synchronization bounds selector work. Totals include retrieval, candidate generation, packing/transfers, selection, context construction/fallback and generation. No query answer cache. Corpus: native full KB, fixed512 2Wiki validation context rows independently of question count, all609 MultiHop documents. Exact IDs/questions and corpus sizes are in compact metrics. Historical result IDs and V1 IDs/question texts are excluded.

| Group | Condition | n | EM | F1 | Relative EM / F1 vs baseline |
|---|---|---:|---:|---:|---|
| metaqa_1hop | baseline | 20 | 5.0% | 33.9% | 100.0% / 100.0% |
| metaqa_1hop | full_no_selector | 20 | 30.0% | 55.8% | 600.0% / 164.5% |
| metaqa_1hop | full_laya | 20 | 35.0% | 57.5% | 700.0% / 169.4% |
| metaqa_1hop | capsule_no_selector | 20 | 35.0% | 61.5% | 700.0% / 181.2% |
| metaqa_1hop | capsule_laya | 20 | 25.0% | 55.5% | 500.0% / 163.5% |
| metaqa_2hop | baseline | 20 | 0.0% | 10.6% | undefined / 100.0% |
| metaqa_2hop | full_no_selector | 20 | 30.0% | 48.3% | undefined / 454.2% |
| metaqa_2hop | full_laya | 20 | 5.0% | 21.2% | undefined / 199.7% |
| metaqa_2hop | capsule_no_selector | 20 | 25.0% | 41.1% | undefined / 386.3% |
| metaqa_2hop | capsule_laya | 20 | 15.0% | 24.8% | undefined / 232.7% |
| metaqa_3hop | baseline | 20 | 0.0% | 8.9% | undefined / 100.0% |
| metaqa_3hop | full_no_selector | 20 | 25.0% | 34.3% | undefined / 385.5% |
| metaqa_3hop | full_laya | 20 | 15.0% | 24.9% | undefined / 278.9% |
| metaqa_3hop | capsule_no_selector | 20 | 5.0% | 25.0% | undefined / 280.7% |
| metaqa_3hop | capsule_laya | 20 | 0.0% | 10.6% | undefined / 118.8% |
| 2wiki | baseline | 20 | 30.0% | 35.7% | 100.0% / 100.0% |
| 2wiki | full_no_selector | 20 | 5.0% | 14.4% | 16.7% / 40.4% |
| 2wiki | full_laya | 20 | 5.0% | 11.9% | 16.7% / 33.2% |
| 2wiki | capsule_no_selector | 20 | 10.0% | 17.3% | 33.3% / 48.4% |
| 2wiki | capsule_laya | 20 | 10.0% | 24.0% | 33.3% / 67.2% |
| multihop_rag | baseline | 20 | 45.0% | 45.1% | 100.0% / 100.0% |
| multihop_rag | full_no_selector | 20 | 25.0% | 31.7% | 55.6% / 70.2% |
| multihop_rag | full_laya | 20 | 15.0% | 24.2% | 33.3% / 53.5% |
| multihop_rag | capsule_no_selector | 20 | 25.0% | 36.6% | 55.6% / 81.0% |
| multihop_rag | capsule_laya | 20 | 35.0% | 40.9% | 77.8% / 90.6% |

## Total query time and work

CPU and model-service seconds are labelled proxies, not total GPU FLOPs, energy or all hardware work. The combined model proxy adds synchronized Laya inference to embedding/generator reported durations. Mean prompt/output tokens are generator tokens; selector tokens/calls, dense scoring MAC estimates, memory minima, low-memory rows and CPU-counter stability are in metrics/raw rows. Smaller contexts can save generator time independently of Laya or capsules. All rows, including slow/resource-limited rows, are retained.

| Group | Condition | Total seconds mean / median / p95 | Prompt / output tokens | CPU / model proxy seconds | Min free host MiB |
|---|---|---|---|---|---:|
| metaqa_1hop | baseline | 2.975 / 4.504 / 5.071 | 4992 / 278 | 3.116 / 2.775 | 300 |
| metaqa_1hop | full_no_selector | 0.399 / 0.348 / 0.622 | 94 / 21 | 0.438 / 0.155 | 239 |
| metaqa_1hop | full_laya | 0.372 / 0.376 / 0.504 | 91 / 20 | 0.772 / 0.198 | 232 |
| metaqa_1hop | capsule_no_selector | 0.237 / 0.245 / 0.303 | 102 / 20 | 0.280 / 0.150 | 232 |
| metaqa_1hop | capsule_laya | 0.430 / 0.283 / 0.359 | 100 / 45 | 0.890 / 0.345 | 296 |
| metaqa_2hop | baseline | 3.461 / 4.615 / 5.512 | 4850 / 307 | 3.688 / 3.217 | 268 |
| metaqa_2hop | full_no_selector | 0.465 / 0.455 / 0.667 | 117 / 20 | 0.519 / 0.194 | 232 |
| metaqa_2hop | full_laya | 0.423 / 0.389 / 0.634 | 107 / 17 | 0.935 / 0.203 | 232 |
| metaqa_2hop | capsule_no_selector | 0.257 / 0.262 / 0.382 | 118 / 21 | 0.291 / 0.163 | 273 |
| metaqa_2hop | capsule_laya | 0.346 / 0.280 / 0.664 | 111 / 19 | 0.820 / 0.250 | 271 |
| metaqa_3hop | baseline | 3.879 / 4.629 / 4.904 | 4909 / 391 | 4.116 / 3.623 | 322 |
| metaqa_3hop | full_no_selector | 0.916 / 0.583 / 3.519 | 168 / 75 | 1.032 / 0.589 | 309 |
| metaqa_3hop | full_laya | 0.791 / 0.451 / 3.577 | 137 / 69 | 1.422 / 0.533 | 320 |
| metaqa_3hop | capsule_no_selector | 0.976 / 0.332 / 3.741 | 140 / 124 | 1.057 / 0.868 | 298 |
| metaqa_3hop | capsule_laya | 0.800 / 0.274 / 3.604 | 107 / 92 | 1.293 / 0.701 | 298 |
| 2wiki | baseline | 1.024 / 0.810 / 1.001 | 4121 / 36 | 1.116 / 0.906 | 1156 |
| 2wiki | full_no_selector | 0.318 / 0.310 / 0.377 | 299 / 13 | 0.340 / 0.142 | 1052 |
| 2wiki | full_laya | 0.372 / 0.323 / 0.689 | 301 / 16 | 0.919 / 0.214 | 1052 |
| 2wiki | capsule_no_selector | 0.434 / 0.250 / 0.594 | 313 / 40 | 0.505 / 0.309 | 1048 |
| 2wiki | capsule_laya | 0.286 / 0.299 / 0.336 | 308 / 15 | 0.839 / 0.183 | 1177 |
| multihop_rag | baseline | 1.082 / 0.721 / 4.258 | 3864 / 58 | 1.159 / 0.961 | 668 |
| multihop_rag | full_no_selector | 0.301 / 0.298 / 0.382 | 440 / 8 | 0.321 / 0.105 | 579 |
| multihop_rag | full_laya | 0.343 / 0.343 / 0.410 | 448 / 5 | 0.905 / 0.178 | 504 |
| multihop_rag | capsule_no_selector | 0.275 / 0.252 / 0.440 | 455 / 10 | 0.304 / 0.118 | 504 |
| multihop_rag | capsule_laya | 0.631 / 0.322 / 3.546 | 457 / 58 | 1.173 / 0.483 | 680 |

## Capsule effect (same trained model)

- metaqa_1hop: Full→Caps EM 35.0%→25.0%; F1 57.5%→55.5%; mean time 0.372→0.430s.
- metaqa_2hop: Full→Caps EM 5.0%→15.0%; F1 21.2%→24.8%; mean time 0.423→0.346s.
- metaqa_3hop: Full→Caps EM 15.0%→0.0%; F1 24.9%→10.6%; mean time 0.791→0.800s.
- 2wiki: Full→Caps EM 5.0%→10.0%; F1 11.9%→24.0%; mean time 0.372→0.286s.
- multihop_rag: Full→Caps EM 15.0%→35.0%; F1 24.2%→40.9%; mean time 0.343→0.631s.

Capsule choices are asserted to contain only facts/chunks from selected capsules. Full and capsule no-selector controls use exactly their corresponding candidate policy, pool, packing and first-bundle fallback. Native bundles contain full KB quotes from question-only schema walks; document bundles contain complete lexical-ranked sentences with complementary-source selection. Whole over-budget units/bundles are rejected with recorded counts; no gold support is injected. Some native proof bundles exceed the SDK's short-reference option budget and cannot be offered; this bounds realistic candidate recall.

## Candidate ceiling, scored after answering

For MetaQA this asks whether any offered bundle executes the annotated path to the complete annotated answer set with fact identity preserved. For documents it measures all annotated supporting text spans; unannotated proofs may exist. Null examples lack complete-support labels and remain in answer quality/timing; their ceiling denominator is undefined. These ceilings isolate retrieval/candidate failure from selecting the wrong available option.

Empty native candidate pools count as failed recall in all20 questions/group; they are not removed as unlabelled. Document support uses the repository's strict per-unit span-containment metric, which can undercount facts split across sentence units. Two MultiHop null questions were retained, giving18 labelled support-ceiling cases. Full native support was available in42/60 questions, but the selected bundle was complete in only18/60; capsule support was available in27/60 and selected in13/60. Thus both candidate coverage and selection fail. Native timing is especially resource-limited: free host RAM fell below768MiB in many rows, and the baseline hit the common512-token output limit often. All such rows remain in the results.

| Group | Condition | Any complete bundle | None/fallback decisions | Selector calls |
|---|---|---|---:|---:|
| metaqa_1hop | full_no_selector | 85.0% (20 labelled) | 0 | 0 |
| metaqa_1hop | full_laya | 85.0% (20 labelled) | 13 | 20 |
| metaqa_1hop | capsule_no_selector | 70.0% (20 labelled) | 2 | 0 |
| metaqa_1hop | capsule_laya | 70.0% (20 labelled) | 16 | 18 |
| metaqa_2hop | full_no_selector | 80.0% (20 labelled) | 0 | 0 |
| metaqa_2hop | full_laya | 80.0% (20 labelled) | 7 | 20 |
| metaqa_2hop | capsule_no_selector | 60.0% (20 labelled) | 0 | 0 |
| metaqa_2hop | capsule_laya | 60.0% (20 labelled) | 8 | 20 |
| metaqa_3hop | full_no_selector | 45.0% (20 labelled) | 0 | 0 |
| metaqa_3hop | full_laya | 45.0% (20 labelled) | 10 | 20 |
| metaqa_3hop | capsule_no_selector | 5.0% (20 labelled) | 2 | 0 |
| metaqa_3hop | capsule_laya | 5.0% (20 labelled) | 8 | 18 |
| 2wiki | full_no_selector | 5.0% (20 labelled) | 0 | 0 |
| 2wiki | full_laya | 5.0% (20 labelled) | 1 | 20 |
| 2wiki | capsule_no_selector | 10.0% (20 labelled) | 0 | 0 |
| 2wiki | capsule_laya | 10.0% (20 labelled) | 0 | 20 |
| multihop_rag | full_no_selector | 16.7% (18 labelled) | 0 | 0 |
| multihop_rag | full_laya | 16.7% (18 labelled) | 0 | 20 |
| multihop_rag | capsule_no_selector | 0.0% (18 labelled) | 0 | 0 |
| multihop_rag | capsule_laya | 0.0% (18 labelled) | 0 | 20 |

## Limits and reproduction

The sealed curriculum deliberately supplies annotation-complete choices and has **zero supervised null questions**. Real retrieval pools differ; choice-validation gains do not prove answer-quality gains. Source balancing does not establish unseen-domain, unseen-schema or all-pattern generalization. Seen dataset domains, small samples, one seed/model/hardware and shared laptop resource variation limit inference. No repeated test-driven training or parameter search was performed. Compared with the prior experiment, training role, candidate text/policy and fresh question IDs differ; this is **not a controlled before/after improvement claim**. Within this protocol use Full vs Full-no-selector for selector contribution and Full vs Caps with the same Laya for capsule contribution.

All500 measured answers and the three focused tests completed. Final process audit found zero owned experiment processes and an empty Ollama model-residency list; the existing service was left running. Windows11, Python3.12.16, torch2.9.1+cu128, Transformers4.57.3, Laya0.5.6 and Pillow12.3.0; RTX4050 Laptop6GB, host16GB. Exact final audit timestamp and package versions are in compact metrics.

Stage pretrained base/source locally using existing pinned cached files, create a system-site-packages venv, install the local SDK with `pip install --no-deps --no-build-isolation artifacts/cache/laya_mixed/source`. Reproduce the selected training point with `python scripts/laya_mixed_train.py --epochs 6 --max-updates 1800` (or `--resume` after a saved checkpoint). Original run was stopped on user request; `--finalize` assessed its saved best without optimizer updates. Run `python scripts/run_laya_mixed_qa.py` for all three sources sequentially, then `python scripts/report_laya_mixed.py`; `python scripts/laya_mixed_shortcuts.py` reproduces the cheap validation-only shortcut diagnostic. Three focused tests: `python -m pytest tests/test_laya_mixed.py`. All new weights/env/raw reports remain ignored under this checkout. Production defaults and original checkpoints are untouched.

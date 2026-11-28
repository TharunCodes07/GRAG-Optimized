# Matched GraphRAG comparison — semantic-pathway worktree

This evaluates the repaired repository dense-plus-graph baseline against the final semantic-enabled capsule pipeline. It is not an evaluation of Microsoft GraphRAG. No configuration was tuned using these test outcomes.

Measured outcome: the planned native-KB pipeline is 2.20–2.66x faster in retrieval and 3.34–6.46x faster with the same generator, with higher complete-answer accuracy. The document pipeline is not an accuracy-preserving optimization: MultiHop-RAG exact match falls from 58% to 24%, despite a 1.37x total-response speedup. Its mean retrieval latency is statistically unresolved versus the baseline.

## Baseline audit completed before measurement

- Fixed graph expansion stopping at its node budget before collecting remaining edges between already selected nodes. The budget still prevents adding more nodes.
- Fixed missing display names rendering as `None` instead of falling back to entity IDs, including the evaluator renderer.
- Fixed stopword-only entity names receiving an exact-entity ranking bonus through an empty token set.
- Verified native-KB indexing keeps the supplied graph authoritative instead of extracting a second graph from its fact documents. Both pipelines index the same MetaQA node and edge IDs.
- The baseline remains its own dense-plus-graph algorithm; it was not given the optimized pipeline’s trained relation planner. The planner-disabled ablation separates that additional capability.
- All 78 regression tests passed before the measured run.

## Protocol

- MetaQA: official test split, 200 stratified questions per hop; full 40,124-node / 134,741-edge KB.
- MultiHop-RAG: 100 held-out test-partition questions against all 609 articles.
- Generated-answer comparison: the same 50-question stratified subset per dataset/hop, with fresh retrieval immediately followed by the same Qwen2 1.5B generator. The three-hop subset additionally tests the optimized pipeline without its planner.
- Nomic embeddings for both systems; corpus embeddings may be reused, but every timed question embedding is uncached. Semantic routing remains enabled on all optimized queries. R-GCN is not enabled.
- Both systems use a 12,000-character context ceiling, identical answer prompts and system prompt, temperature 0, seed 42, 8,192 context tokens and a 512-token output ceiling.
- Systems run sequentially, rotating which system runs first for each question. Models and indexes are warmed before timing. Scoring and offline indexing are excluded from query timing.
- NumPy/OpenMP CPU thread pools are fixed to four threads for both systems. Embeddings and generation run through local Ollama on the GPU.
- Answer accuracy uses complete answer-set exact match for MetaQA and normalized exact match for MultiHop-RAG. MetaQA F1 is answer-set F1; document F1 is token F1.

Hardware: NVIDIA GeForce RTX 4050 Laptop GPU. Torch: 2.9.1+cu128.

## Retrieval latency

| Dataset | Questions | Baseline mean / p50 / p95 (ms) | Optimized mean / p50 / p95 (ms) | Mean speedup (95% interval) |
|---|---:|---:|---:|---:|
| metaqa_1hop | 200 | 95.7 / 82.4 / 141.0 | 43.5 / 43.7 / 61.9 | 2.20x (1.99–2.49) |
| metaqa_2hop | 200 | 110.0 / 102.6 / 152.9 | 41.3 / 38.7 / 63.3 | 2.66x (2.41–2.99) |
| metaqa_3hop | 200 | 126.0 / 112.9 / 169.9 | 50.4 / 50.7 / 82.5 | 2.50x (2.23–2.84) |
| multihop_rag | 100 | 47.6 / 44.4 / 60.8 | 48.7 / 38.8 / 50.3 | 0.98x (0.78–1.24) |

A ratio above 1 means the optimized pipeline is faster. MetaQA optimized timings here also include serialization of symbolic plan endpoints; the baseline rows are retrieval-only.

## Same-generator answer accuracy and total response latency

| Dataset | Questions per system | Baseline EM / F1 | Optimized EM / F1 | EM change, percentage points (95% interval) | Baseline / optimized mean total (s) | Total speedup |
|---|---:|---:|---:|---:|---:|---:|
| metaqa_1hop | 50 | 10.0% / 20.2% | 60.0% / 79.4% | +50.0 (+36.0–+64.0) | 2.529 / 0.391 | 6.46x |
| metaqa_2hop | 50 | 2.0% / 6.7% | 46.0% / 79.6% | +44.0 (+30.0–+58.0) | 2.782 / 0.465 | 5.98x |
| metaqa_3hop | 50 | 0.0% / 5.8% | 36.0% / 79.4% | +36.0 (+22.0–+50.0) | 2.776 / 0.830 | 3.34x |
| multihop_rag | 50 | 58.0% / 59.0% | 24.0% / 24.0% | -34.0 (-52.0–-16.0) | 0.830 / 0.607 | 1.37x |

These are measured fresh-retrieval-plus-generation wall times, not sums from separate runs. Generated answers are produced and scored for every requested question; failures and empty answers are not dropped.

## Planner attribution

| Dataset / phase | System | Mean latency | Relevant quality score |
|---|---|---:|---:|
| metaqa_1hop / retrieval | normal_grag | 95.7 ms | 100.0% |
| metaqa_1hop / retrieval | optimized_grag | 43.5 ms | 100.0% |
| metaqa_1hop / retrieval | optimized_no_planner | 74.8 ms | 100.0% |
| metaqa_2hop / retrieval | normal_grag | 110.0 ms | 95.6% |
| metaqa_2hop / retrieval | optimized_grag | 41.3 ms | 100.0% |
| metaqa_2hop / retrieval | optimized_no_planner | 74.0 ms | 88.5% |
| metaqa_3hop / retrieval | normal_grag | 126.0 ms | 25.0% |
| metaqa_3hop / retrieval | optimized_grag | 50.4 ms | 99.7% |
| metaqa_3hop / retrieval | optimized_no_planner | 96.5 ms | 53.1% |
| metaqa_3hop / generation | normal_grag | 2.776 s | 0.0% |
| metaqa_3hop / generation | optimized_grag | 0.830 s | 36.0% |
| metaqa_3hop / generation | optimized_no_planner | 3.599 s | 0.0% |

Retrieval quality above means answers supported by rendered graph paths, not generated-answer accuracy. Generation quality means complete answer-set exact match. The planner-disabled system still has full-graph/portal access; it is not a capsule-only ablation.

## Document evidence quality

| System | Annotated supporting-fact recall | Evidence MRR |
|---|---:|---:|
| normal_grag | 44.94% | 0.537 |
| optimized_grag | 45.60% | 0.338 |

Fact recall excludes questions without annotated source facts. MRR captures early evidence ranking; similar total recall does not imply equally good ordering.

## Index preparation and storage

| Corpus | System | Timed index preparation (s) | Unique graph nodes / edges | Dense vectors | Dense matrix (MiB) | Capsule semantic matrix (MiB) |
|---|---|---:|---:|---:|---:|---:|
| MetaQA | normal_grag | 189.64 | 40,124 / 134,741 | 134,741 | 394.7 | 0.0 |
| MetaQA | optimized_grag | 46.90 | 40,124 / 134,741 | 0 | 0.0 | 23.7 |
| MultiHop-RAG | normal_grag | 7.17 | 31,273 / 96,872 | 9,501 | 27.8 | 0.0 |
| MultiHop-RAG | optimized_grag | 32.66 | 40,774 / 212,111 | 9,501 | 27.8 | 10.3 |

These timings cover `index_dataset_bundle`, not initial pipeline construction/cache loading. Corpus embeddings were cached, and the first MetaQA baseline build additionally imported historical vectors read-only into the worktree cache. Therefore these are observed preparation costs, not a controlled cold-index speed comparison. Matrix sizes are numeric-vector storage only, not total process memory.

## Generator diagnostics

| Dataset | System | Mean prompt / output tokens | Completions at output limit | Maximum model-load time (s) |
|---|---|---:|---:|---:|
| metaqa_1hop | normal_grag | 4999 / 218 | 20 | 0.119 |
| metaqa_1hop | optimized_grag | 102 / 36 | 1 | 0.129 |
| metaqa_2hop | normal_grag | 4958 / 208 | 18 | 0.022 |
| metaqa_2hop | optimized_grag | 229 / 39 | 0 | 0.029 |
| metaqa_3hop | normal_grag | 4961 / 226 | 21 | 0.094 |
| metaqa_3hop | optimized_grag | 350 / 77 | 4 | 0.020 |
| metaqa_3hop | optimized_no_planner | 1523 / 417 | 38 | 0.175 |
| multihop_rag | normal_grag | 3969 / 19 | 1 | 0.018 |
| multihop_rag | optimized_grag | 3001 / 11 | 0 | 0.030 |

## Native symbolic answers (separate experiment)

| Dataset | Questions | Complete answer-set EM | Answer-set F1 | Mean response (ms) |
|---|---:|---:|---:|---:|
| metaqa_1hop | 200 | 93.5% | 97.7% | 43.5 |
| metaqa_2hop | 200 | 98.0% | 99.3% | 41.3 |
| metaqa_3hop | 200 | 99.0% | 100.0% | 50.4 |

This is the optimized native-KB preset with trained relation planning and symbolic answer serialization, with semantic query embeddings still enabled. It does not call the generator. These values are not same-generator scores and cannot be attributed to capsule partitioning alone.


## Interpretation limits

- Generated-answer subsets contain 50 questions each and use one small local model. Report the paired confidence intervals; do not extrapolate these values to other generators or full benchmark splits.
- The two MetaQA systems differ in supervised planning as well as retrieval architecture. Attribute those effects using the planner-disabled results rather than crediting every gain to capsules or R-GCN.
- Document results must stand on their own; native-KB speedups do not establish a general document-QA speedup.
- Output-limit completions remain in the accuracy denominator. Prompt and output token statistics help explain generator latency, but the output ceiling also limits large answer sets.
- No fresh 2Wiki evaluation was run. Older schema-6 or development results are not combined with these measurements.
- Bootstrap intervals use 2,000 paired question resamples with seed 42; they are approximate and do not measure run-to-run hardware variation.

## Reproduce

Run from the semantic-fix worktree with the local datasets and Ollama models installed:

```powershell
conda run --no-capture-output -n torch-gpu python -u scripts/benchmark_matched_grag.py --output reports/matched_v7
conda run -n torch-gpu python scripts/summarize_matched_grag.py --input reports/matched_v7
```

Raw per-question answers, contexts, timings, configurations, model digests and source fingerprints are under [reports/matched_v7](../reports/matched_v7/). The machine-readable comparison is [comparison_summary.json](../reports/matched_v7/comparison_summary.json).

Source fingerprint: `5ba87b9c31270aedda84c645a538b1f9a1a65557d6dc4aac0b279dbf5768bea1`.

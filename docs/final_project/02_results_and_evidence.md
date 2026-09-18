# Experimental results and supporting evidence

**Snapshot:** corrected schema-6 implementation and final answer-cardinality contracts, 14 September 2026. **Platform:** local Windows system with an RTX 4050 Laptop GPU (6 GB), Python 3.12, and CPU-based native symbolic retrieval.

The figures below are generated from saved experiment outputs. They are **empirical evidence**, not mathematical proof of general accuracy, optimality or superiority. Every chart has a PNG and a vector PDF, and every source file is identified by SHA-256 in the [source manifest](figures/source_manifest.json). [Plotted data](figures/evidence_data.json) and [actual test output](figures/verification.txt) are included alongside the figures.

## 1. What was evaluated

| Experiment | Data and protocol | What it establishes |
|---|---|---|
| Native MetaQA QA | 500 stratified official test questions per hop; 1,500 total | Answer-set quality of the learned planner plus symbolic execution |
| Capsule-only test ablation | Same questions and planner; selected capsule edges only | Dependence on facts outside selected capsules |
| Matched MetaQA retrieval | 200 identical questions per hop for 2 and 3 hops; same full KB and 12,000-character ceiling | Repository baseline versus complete optimized system query costs |
| Anchor ablation | 200 matched development questions per hop | Degree versus sampled betweenness + coverage |
| MultiHop-RAG retrieval | 40 sampled held-out-partition questions; all 609 documents | Shared document-pipeline diagnostic |
| 2Wiki retrieval | 20 validation questions; 180 deduplicated articles from 20 context rows | Small-corpus diagnostic, not full-corpus performance |
| LLM answer checks | Same 20 questions within each pair; each system's respective saved contexts | Generated-answer accuracy with the same local Qwen model |

MultiHop-RAG has one physical local question split, so questions use a deterministic normalized-question hash partition (80/10/10). The document runs are exploratory: configuration and prompt decisions were inspected on these small samples. They are not untouched final evaluations for model selection. MetaQA templates make its relation-planning problem much narrower than arbitrary document QA.

## 2. Native answer accuracy and capsule attribution

![Native answer-set exact match and F1, with capsule-only ablation](figures/01_native_answers.png)

**Figure 1.** Exact match requires the complete normalized answer set; F1 measures set precision/recall. Both branches use the learned relation planner. The blue branch can access facts retained in portal indexes; the orange branch is restricted to selected capsules. [Vector PDF](figures/01_native_answers.pdf).

| Hop | Questions | Symbolic set EM | Set F1 | Mean / p95 query latency |
|---|---|---|---|---|
| 1 | 500 | 93.4% | 97.76% | 4.74 / 9.45 ms |
| 2 | 500 | 97.2% | 99.35% | 5.36 / 9.47 ms |
| 3 | 500 | 97.0% | 99.79% | 5.55 / 10.45 ms |

The native branch calls neither an LLM nor a query embedding model. Its timing includes query processing, routing, planning, traversal, context building and answer serialization; indexing is excluded. Background index preparation was active during this large native run, so timings can include hardware contention.

The 70% target is exceeded **on this sampled native-KB symbolic task**. The three-hop capsule-only result is much lower, so the gain cannot be attributed to capsule construction or R-GCN alone. Complete fact retention through portals also means the authoritative graph has not been compressed away.

**Raw evidence:** [native test runs](../../reports/corrected_v6/native_final/test/betweenness_coverage/). The planner trained on 30,000 training questions and used 3,000 development questions; runtime receives question text, not gold question types.

## 3. Generated answers across all three datasets

![Paired generated-answer exact match on three datasets](figures/02_generated_answers.png)

**Figure 2.** The same Qwen3:4b-instruct model, temperature 0, 512-token output budget and 8192-token context window are used within each pair. Labels show both percentages and correct-question counts. There are only 20 questions per dataset; a five-percentage-point difference is one question. [Vector PDF](figures/02_generated_answers.pdf).

| Dataset / contract | Baseline EM | Optimized EM | Baseline / optimized F1 |
|---|---|---|---|
| MetaQA 3-hop / set | 5% | 75% | 26.47% / 94.55% |
| MultiHop-RAG / auto | 55% | 55% | 55.00% / 55.00% |
| 2Wiki (small corpus) / auto | 45% | 30% | 58.24% / 44.59% |

MetaQA F1 is **answer-set F1**; document F1 is **normalized token F1**. These metrics are not interchangeable. The two systems share the same answer contract within each dataset: complete sets for MetaQA, automatic whole-question answering for documents. The contract is configured explicitly and is available to any dataset.

The final set contract restored MetaQA LLM exact match from 65% in the automatic-cardinality diagnostic to 75%. The document prompt is unchanged. General document accuracy remains below 70%: 55% on MultiHop-RAG and 30% on the small 2Wiki sample. The baseline also outperforms optimized retrieval on this 2Wiki answer test despite lower supporting-fact recall.

**Raw evidence:** [MetaQA final contract](../../reports/corrected_v6/cardinality_final/), [document generation](../../reports/corrected_v6/generation_final/). Paired question IDs were checked for exact agreement. These are local evaluator scores, not official benchmark submissions. No confidence interval or significance claim is made from these small exploratory samples.

## 4. Matched native retrieval latency

![Mean and p95 retrieval latency on matched MetaQA questions](figures/03_native_retrieval_latency.png)

**Figure 3.** Offline indexing and generation are excluded; uncached question-embedding inference is included for the baseline. A generic embedding warmup is recorded separately. Both systems use the same questions and context ceiling. [Vector PDF](figures/03_native_retrieval_latency.pdf).

| MetaQA hop | Baseline mean | Optimized mean | Mean ratio |
|---|---|---|---|
| 2 | 184.86 ms | 5.80 ms | 31.9x |
| 3 | 177.64 ms | 5.17 ms | 34.4x |

This is a **system-level comparison against this repository's dense-plus-graph baseline**, not Microsoft GraphRAG and not a controlled experiment differing only in capsule construction. The optimized system has task-supervised relation planning and skips native query embeddings; the baseline does not. Those differences explain much of the speed gain. The ratios are retrieval-only and must not be advertised as end-to-end LLM speedups.

**Raw evidence:** [matched comparisons](../../reports/corrected_v6/comparison/).

## 5. Document retrieval: quality and latency trade-off

![Document supporting-fact recall and retrieval latency](figures/04_document_retrieval.png)

**Figure 4.** Supporting-fact recall measures annotated facts inside rendered evidence units. A source title alone does not establish that a fact was retrieved. The fast document default skips co-occurrence path enumeration and retains semantic capsule routing plus dense/capsule source fusion. [Vector PDF](figures/04_document_retrieval.pdf).

| Dataset | Baseline / optimized support recall | Baseline / optimized mean latency |
|---|---|---|
| MultiHop-RAG - 40 questions | 44.68% / 41.90% | 44.08 / 62.48 ms |
| 2Wiki small corpus - 20 questions | 91.25% / 97.50% | 37.33 / 32.40 ms |

MultiHop-RAG support recall has 36 eligible questions because four null questions have no supporting facts; latency uses all 40. All 20 2Wiki questions contribute to both metrics. Full documents contain all 100 annotated MultiHop-RAG facts and all 48 2Wiki supporting sentences in these samples, so missing corpus files do not explain the shortfall. Strict matching can nevertheless miss a fact split across rendered chunk boundaries.

MultiHop-RAG shows **no speed or supporting-recall advantage** here. The 2Wiki diagnostic improves support recall at roughly similar typical latency, but this does not translate into better LLM answers. Its small corpus makes extrapolation to full-corpus 2Wiki inappropriate. The MetaQA speedup does not generalize to these document measurements.

**Raw evidence:** [document runs](../../reports/corrected_v6/documents_fast/), [full-corpus fact-availability check](../../reports/corrected_v6/document_fact_coverage.json). The earlier path-enabled runs remain under `reports/corrected_v6/documents/` and are not substituted for the final configuration.

## 6. Does betweenness outperform degree?

![Degree versus betweenness and coverage anchor ablation](figures/05_anchor_ablation.png)

**Figure 5.** The same 200 development questions per hop, planner, graph and capsule budgets are compared with selected-capsule-only traversal. All-fact planned answers were identical between anchor strategies. [Vector PDF](figures/05_anchor_ablation.pdf).

Betweenness did not provide a consistent advantage. It should be presented as an evaluated construction option, not an established improvement over degree. The ablation changes the strategy-dependent centrality inputs used by construction, not merely the name of the first anchor. Offline wall times overlapped different background loads and are not a controlled centrality-cost comparison.

**Raw evidence:** [final development ablations](../../reports/corrected_v6/ablation_final/dev/). The earlier failed `native/dev/degree` run is superseded and is excluded from these figures.

## 7. Training evidence

![Recorded training and validation loss curves for two R-GCN models](figures/06_training_curves.png)

**Figure 6.** Both corrected R-GCN models trained for 30 epochs, using 64-dimensional embeddings and two layers. Optimizer: AdamW, learning rate 0.002, weight decay 0.0001. The checkpoint is selected by validation loss. [Vector PDF](figures/06_training_curves.pdf).

| Corpus | Train / validation unique facts | Duplicate split overlap | Sampled-tail MRR | Sampled Hits@10 |
|---|---|---|---|---|
| metaqa | 120,211 / 13,356 | 0 | 0.2736 | 42.6% |
| multihop_rag | 196,219 / 21,802 | 0 | 0.1635 | 32.0% |

Facts are deduplicated before splitting. Validation facts are absent from message passing. Known true tails are filtered from negative candidates. Ranking uses 1,000 validation examples with up to 99 unique filtered negative tails each; these are **sampled-tail**, not full-ranking, metrics.

R-GCN losses and ranking scores are not answer accuracy. DistMult remains a symmetric reconstruction decoder, and incremental QA benefit from these R-GCN artifacts has not been demonstrated. The native fast path uses the separate lightweight relation planner. Document and training chunk/capsule configurations can differ; incompatible artifacts are not silently substituted into a runtime index.

**Raw evidence:** [MetaQA training metadata](../../artifacts/rgcn/metaqa_corrected_v6/capsule_rgcn_metadata.json), [MultiHop-RAG training metadata](../../artifacts/rgcn/multihop_rag_corrected_v6/capsule_rgcn_metadata.json).

## 8. Connection overhead and verification

![Measured local connection overhead and actual passing test output](figures/07_verification.png)

**Figure 7.** Left: four generation requests in ABBA hostname order, with identical answers. Subtracting server-reported processing time isolates time outside the model server. Right: actual captured command output rendered as text with line wrapping. [Vector PDF](figures/07_verification.pdf).

Using IPv4 loopback removed approximately 2.06 seconds of connection overhead per request on this Windows machine: mean outside-server time fell from 2.071 seconds with `localhost` to 0.012 seconds with `127.0.0.1`. This is a transport fix, not faster model computation. Two observations per hostname do not establish a universal platform-wide performance result.

The final MetaQA set-contract rerun used the corrected URL: optimized generation-only mean 1.58 seconds, median 1.20 seconds and p95 4.74 seconds. The baseline's first request took 47.83 seconds including a cold model load; comparing its mean with the warm optimized mean would be misleading. The large native CPU benchmark measures a different execution path.

All **52 tests pass**. Recorded verification covers the corrected implementation, including dataset-general retrieval and explicit answer-cardinality configuration. A passing suite is evidence for the tested cases, not proof that every possible graph or query is correct.

**Raw evidence:** [transport measurements](../../reports/corrected_v6/transport_latency.json), [verification output](figures/verification.txt).

## 9. Reproduce and reuse the figures

Run from the repository root:

```powershell
python scripts/build_final_project_evidence.py
```

The script reads saved summaries, cross-checks headline values against per-question CSV records, verifies paired generation IDs, plots the figures and writes this Markdown file. It does not retrain or regenerate answers. The existing `figures/verification.txt` is a captured successful `python -m pytest -q` run. See [Run.md](../../Run.md) to reproduce the actual experiments.

Each image is provided as **220-DPI PNG** for Markdown and **vector PDF** for a thesis or presentation. Keep the `figures` directory next to this Markdown file when sharing it. The bundled `evidence_data.json` preserves plotted summary values; `source_manifest.json` records exact source hashes. Original raw records are linked within the repository and are needed for full independent reanalysis. A hash establishes file identity, not independent verification of the experiment.

## 10. Defensible conclusion

The project implements a shared capsule pipeline with connected, budgeted subgraphs and retained portal facts, without Leiden or PageRank. On sampled native MetaQA, supervised relation planning plus symbolic execution achieves high answer-set accuracy and much lower retrieval latency than the repository baseline. Those results do not establish a capsule-only gain, a benefit from R-GCN, or a universally superior centrality strategy.

General document QA remains the main unresolved research problem: the current small-sample accuracy is below the desired 70%, MultiHop-RAG retrieval is slower than the baseline, and high 2Wiki support recall does not translate into reliable generated answers. Future changes should be selected on development data and measured on larger untouched evaluation samples before claiming general improvements.

See [Capsule generation algorithm](01_capsule_generation_algorithm.md) for the implementation-matched pseudocode and guarantees.

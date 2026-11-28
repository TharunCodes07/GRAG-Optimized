# Planner-free capsule GraphRAG: final analysis

Study version: framework_v8. Final configuration: capsule_balanced. Hardware: RTX 4050 Laptop GPU (6 GB), 16 GB host RAM, torch-gpu Python / PyTorch 2.9.1+cu128. This report is paired with `framework_method.md`, which explains the architecture and each setting.

## Decision

The general cross-dataset objective is **not achieved by the frozen capsule framework**. A useful framework must preserve quality as well as reduce query work. We did not retune the system after seeing the final answers.

Point-estimate passes: MetaQA 1-hop. Failures: MultiHop-RAG, 2Wiki bounded corpus. Zero-baseline EM unresolved: MetaQA 2-hop, MetaQA 3-hop. Each dataset remains a separate decision; there is no pooled average hiding a failure.

These results compare the corrected repository dense-plus-graph baseline. The baseline is not a validated reproduction of a published GRAG implementation or Microsoft GraphRAG. Therefore this is evidence about the repository comparator, not a claim that the method beats canonical GRAG. A canonical comparison remains outstanding.

## Reading guide: the terms in plain language

Your target is to keep at least 80% of the baseline quality while answering faster and doing less query work. If the baseline gets 50% accuracy, keeping 80% of it means reaching at least 40% accuracy. A retention result above 100% means the framework scored better than the baseline; it is not an absolute accuracy above 100%.

| Term | Simple meaning |
|---|---|
| Baseline / framework | Baseline is the corrected existing repository system. Framework is the reusable capsule method being evaluated. |
| Exact match (EM) | An answer is entirely correct or it is not. For MetaQA, every required answer must be present with no extras. |
| F1 | A 0-100 quality score that rewards correct content and penalizes missing or wrong content. MetaQA compares answer entities; document QA compares answer words, so partial wording overlap can earn points. |
| Relative retention | How much baseline quality remains: framework score divided by baseline score. The target is at least 80%. A zero baseline makes the ratio undefined. |
| Evidence recall | The fraction of annotated supporting facts present in the text/facts actually given to the model. It measures evidence availability, not whether the final answer is correct. |
| MRR | How early the first relevant evidence appears. First place scores 1; second place scores 1/2. A high average does not prove that every fact needed for a multi-step answer was found. |
| Latency | The time you wait for one response. Total latency includes finding evidence and generating the answer. |
| Retrieval / generation | Retrieval finds useful facts or text. Generation is the language model writing an answer from that evidence. |
| Mean / p50 / p95 | Mean is the average wait. p50 is the middle wait. p95 is the time by which about 95 out of 100 requests finish; it reveals slower-tail requests. |
| Speedup | Baseline time divided by framework time. A 2x speedup means roughly half the waiting time; 1x means no change. |
| Compute | The amount of machine work. This study measures some useful indicators; it does not count every CPU/GPU operation or electricity use. |
| CPU core-seconds | Total processor work across cores. Two cores busy for one second consume about two core-seconds, even though only one second passes. |
| Model-service time | Time the embedding/answer backend reports spending on model evaluation. It is a work indicator, not a direct GPU operation or energy measurement. |
| Tokens / context | Tokens are small pieces of text the model reads or writes. Context here means the retrieved evidence supplied to it. Shorter context can reduce cost but can also omit needed facts. |
| Scoring MACs / M MACs | Counted multiply-and-add operations in selected vector comparisons; M means million. This is only part of query work, not total model FLOPs. |
| FLOPs / GPU | FLOPs count arithmetic operations; the GPU is the parallel processor running model inference. Actual full GPU FLOPs and energy were not measured here. |
| 95% interval | A range estimated by repeatedly resampling the questions. It shows question-sample uncertainty, not a 95% chance that an answer is correct. It does not cover every machine/model variation. |
| Percentage points (pp) | An absolute score difference. Moving from 20% to 30% is +10 percentage points, or a 50% relative improvement. |
| Ablation / control | Repeat the comparison with a component removed or changed, to see what it contributes. These controls use 20 questions each. |
| Offline indexing / query time | Indexing prepares searchable structures before questions arrive. Query time is the work done after a question arrives; online here does not mean internet access. |
| Warm / cold / cache | Warm means the model is already loaded. Cold includes loading/startup. A cache reuses earlier work; only offline corpus embeddings are reused in this study, not saved query answers. |
| RAM pressure | Too little free working memory. The machine can slow down or move data to disk, so these timings need an isolated-machine repeat. |


The method terms are also simple: a graph stores entities connected by facts; a capsule is a small reusable bundle of those facts. A seed is the entity named in a question, an anchor is a capsule center, a hub is an entity with many links, and a portal preserves a fact crossing capsule boundaries. One hop is one fact/link; actor -> movie -> director is two hops. Multi-hop means two or more links, not more than three.

Semantic retrieval compares meaning through numeric text representations, called embeddings, rather than requiring exact words. Dense retrieval searches these representations for source chunks. The planner predicts which relationship steps to follow. R-GCN is a graph neural encoder that learns relationship patterns and can rank similar graph neighborhoods; it does not directly answer questions. A budget is a cap on search work or evidence text. The method guide explains every chosen cap and why it exists.

## 1. Checks and validation performed

1. Audited graph expansion, missing-name handling, empty entity matching, semantic switches, source ranking and capsule coverage. The baseline now retains edges among already-retained nodes even after its node budget is full. Missing display names fall back to IDs; stopword-only entity queries do not gain an exact-match bonus.
2. Gave both systems readable source identity and the same metadata-aware evidence ranker. Optimized hybrid fusion uses true query/chunk cosine; capsule scores are not passed off as dense similarity.
3. Added a shared generic profile, a truthful semantics-off switch, exact source/model fingerprints, and measured host CPU counters. Primary planner and R-GCN artifacts are absent.
4. Ran the functional suite before final timing: **84 passed**. No tests or other experiments ran concurrently with the timed benchmark.
5. Verified all final sample IDs and normalized question texts: 100 unique questions per group, disjoint from development and the previous v7 questions. Verified paired cases use identical IDs; ablation IDs are subsets of their final group.
6. Checked corpus availability of annotated evidence text, graph node/fact coverage, query-cache policy, memory flags, suspend telemetry, output limits and process-counter stability.
7. Ran development, final testing and ablations serially. Each job finished before the next began. All raw records are retained.

A first development attempt encountered a 314-second embedding-call wall stall under memory pressure. It was allowed to finish and archived in `reports/framework_v8_memory_pressure`; its timings were excluded. The revised development screen used a shared LLM prefill batch of 128 instead of 1,024, process-local sleep prevention, memory/suspend telemetry, a shared metadata-aware source ranker, and one additional source-recall profile. Both systems received the same runtime settings. No test-set tuning was used.

## 2. Study design and the 80% requirement

Retention = framework accuracy / baseline accuracy. For example, baseline 50% requires framework at least 40%. This report checks exact match and F1 separately and calls a point pass only when both retain at least 80%, total mean query latency is lower, host CPU core-seconds are lower, and the model-service proxy is lower. These compute proxies are operational measurements, not proof of fewer GPU FLOPs or less energy. A zero baseline EM is unassessable, not an automatic success.

The primary run has **500 fresh questions and 1,000 generated answers**: 100 questions in each of five groups. MetaQA uses official test questions and one shared full KB; MultiHop-RAG uses a deterministic held-out question partition and all 609 articles; 2Wiki uses official validation questions and a fixed corpus drawn from 200 context rows. The corpus size was fixed independently of the 100 evaluated questions. Two systems answer the same questions in rotating order, one request at a time. Query and answer caching are disabled; corpus embeddings are reused offline. Model runners and retrieval paths are warmed before timing.

The same generator is used in every primary case: `qwen2:1.5b`, temperature 0, seed 42, model context 8,192 tokens, output limit 512, prefill batch 128. Embeddings are `nomic-embed-text`; GPU offload is requested for both models. Graph traversal and exact NumPy vector scoring run on CPU with four BLAS/driver threads. Warm local-service timings include uncached query embedding, retrieval and generation; they exclude offline indexing and external network or queueing. Automatic model prefix/KV reuse can still occur inside the warmed Ollama runner; rotating first-system order limits a fixed ordering advantage.

| Group | Questions | Source docs | Graph nodes | Graph edges | Capsules | Gold-text coverage proxy |
|---|---|---|---|---|---|---|
| MetaQA 1-hop | 100 | 134741 | 40124 | 134741 | 8102 | 99.5% |
| MetaQA 2-hop | 100 | 134741 | 40124 | 134741 | 8102 | 100.0% |
| MetaQA 3-hop | 100 | 134741 | 40124 | 134741 | 8102 | 100.0% |
| MultiHop-RAG | 100 | 609 | 40774 | 212111 | 3242 | 100.0% |
| 2Wiki bounded corpus | 100 | 1463 | 11857 | 33957 | 1070 | 100.0% |


The three MetaQA rows reuse the same KB and index, not three independently built corpora. Gold-text coverage checks whether annotation/answer text is literally available after normalization; it is not a semantic proof or a retrieval score. One MetaQA 1-hop answer string is not literally found; all document evidence strings are present. No samples were removed for this. 2Wiki is a bounded article-pool experiment, not full-Wikipedia open retrieval. MetaQA has bracketed entity mentions and typed facts; document corpora rely on a simple English capitalized-phrase extractor.

### What was frozen

The primary profile is the same for every corpus: semantic capsule and relation routing on, planner off, R-GCN off, direct full-graph seed search off, eight selected capsules, 200 path candidates, three-edge maximum paths, 12 final paths, one-hop/600-node seed expansion, 24 dense document candidates, eight final snippets, and 6,000 context characters. Baseline context is 12,000 characters. The smaller budget is an optimization variable, not a claim of equal evidence input. The equal-budget baseline ablation tests this confound. Native baseline presets use depth three/1,200 graph nodes; document baseline presets use depth two/120 nodes. The optimized profile does not change depth or budgets by benchmark hop label. Use general_framework_config() or benchmark_framework.py for this primary profile; legacy dataset-preset CLIs and the UI retain their separate optional settings.

Four generic candidates were screened on only 12 development questions per group. Selected profile: `capsule_balanced`. Selection prioritized development groups meeting accuracy and query-cost criteria, then quality groups and lower mean cost ratios. No candidate passed development document accuracy everywhere. The screen is small and may make a noisy choice; this study does not establish a universal optimum. Full development comparisons and the frozen source fingerprint are in `selection.json`.

On 2Wiki the selected profile had 41.7% development F1 on 12 questions and 7.8% final F1 on 100. Both the question split and fixed corpus pool changed; this is a failure to generalize, not an isolated estimate of either factor.

## 3. Final answer accuracy

| Group | Baseline / framework EM | EM retained | Baseline / framework F1 | F1 retained | Joint point verdict |
|---|---|---|---|---|---|
| MetaQA 1-hop | 5.0% / 16.0% | 320.0% | 29.9% / 46.8% | 156.4% | Pass |
| MetaQA 2-hop | 0.0% / 25.0% | undefined | 10.7% / 47.7% | 443.9% | F1 pass; EM undefined |
| MetaQA 3-hop | 0.0% / 4.0% | undefined | 11.7% / 23.2% | 198.6% | F1 pass; EM undefined |
| MultiHop-RAG | 55.0% / 25.0% | 45.5% | 55.6% / 26.3% | 47.3% | Fail |
| 2Wiki bounded corpus | 21.0% / 3.0% | 14.3% | 27.1% / 7.8% | 28.6% | Fail |


MetaQA exact match requires the complete predicted answer set to equal the gold set. MetaQA F1 is answer-set F1, rewarding correct entities while penalizing extras and omissions. Document EM and token F1 use normalized generated answer values. Boolean and insufficient-information cases remain in document scoring. These are local scorer results, not claimed official leaderboard numbers.

High relative retention must be read beside the absolute scores. In particular, a tiny native-graph baseline EM makes large relative gains easy to obtain. This is not equivalent to achieving 80% absolute QA accuracy.

### Paired uncertainty

| Group | EM retention 95% interval (%) | F1 retention 95% interval (%) | F1 minus 0.8 x baseline (pp) | Assessment |
|---|---|---|---|---|
| MetaQA 1-hop | [150.00, 1200.00] | [130.34, 190.49] | [16.67, 29.17] | Pass; RAM limited |
| MetaQA 2-hop | undefined | [305.21, 701.24] | [30.97, 47.29] | EM undefined |
| MetaQA 3-hop | undefined | [146.84, 281.69] | [8.96, 19.06] | EM undefined |
| MultiHop-RAG | [31.03, 62.30] | [33.03, 63.85] | [-27.96, -8.36] | Fail |
| 2Wiki bounded corpus | [0.00, 35.71] | [13.77, 48.48] | [-20.89, -6.98] | Fail |


Intervals use 10,000 paired question resamples with fixed seed 2026. The accuracy margin avoids dividing by a very small baseline. Ratio intervals omit bootstrap draws whose baseline is zero; the valid-draw fraction is saved in `analysis.json`. A zero observed baseline remains undefined. Intervals describe question-sampling uncertainty, not run-to-run thermal, model or machine variability. They are unadjusted for multiple comparisons. Point passes with intervals crossing a requirement remain uncertain.

## 4. Latency: total responses and retrieval separately

| Group | Mean B / F (s) | p50 B / F (s) | p95 B / F (s) | Mean speedup | 95% interval |
|---|---|---|---|---|---|
| MetaQA 1-hop | 3.790 / 0.729 | 4.620 / 0.421 | 5.876 / 3.484 | 5.20x | [4.04, 6.83] |
| MetaQA 2-hop | 4.009 / 0.884 | 4.759 / 0.451 | 5.798 / 3.575 | 4.53x | [3.53, 5.98] |
| MetaQA 3-hop | 3.361 / 1.032 | 4.588 / 0.455 | 5.128 / 3.643 | 3.26x | [2.60, 4.18] |
| MultiHop-RAG | 1.050 / 0.445 | 0.825 / 0.407 | 1.377 / 0.691 | 2.36x | [2.05, 2.72] |
| 2Wiki bounded corpus | 1.028 / 0.451 | 0.982 / 0.399 | 1.303 / 0.817 | 2.28x | [2.08, 2.54] |


B means baseline; F means framework. Speedup is baseline mean / framework mean; above 1 is faster. Percentiles use linear interpolation over raw per-query timings. No latency outliers are silently removed.

| Group | Retrieval B / F (ms) | Generation B / F (s) | Prompt tokens B / F | Output tokens B / F |
|---|---|---|---|---|
| MetaQA 1-hop | 154.0 / 65.9 | 3.636 / 0.663 | 4937 / 242 | 340 / 73 |
| MetaQA 2-hop | 214.7 / 69.6 | 3.794 / 0.814 | 4932 / 252 | 372 / 97 |
| MetaQA 3-hop | 137.9 / 73.5 | 3.223 / 0.959 | 4966 / 261 | 307 / 118 |
| MultiHop-RAG | 90.0 / 75.2 | 0.959 / 0.370 | 3849 / 1395 | 34 / 9 |
| 2Wiki bounded corpus | 61.5 / 63.7 | 0.966 / 0.387 | 4136 / 1010 | 19 / 16 |


Total-response speedup is not retrieval speedup. Less input and shorter output can dominate the total. On native input, avoiding a dense scan of 134,741 textual fact vectors is another material difference. On documents, dense retrieval remains and capsule scoring adds work. A quickly generated wrong or empty answer is not an accuracy-preserving optimization.

For 2Wiki, mean retrieval itself was 61.5 ms for the baseline and 63.7 ms for the framework. The faster total response therefore does not establish a retrieval speedup. On both document corpora the framework performed more estimated vector-scoring arithmetic; most savings came from generator input/output work.

## 5. Query compute

| Group | Host CPU B / F (core-s) | CPU reduction | Model service B / F (s) | Service reduction | Scoring B / F (M MACs) |
|---|---|---|---|---|---|
| MetaQA 1-hop | 4.041 / 0.795 | 80.3% | 3.507 / 0.569 | 83.8% | 103.48 / 6.22 |
| MetaQA 2-hop | 4.260 / 0.961 | 77.4% | 3.679 / 0.731 | 80.1% | 103.48 / 6.22 |
| MetaQA 3-hop | 3.603 / 1.142 | 68.3% | 3.089 / 0.875 | 71.7% | 103.48 / 6.22 |
| MultiHop-RAG | 1.120 / 0.480 | 57.1% | 0.857 / 0.289 | 66.2% | 7.30 / 9.81 |
| 2Wiki bounded corpus | 1.089 / 0.491 | 54.9% | 0.851 / 0.295 | 65.4% | 1.35 / 2.20 |


Host CPU counts user+system process time for the Python driver and local Ollama process tree, including model runners. One CPU core-second means one core busy for one second; it can exceed wall time with parallel work. Timer resolution is coarse for short requests. Model service is embedding service duration excluding load plus LLM prompt-evaluation and token-evaluation duration. It is a backend-work proxy, not direct GPU kernel time. The MAC estimate counts dense-vector and capsule-text dot products only; it omits normalization, relation/structural similarity, graph operations, sorting, model inference and memory traffic. It is not a total-FLOPs counter. Full GPU FLOPs, energy, cold-load latency, concurrency throughput and deployment cost were not measured. The final model-residency snapshot reported both models fully resident in VRAM in the reported size_vram/size fields; this verifies residency at that snapshot, not per-query GPU utilization.

## 6. What planner, semantics, R-GCN and capsules contribute

These are fresh serial measurements on **20-question subsets**, not replacements for the 100-question primary results. Every ablation retains the same generator and output contract. Small samples and numerous comparisons make causal conclusions provisional. Removing capsule signals changes selected evidence and therefore generation work as well as retrieval time.

### MetaQA 3-hop component controls

| Case | EM | F1 | Total s | Retrieve ms | CPU core-s | Model s |
|---|---|---|---|---|---|---|
| baseline | 0.0% | 4.1% | 3.81 | 129.76 | 4.06 | 3.59 |
| framework | 5.0% | 21.9% | 1.05 | 89.51 | 1.12 | 0.84 |
| baseline_matched_budget | 0.0% | 11.5% | 2.37 | 204.51 | 2.59 | 2.06 |
| without_graph_semantics | 5.0% | 18.1% | 1.07 | 19.73 | 1.16 | 0.96 |
| legacy_source_fusion | 5.0% | 21.9% | 0.86 | 50.36 | 0.93 | 0.77 |
| planner_enabled | 35.0% | 70.9% | 0.58 | 40.91 | 0.65 | 0.50 |
| rgcn_enabled | 5.0% | 21.6% | 0.74 | 75.74 | 0.78 | 0.63 |
| capsule_only | 5.0% | 17.8% | 0.87 | 79.66 | 0.92 | 0.76 |
| direct_graph_search | 5.0% | 18.1% | 1.09 | 78.29 | 1.17 | 0.98 |


### MultiHop-RAG component controls

| Case | EM | F1 | Total s | Retrieve ms | CPU core-s | Model s |
|---|---|---|---|---|---|---|
| baseline | 45.0% | 47.5% | 0.68 | 63.82 | 0.71 | 0.55 |
| framework | 10.0% | 10.0% | 0.28 | 54.55 | 0.30 | 0.14 |
| baseline_matched_budget | 40.0% | 40.0% | 0.30 | 59.02 | 0.33 | 0.17 |
| without_graph_semantics | 10.0% | 10.0% | 0.27 | 56.69 | 0.28 | 0.14 |
| legacy_source_fusion | 30.0% | 30.0% | 0.35 | 51.37 | 0.35 | 0.24 |
| dense_only | 10.0% | 10.0% | 0.22 | 41.76 | 0.24 | 0.12 |


### 2Wiki bounded corpus component controls

| Case | EM | F1 | Total s | Retrieve ms | CPU core-s | Model s |
|---|---|---|---|---|---|---|
| baseline | 25.0% | 25.0% | 0.68 | 51.51 | 0.72 | 0.57 |
| framework | 15.0% | 18.3% | 0.29 | 44.45 | 0.31 | 0.18 |
| baseline_matched_budget | 10.0% | 20.9% | 0.31 | 48.62 | 0.33 | 0.20 |
| without_graph_semantics | 15.0% | 21.7% | 0.29 | 44.58 | 0.31 | 0.19 |
| legacy_source_fusion | 5.0% | 16.4% | 0.49 | 40.11 | 0.52 | 0.40 |
| dense_only | 15.0% | 18.3% | 0.25 | 41.16 | 0.26 | 0.16 |


`baseline_matched_budget` changes only baseline context from 12,000 to 6,000 characters. `without_graph_semantics` removes capsule and relation-label embedding signals; document dense embeddings stay on. `legacy_source_fusion` swaps the shared hybrid reranker for reciprocal-rank fusion. `dense_only` removes document capsule candidates while keeping the same dense fallback, reranker and evidence budget. `capsule_only` removes native boundary expansion. `direct_graph_search` removes capsule candidates and searches the original graph directly. `planner_enabled` adds the existing MetaQA-trained relation/direction planner; it can follow full-KB plan facts, so its effect includes that search-policy change. `rgcn_enabled` loads fingerprint-compatible trained structural capsule vectors and uses centroid similarity in routing; it is measured only on the matching native graph.

| Group | Case vs framework | F1 change (pp) | Total change (s) | F1 change 95% interval (pp) |
|---|---|---|---|---|
| MetaQA 3-hop | baseline | -17.8 | +2.761 | [-31.60, -6.12] |
| MetaQA 3-hop | baseline_matched_budget | -10.4 | +1.321 | [-23.24, -0.47] |
| MetaQA 3-hop | without_graph_semantics | -3.8 | +0.025 | [-9.38, 0.84] |
| MetaQA 3-hop | legacy_source_fusion | +0.0 | -0.188 | [0.00, 0.00] |
| MetaQA 3-hop | planner_enabled | +49.1 | -0.464 | [36.06, 61.32] |
| MetaQA 3-hop | rgcn_enabled | -0.3 | -0.310 | [-1.00, 0.10] |
| MetaQA 3-hop | capsule_only | -4.0 | -0.176 | [-10.10, 0.12] |
| MetaQA 3-hop | direct_graph_search | -3.8 | +0.044 | [-14.15, 5.62] |
| MultiHop-RAG | baseline | +37.5 | +0.405 | [17.50, 60.00] |
| MultiHop-RAG | baseline_matched_budget | +30.0 | +0.024 | [10.00, 50.00] |
| MultiHop-RAG | without_graph_semantics | +0.0 | -0.013 | [-15.00, 15.00] |
| MultiHop-RAG | legacy_source_fusion | +20.0 | +0.069 | [5.00, 40.00] |
| MultiHop-RAG | dense_only | +0.0 | -0.062 | [-15.00, 15.00] |
| 2Wiki bounded corpus | baseline | +6.7 | +0.392 | [-10.00, 23.33] |
| 2Wiki bounded corpus | baseline_matched_budget | +2.6 | +0.022 | [-5.13, 12.28] |
| 2Wiki bounded corpus | without_graph_semantics | +3.3 | +0.002 | [0.00, 10.00] |
| 2Wiki bounded corpus | legacy_source_fusion | -2.0 | +0.202 | [-15.00, 9.05] |
| 2Wiki bounded corpus | dense_only | +0.0 | -0.037 | [0.00, 0.00] |


Separate planner endpoint diagnostic: 100.0% complete-set EM and 100.0% set F1 on the same 20 native questions. This executes all predicted-plan endpoints and does not ask the common LLM to infer answers from a limited context. It is a different answer protocol, not primary framework accuracy. No symbolic end-to-end speedup is claimed from this diagnostic.

### What the controls say in plain language

The learned native planner changed set F1 from 21.9% to 70.9% (+49.1 percentage points; paired 95% difference interval [36.06, 61.32]).

R-GCN structural reranking changed set F1 from 21.9% to 21.6% (-0.3 percentage points; paired 95% difference interval [-1.00, 0.10]).

Removing capsule/relation semantics changed set F1 from 21.9% to 18.1% (-3.8 percentage points; paired 95% difference interval [-9.38, 0.84]).

Removing native boundary expansion changed set F1 from 21.9% to 17.8% (-4.0 percentage points; paired 95% difference interval [-10.10, 0.12]).

Using the original graph without capsule candidates changed set F1 from 21.9% to 18.1% (-3.8 percentage points; paired 95% difference interval [-14.15, 5.62]).

The native legacy-fusion case is a no-op for source text because this input has no source snippets. It produced identical contexts on 20/20 questions and identical answer strings on 17/20, yet its measured mean response latency changed by -0.188 seconds. This is a useful warning about warmed model prefix reuse and run noise. Ablation latency differences are descriptive and must not automatically be credited to an algorithmic speed gain. Rotating the first case does not remove every predecessor/cache effect in a multi-case sequence.

MultiHop-RAG: dense-only F1 was 10.0%; the capsule framework on that same subset was 10.0%. The 6,000-character baseline retained 84.2% of its 12,000-character baseline F1. These controls distinguish capsule contribution from prompt-budget effects; they are 20-question diagnostics, not validated replacement profiles.

2Wiki bounded corpus: dense-only F1 was 18.3%; the capsule framework on that same subset was 18.3%. The 6,000-character baseline retained 83.7% of its 12,000-character baseline F1. These controls distinguish capsule contribution from prompt-budget effects; they are 20-question diagnostics, not validated replacement profiles.

## 7. Evidence quality and failure analysis

| Group | Context chars B / F | Evidence recall B / F | Evidence MRR B / F | Output-limit hits B / F | B-only / F-only correct |
|---|---|---|---|---|---|
| MetaQA 1-hop | 11966 / 548 | 99.5% / 87.8% | 0.916 / 0.679 | 61 / 8 | 3 / 14 |
| MetaQA 2-hop | 11965 / 569 | 97.4% / 58.4% | 0.088 / 0.292 | 67 / 13 | 0 / 25 |
| MetaQA 3-hop | 11967 / 584 | 37.6% / 27.6% | 0.353 / 0.328 | 56 / 18 | 0 / 4 |
| MultiHop-RAG | 11972 / 5546 | 53.8% / 49.8% | 0.622 / 0.617 | 5 / 0 | 36 / 6 |
| 2Wiki bounded corpus | 10804 / 3295 | 73.2% / 74.0% | 0.975 / 0.975 | 1 / 0 | 20 / 2 |


MetaQA evidence recall uses answer-endpoint proxies and separately scored directed support; it is not interchangeable with annotated document supporting-fact recall. Document evidence recall requires the annotated fact/sentence text in rendered source units. Output-limit hits are retained as generated, not repaired using gold answers. Frequent baseline truncation can depress baseline exact match and inflate relative improvements. A stronger generator, better baseline prompting or different output cap could change the ranking and must be tested symmetrically in a new study.

### Document question types

| Group | Question type | n | EM B / F | F1 B / F |
|---|---|---|---|---|
| MultiHop-RAG | comparison_query | 32 | 62.5% / 31.2% | 62.5% / 31.2% |
| MultiHop-RAG | inference_query | 33 | 72.7% / 18.2% | 74.4% / 22.2% |
| MultiHop-RAG | null_query | 11 | 0.0% / 27.3% | 0.0% / 27.3% |
| MultiHop-RAG | temporal_query | 24 | 45.8% / 25.0% | 46.2% / 25.0% |
| 2Wiki bounded corpus | bridge_comparison | 22 | 40.9% / 9.1% | 47.0% / 16.5% |
| 2Wiki bounded corpus | comparison | 24 | 50.0% / 0.0% | 58.4% / 9.4% |
| 2Wiki bounded corpus | compositional | 42 | 0.0% / 2.4% | 2.1% / 3.9% |
| 2Wiki bounded corpus | inference | 12 | 0.0% / 0.0% | 15.9% / 2.1% |


Full native relation-pattern strata are retained in `analysis.json`; small type counts do not support broad claims about any relation family.

### MultiHop-RAG examples where the baseline was correct

- Question: Who is the individual that, prior to being charged with fraud and conspiracy, was characterized as a reliable cryptocurrency figure by The Verge, convinced a colleague from Jane Street to join his ventures according to Fortune, and is accused by the prosecution of intentionally committing fraud for personal gain as reported by TechCrunch?
  Gold: ['Sam Bankman-Fried']. Baseline: {"answers": ["Sam Bankman-Fried"]}. Framework: ```json {   "answers": [     "answer"   ] } ```. Rendered evidence recall B/F: 50.0% / 50.0%.

- Question: What company, according to TechCrunch, claims to have developed a generative AI model with superior architecture while also spending billions to secure its position as the default search engine and is accused of harming news publishers’ revenues through anticompetitive practices?
  Gold: ['Google']. Baseline: {"answers": ["Google"]}. Framework: {"answers": ["answer"]}. Rendered evidence recall B/F: 66.7% / 66.7%.

### 2Wiki bounded corpus examples where the baseline was correct

- Question: Did the movies A Modern Cinderella and Fangs Of Fate (1928 Film), originate from the same country?
  Gold: ['yes']. Baseline: {"answers": ["yes"]}. Framework: {"answers": ["no"]}. Rendered evidence recall B/F: 100.0% / 100.0%.

- Question: Which film has the director who died first, Madam Satan or Mathar Kula Manickam?
  Gold: ['Madam Satan']. Baseline: {"answers": ["Madam Satan"]}. Framework: ```json {   "answers": [     "Madam Satan",     "Mathar Kula Manickam"   ] } ```. Rendered evidence recall B/F: 50.0% / 50.0%.

On 2Wiki, rendered supporting-evidence recall was slightly higher for the framework (74.0% versus 73.2%) even though answer F1 was much lower. Lower aggregate evidence recall alone cannot explain that regression; evidence presentation, distractors and generation need investigation. This is a diagnosis to test, not a proven single cause. Interpretation must follow the controls: weaker evidence recall points to candidate selection/ranking or budget loss; similar evidence with different answers points toward evidence ordering or generation. Simple co-occurrence capsules do not encode the temporal, comparative or directed relations a question may require. The native planner supplies a learned relation sequence that the generic path lacks. A structure-reconstruction R-GCN objective is not itself an answer-relevance objective. Semantic embeddings being active does not guarantee better answer selection.

## 8. Offline cost and storage coverage

| Corpus | Index preparation B / F (s) | Fresh vectors B / F | Node coverage | Capsule fact coverage | With portals |
|---|---|---|---|---|---|
| MetaQA shared KB | 1.96 / 29.02 | 0 / 0 | 100.0% | 82.9% | 100.0% |
| MultiHop-RAG | 1.22 / 34.36 | 0 / 0 | 100.0% | 86.3% | 100.0% |
| 2Wiki bounded corpus | 24.44 / 20.71 | 1637 / 1052 | 100.0% | 96.0% | 100.0% |


These times cover `index_dataset_bundle` with content-addressed corpus-vector caches and may mix fresh and cached vectors. Baseline persistent cache loading happens during construction and is not fully represented by that timer. The first system can populate embeddings reused by the second. Therefore these numbers document observed setup, not a fair cold-build comparison. They cannot justify an amortized query-count break-even claim. Full process RAM and total index disk size are not measured here. Capsules may duplicate facts; 100% stored coverage through portals does not mean 100% query evidence recall.

## 9. Resource and protocol health

| Group | Low-RAM queries B / F | Minimum free MiB B / F | Max suspend s B / F | Unstable CPU B / F | New runner queries B / F |
|---|---|---|---|---|---|
| MetaQA 1-hop | 31 / 32 | 84 / 11 | 0.001 / 0.003 | 0 / 0 | 0 / 0 |
| MetaQA 2-hop | 48 / 46 | 49 / 49 | 0.001 / 0.001 | 0 / 0 | 0 / 0 |
| MetaQA 3-hop | 20 / 20 | 533 / 534 | 0.001 / 0.003 | 0 / 0 | 0 / 0 |
| MultiHop-RAG | 64 / 43 | 663 / 663 | 0.001 / 0.001 | 0 / 0 | 0 / 0 |
| 2Wiki bounded corpus | 0 / 0 | 948 / 948 | 0.001 / 0.001 | 0 / 0 | 0 / 0 |


Low RAM means less than 768 MiB available before or after a query. Such queries are flagged and remain in the analysis. The host is a shared laptop. Both indexes coexist in one paired driver; separate single-system deployment can have different memory headroom. Memory pressure, paging and thermal behavior can affect latency despite paired rotating order. If flags are present, deployment latency claims need an isolated-machine repeat; no outlier deletion or claim of stable production p95 is warranted. CPU counters and backend model times provide additional checks but do not eliminate machine effects.

### Repeatability check using the repeated reference cases

| Group | Case | Original subset / repeat F1 | Identical contexts | Same answer values | Same EM/F1 |
|---|---|---|---|---|---|
| MetaQA 3-hop | baseline | 6.9% / 4.1% | 20/20 | 14/20 | 18/20 |
| MetaQA 3-hop | framework | 19.4% / 21.9% | 20/20 | 15/20 | 16/20 |
| MultiHop-RAG | baseline | 47.5% / 47.5% | 20/20 | 20/20 | 20/20 |
| MultiHop-RAG | framework | 10.0% / 10.0% | 20/20 | 18/20 | 20/20 |
| 2Wiki bounded corpus | baseline | 25.0% / 25.0% | 20/20 | 18/20 | 20/20 |
| 2Wiki bounded corpus | framework | 17.9% / 18.3% | 20/20 | 15/20 | 19/20 |


This reuses the baseline/framework cases already repeated in the ablation run; no extra experiment was launched. The original-column scores are for those exact 20 IDs, not all 100 final questions. Nonidentical outputs under temperature 0 and seed 42 show why a seed alone does not prove service-level determinism. Query embedding, evidence ranking and generation state can vary; identical contexts with different parsed answers isolate generation variability. The primary report retains its original 100-question answers. Bootstrap question intervals do not include this run-to-run component. Large document-quality regressions remain the observed result; precise small ablation differences should not be overinterpreted.

## 10. What can be claimed, and what should happen next

The study establishes the measured per-dataset trade-offs for a frozen planner-free implementation under one shared protocol. It does not establish general success across corpora, canonical GRAG superiority, full-Wikipedia retrieval, GPU energy savings, or production throughput. The exact-match and F1 tables decide the 80% criterion; faster wrong answers do not satisfy it.

The practical next candidate should be chosen from the component evidence, especially the equal-budget baseline and dense-only document control. If those simpler controls match or exceed capsule quality, retain the simpler path until capsules demonstrate incremental value. Improving generic relation extraction, source diversity and question-conditioned evidence ranking is a more defensible next experiment than enabling a MetaQA-trained planner everywhere. Use a new development split and freeze before another held-out test; do not tune against these final labels. A canonical GRAG reproduction and repeated isolated-hardware measurements are necessary before a publishable cross-system optimization claim.

## 11. Reproduction and artifacts

Worktree: `D:/Coding/S7/grag-semantic-fix`, branch `fix/semantic-pathway`. Changes are uncommitted for review. The original checkout was not modified. The experiment does not require retraining a planner or R-GCN for the primary profile. Local dataset files and the two Ollama models are required. All phases run serially; wait for completion before the next command. Preserve the archived result directory before reproducing into the same path.

```powershell
conda run -n torch-gpu python -m pytest -q
conda run --no-capture-output -n torch-gpu python -u scripts/benchmark_framework.py --phase dev
conda run -n torch-gpu python scripts/audit_framework_sampling.py
conda run --no-capture-output -n torch-gpu python -u scripts/benchmark_framework.py --phase final
conda run --no-capture-output -n torch-gpu python -u scripts/benchmark_framework.py --phase ablations
conda run -n torch-gpu python scripts/analyze_framework.py
conda run -n torch-gpu python scripts/report_framework.py
conda run -n torch-gpu python scripts/export_framework_report.py
```

The source was frozen as `25c1af2a7b16d5bda2c649681c28650b2bb4920c65dab2eba50f22253aba96e6`. Runner SHA-256, model digests, GPU, package versions, full case configurations and corpus/sample fingerprints are recorded in each `run_config.json` and the phase protocol files. The final and ablation runner source is archived as `reports/framework_v8/benchmark_runner.py`.

- `reports/framework_v8/analysis.json`: paired effects, bootstrap intervals, question-type strata, errors and health checks.
- `selection.json`: development-only profile selection.
- `sampling_audit.json`: disjointness and evidence-availability checks.
- `final/<group>/`: raw contexts/answers, scored query CSV, compute summary, checkpoints and run configuration.
- `ablations/<group>/`: the same artifacts for component controls.
- `framework_method.md`: architecture, generic behavior, settings and cost model.
- `reports/framework_v8_memory_pressure/`: quarantined initial development attempt; excluded from headline results.

# Corrected implementation and measured results

Latest handoff: 2026-09-14. The shared architecture and correctness fixes are implemented, 52 tests pass, and both corrected R-GCN artifacts have completed 30 epochs. The final answer-set contract restores MetaQA LLM exact match to 75% on the 20-question smoke test. General document QA remains below the requested 70% target; see the final contract section and document results below.

This report concerns schema 6 of the final-year project. Work was implemented and tested locally on Windows with an RTX 4050 Laptop GPU. Earlier audit reports describe the pre-fix system and must not be mixed with these measurements.

## What changed

- Replaced the old partitioning criteria with a custom method: sampled shortest-path betweenness, marginal neighborhood coverage, connected region growth, relation/direction-balanced capsule expansion, and explicit boundary facts. There is no Leiden or PageRank step.
- Fixed long-document chunk identity collisions and text truncation. Every chunk has a document hash plus its index; graph chunk nodes retain the full source text. NEXT_CHUNK edges now connect distinct chunks.
- Capsule validation preserves an anchor-rooted connected tree, retains only edges with present endpoints, respects size budgets, and rebuilds summaries and statistics. Hubs are retained with bounded fan-out. Every graph node is covered; omitted facts are retained as portals.
- Fixed direction rendering and valid role revisits. A person may be both director and writer in one explanation; search forbids reusing the same fact rather than indiscriminately rejecting repeated entities. Bracketed movie titles no longer create additional partial-title seeds.
- Added a lightweight learned relation planner trained on complete-split stratified MetaQA samples. Runtime receives question text, not gold hop/type labels. NumPy inference predicts directed relations, then bounded indexed traversal retrieves witnesses. Native answers can be emitted from rendered path endpoints with no embedding or LLM call.
- Removed the unsupported cosine comparison between folded text coordinates and hand-built structural statistics. R-GCN reconstruction is retained as an optional experiment and is not credited for the fast native-KB answer path.
- Added dense-source/capsule-source rank fusion for document QA. Only sources and path facts actually rendered inside the context budget are scored. Capsule overviews are excluded from evidence.
- Corrected Nomic search_query/search_document prefixes, cache namespaces, source/model/artifact fingerprints, held-out sampling, answer-set scoring, explicit abstention handling, and generation-attempt denominators. The default baseline includes uncached query embedding work; model warmup and offline indexing are separate.
- Unified notebook and CLI workflows. The notebooks call the shared corrected trainers/evaluator instead of duplicating incompatible implementations.

## Training completed

The relation planner trained on 30,000 official MetaQA training questions (10,000 per hop, proportionally stratified) and evaluated on 3,000 development questions (1,000 per hop). Development relation-pattern accuracy was 100% at each hop. This is a templated benchmark; relation-pattern classification is not answer accuracy or evidence of general language understanding.

Both R-GCN models trained for 30 epochs with unique facts split before inverse message edges were built. All known true tails were excluded from sampled negatives. Validation facts were absent from message passing. Reported ranking metrics use 99 unique filtered negative tails for each of 1,000 validation examples.

| Training corpus | Unique train facts | Unique validation facts | Split duplicates | Sampled-tail MRR | Sampled Hits@10 |
|---|---:|---:|---:|---:|---:|
| MetaQA | 120,211 | 13,356 | 0 | 0.2736 | 42.6% |
| MultiHop-RAG | 196,219 | 21,802 | 0 | 0.1635 | 32.0% |

These are link-reconstruction scores, not QA accuracy. DistMult is a symmetric decoder and remains a limitation for directional relation reconstruction. Neither model has demonstrated an incremental QA benefit over the lightweight planner, so it is excluded from the default fast-path claims.

## Held-out native-KB answer results

The fixed configuration was tested on 500 stratified official test questions per hop (1,500 total). It used 512 candidate endpoints, up to 100 rendered witness paths, 12 selected capsules, and a 12,000-character context budget. The same trained planner/configuration served all hop levels.

| MetaQA hop | Full answer-set exact match | Answer-set F1 | Mean query latency | p95 latency |
|---|---:|---:|---:|---:|
| 1 | 93.4% | 97.76% | 4.74 ms | 9.45 ms |
| 2 | 97.2% | 99.35% | 5.36 ms | 9.47 ms |
| 3 | 97.0% | 99.79% | 5.55 ms | 10.45 ms |

These are actual answer-set scores from learned-plan symbolic execution, not substring context-hit scores. Timing includes entity extraction, routing, relation prediction, traversal, context construction and answer serialization on CPU, excluding offline indexing. The run occurred while embedding-index preparation was active; hardware contention can affect these timings. No LLM or query embedding was called by this native branch.

The result is above the requested 70% accuracy target **on this sampled MetaQA task**. It does not establish 70% accuracy for arbitrary document QA or for an R-GCN-only architecture. The official KB contains ambiguous names and some QA labels contain replacement characters; these were not silently repaired using test answers.

## Capsule attribution

The selected-capsule-only test ablation achieved 75.2%, 65.8%, and 14.2% answer-set exact match for 1/2/3 hops; corresponding F1 was 83.14%, 81.75%, and 26.69%. Thus the high three-hop result requires boundary-fact access and relation planning. It cannot be attributed to capsule partitioning alone.

The final MetaQA build has 8,102 capsules, full node coverage, 82.90% of graph edge IDs inside capsules, and all remaining facts represented by 23,036 portals. The MultiHop-RAG training graph has 3,297 capsules, full node coverage, 85.29% edge coverage inside capsules, and 34,802 portals. These are graph integrity/coverage figures, not answer accuracy.

`max_overlap_ratio` reserves a fraction of the maximum node budget for outside-region nodes; it is not a hard fraction of a partially filled capsule. Hubs and observed overlap ratios are diagnostics. Only the node/edge budgets, connectivity and retained-endpoint invariants are hard guarantees.

## Reproduction and artifacts

Use the root `Run.md`. Corrected models are in `artifacts/models/relation_plan_v6.*`, `artifacts/rgcn/metaqa_corrected_v6/`, and `artifacts/rgcn/multihop_rag_corrected_v6/`. Test records and per-question metrics are under `reports/corrected_v6/native_final/test/betweenness_coverage/`. Development ablations are under `reports/corrected_v6/ablation_final/`.

The old `reports/corrected_v6/native/dev/degree/` directory is an intermediate failed run produced while an entity-extraction regression was being fixed. It is superseded by `ablation_final`; it is not evidence for a degree-vs-betweenness conclusion. Earlier development runs also predate the final bracket-title fix.

## Degree versus betweenness

Both custom anchor strategies were evaluated on the same 200 development questions per hop with the final entity-linking logic. All-fact learned-plan answers were identical between strategies. Selected-capsule-only answer-set F1 was:

| Hop | Degree | Betweenness + coverage |
|---|---:|---:|
| 1 | 89.25% | 86.70% |
| 2 | 82.93% | 82.98% |
| 3 | 24.82% | 23.86% |

Sampled betweenness did not provide a consistent advantage here. Keep it as an explicit experimental option, and use the degree ablation when assessing whether its offline cost is justified. These runs overlapped different background indexing loads, so their wall-clock differences are not a controlled measurement of centrality cost.

## Verification

52 regression and existing tests pass. The tests cover long chunk IDs/full text, capsule connectivity and retained endpoints, true-negative filtering, split deduplication, structured answer scoring and explicit abstention, directed role revisits, capsule-only traversal restrictions, bracket entity linking, source fusion budgets, query/document embedding roles, and graph-update index refresh. Modified Python files also pass Ruff undefined-name/unused-import checks and compile checks.

The standalone chart is `reports/corrected_v6/qa_ablation.png` (also available as PDF). Raw per-question records remain available for inspection; no intermediate failed run has been substituted for a final result.

## Matched retrieval comparison

Both systems were evaluated sequentially on the same 200 stratified official test questions for each of 2 and 3 hops, using the same full KB and 12,000-character context ceiling. Default uncached query embeddings were included; one generic embedding warmup was recorded separately. The full normal vector index was persisted and reused.

| Hop | Normal mean / p95 | Optimized mean / p95 | Mean speedup | Normal supported-answer recall | Optimized supported-answer recall |
|---|---:|---:|---:|---:|---:|
| 2 | 184.86 / 235.41 ms | 5.80 / 10.55 ms | 31.9x | 97.59% | 99.97% |
| 3 | 177.64 / 219.29 ms | 5.17 / 9.40 ms | 34.4x | 26.03% | 99.69% |

These are retrieval-only comparisons, not generated-answer scores. The optimized system has task-supervised relation planning and skips native query embeddings; the baseline is dense-plus-graph retrieval without that planner. This is a system-level comparison against this repository's baseline, not a controlled comparison differing only in partitioning and not an evaluation of Microsoft GraphRAG. The three-hop baseline's bounded generic expansion loses many complete relation chains even when an answer string appears somewhere in context.

For 2 hops, average normal query costs were about 105.8 ms embedding, 24.7 ms dense search and 46.3 ms graph ranking. Optimized routing averaged 4.54 ms, planned search 0.62 ms and context construction 0.44 ms. Thus query embedding/ranking avoidance explains most of the gain; centrality itself runs offline.

## Earlier same-generator smoke test (prior answer prompt)

Qwen3:4b-instruct answered the same 20 stratified three-hop test questions using saved rendered contexts from each system. Decoding used temperature 0, a 512-token generation limit and an 8192-token context window. Both systems received the same prompt and model parameters. The baseline obtained 5% full answer-set exact match and 26.47% set F1; optimized contexts obtained 75% exact match and 94.55% set F1. These are small-sample generated-answer results, distinct from the 500-question symbolic runs.

Recorded mean generation time was 7.71 seconds for baseline contexts and 4.24 seconds for optimized contexts, excluding retrieval. The first baseline request included a cold model load, so these means are not a controlled latency comparison. This run checks whether the selected evidence is usable by the same LLM; it does not establish full-test-set generated accuracy.

## General architecture

The default configuration has no MetaQA planner dependency. The MetaQA preset explicitly enables its trained artifact; the shared runtime reads arbitrary directed relation plans from artifact metadata. Movie-specific role definitions live in the dataset adapter. Documents always use semantic capsule routing alongside dense source retrieval, including questions with no recognized entity or bracket notation. Regression tests exercise these cases and a synthetic geography-ontology planner. See `docs/shared_retrieval_architecture.md`.

The corrected MultiHop-RAG R-GCN was retrained after the final entity-extraction repair: 609 documents, 9,090 chunks, 42,110 nodes and 236,641 graph edges. Its training construction uses 900-character chunks; the document retrieval preset uses 850-character chunks and its own rebuilt capsules. These artifacts are therefore not silently substituted into an incompatible retrieval index.

The batched embedding server initially rejected longer document capsule summaries because 8192 total context tokens divided across 16 slots allowed only 512 tokens per input. The helper now defaults to 32768 total tokens (2048 per slot), and HTTP failures retain the server explanation. This is a runtime configuration fix; source evidence is not truncated to work around it.

## Document retrieval measurements

The shared pipeline was exercised on 40 stratified MultiHop-RAG held-out-partition questions against all 609 documents, and on 20 2Wiki validation questions against 180 deduplicated articles from 20 context rows. The latter is explicitly a small-corpus diagnostic. The document configuration was adjusted after inspecting these samples, so these are exploratory engineering results rather than an untouched final test for model selection. No question labels enter retrieval.

The fast document default skips enumeration of co-occurrence paths and retains semantic capsule routing plus dense/capsule source fusion. Path enumeration remains available as `--document-path-search`.

| Dataset / system | Supporting-evidence recall | Mean query time | Median query time | p95 query time |
|---|---:|---:|---:|---:|
| MultiHop-RAG / normal_grag | 44.68% | 44.08 ms | 41.55 ms | 63.48 ms |
| MultiHop-RAG / optimized_grag | 41.90% | 62.48 ms | 56.46 ms | 132.06 ms |
| 2Wiki small corpus / normal_grag | 91.25% | 37.33 ms | 30.27 ms | 104.34 ms |
| 2Wiki small corpus / optimized_grag | 97.50% | 32.40 ms | 31.99 ms | 44.80 ms |

Supporting-evidence recall has 36 non-null MultiHop-RAG questions and all 20 2Wiki questions in its denominator. It is not answer accuracy. The optimized context contained the answer string for 14/18 MultiHop-RAG span questions and 16/16 2Wiki span questions; boolean and unanswerable questions are excluded from that string-match statistic.

The initial path-enabled document run is retained under `reports/corrected_v6/documents/`. Its optimized mean query times were 91.58 ms (MultiHop-RAG) and 48.89 ms (2Wiki), with supporting recall 43.98% and 97.5%. The fast configuration obtained 62.48 ms and 32.40 ms respectively, at 41.90% and 97.5% recall. These sequential runs have hardware variability; the removed search stage is the direct evidence of reduced work. The initial baseline means were inflated by isolated slow requests, so they must not be used to claim a large document speedup.

MultiHop-RAG does not yet demonstrate a latency or supporting-recall advantage over the repository baseline. The 2Wiki sample shows higher support recall at similar typical latency, with fewer slow tail requests in this run. Neither supports extrapolating MetaQA's 32-34x speedup to general document QA. Per-query timings and offline indexing reports are retained in each `run_config.json` / record file.

## Answer prompt correction

The first document-generation diagnostic exposed an answer-contract problem: a prompt asking for every supported entity sometimes produced separate answers for clauses of a single yes/no claim. A shared `evidence_qa_prompt()` now directs the model to answer the whole question, emit exactly one overall yes/no decision when requested, return one concise answer for a single-item question, and use a list for multiple entities. It uses question meaning, not benchmark question-type annotations. Both pipelines and saved-context replay use this same prompt, version `whole_question_json_v1`.

The old partial document generation runs under `reports/corrected_v6/generation/` are diagnostic history and must not be mixed with the final prompt runs under `generation_final/`. The earlier MetaQA same-generator table above used the previous prompt; updated results follow below.

## Corpus and generation diagnostics

All 100 annotated MultiHop-RAG facts and all 48 annotated 2Wiki supporting sentences for these retrieval samples are present verbatim in the full loaded documents. The local evidence-recall ceiling is therefore 100%; the measured shortfall is not due to missing dataset files. See `reports/corrected_v6/document_fact_coverage.json`. Strict fact matching requires a fact to occur inside a rendered evidence unit, so a fact split across chunk boundaries can still be missed.

Document generation failures include selecting a birth/death date when asked for a place, returning a director when asked for a film, resolving comparisons incorrectly, and returning abbreviated names instead of the full annotated answer. A three-question end-of-prompt question-repeat probe improved one partial answer but left the others wrong; it was not adopted. High source-fact recall is not sufficient evidence of strong reasoning by this local 4B model.

A separate transport diagnostic found that this Windows environment takes about 2.02-2.08 seconds to call `/api/version` through `localhost`, versus 0.016-0.020 seconds through `127.0.0.1`. The Ollama LLM/embedding adapters and CLI now default to the explicit IPv4 loopback, with an override available. This removes connection fallback overhead without changing inference inputs. The paired generation results below were collected before this transport change, using `localhost`; their wall times must not be presented as the optimized final transport latency. Three short diagnostic generation requests also ran during the final MetaQA phase, so use this run for answer quality rather than a controlled latency claim.

## Automatic-cardinality generated answers (diagnostic)

Each pair used the same 20 questions, the same saved retrieval contexts, Qwen3:4b-instruct, temperature 0, a 512-token generation limit and an 8192-token context window. Question IDs were checked for exact agreement between systems. This is a small exploratory smoke test; the document prompt was revised after initial diagnostics. Scores use the local evaluator, not an official benchmark submission.

| Dataset | Baseline exact match | Optimized exact match | Baseline F1 | Optimized F1 |
|---|---:|---:|---:|---:|
| MetaQA 3-hop | 5% | 65% | 26.22% | 81.38% |
| MultiHop-RAG | 55% | 55% | 55.00% | 55.00% |
| 2Wiki small corpus | 45% | 30% | 58.24% | 44.59% |

MetaQA F1 is answer-set F1; document F1 is normalized token F1. They are different metrics. The shared prompt improved whole-question boolean handling in the initial MultiHop-RAG diagnostic, but reduced MetaQA generated answer-set completeness compared with the earlier set-oriented prompt (75% exact match / 94.55% set F1). The symbolic MetaQA branch is unaffected because it serializes rendered answer endpoints directly.

The requested 70% target is demonstrated by the larger sampled native-KB symbolic experiment, not by general document QA. MultiHop-RAG is 55% and the small 2Wiki experiment is 30% generated exact match with the current shared prompt and local model. These results do not justify presenting the system as a general 70%-accurate or consistently faster GraphRAG replacement.

The next research priority is selecting compact evidence that supports every comparison/bridge and testing whether a small reranker or more capable generator improves answer accuracy enough to justify its latency. Increasing centrality complexity is not supported by the measured degree-vs-betweenness ablation. Larger untouched document evaluations are needed after those choices are fixed.

The generation transport check repeated one saved context in ABBA host order. All four answers were identical. Mean time outside the model server fell from 2.071 seconds to 0.012 seconds. This isolates roughly 2.06 seconds of connection overhead removed per request on this machine; it is not an inference-speed or accuracy improvement. Raw results are in `reports/corrected_v6/transport_latency.json`.

## Final answer-cardinality contract and handoff (2026-09-14)

The runtime now exposes a generic `answer_cardinality` setting in both pipelines. `auto` retains the exact document prompt used above; `set` requests all distinct supported answers without imposing a single-answer constraint. MetaQA presets explicitly select `set` for both systems. Any other dataset can select this contract too. The setting is a dataset/API output requirement, not a rule inferred from gold question types or answer values. `--answer-cardinality` is available in both evaluation CLIs and the selected value is recorded in reports.

The same 20 saved MetaQA three-hop questions were rerun for both systems with `set`, the same local Qwen model and decoding settings, and the corrected IPv4 loopback URL. Sample IDs and completion counts were verified.

| System | Answer-set exact match | Answer-set F1 |
|---|---:|---:|
| normal | 5% | 26.47% |
| optimized | 75% | 94.55% |

This resolves the automatic-cardinality regression (65% to 75% optimized exact match) and restores the earlier complete-set result. It does not change symbolic MetaQA answers or the document prompt. The optimized generation-only mean was 1.58 seconds, median 1.20 seconds and p95 4.74 seconds on this small sample. Baseline timing includes a 47.83-second cold first request, so its mean must not be used as a controlled speedup claim. Raw results are in `reports/corrected_v6/cardinality_final/`.

No training or evaluation jobs remain pending. Both 30-epoch graph artifacts and the 49-class generic relation-plan artifact were checked. All 52 tests pass; modified Python files pass Ruff checks and compilation, and modified notebooks pass schema validation. The remaining shortcomings are measured research limitations: document QA accuracy, MultiHop-RAG evidence selection/latency, and lack of a consistent betweenness advantage. They have not been relabeled as completed performance targets.

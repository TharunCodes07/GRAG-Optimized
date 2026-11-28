# Framework evaluation checks

Objective: lower query latency and query compute while retaining at least 80% of the corrected repository GraphRAG baseline accuracy. This means relative retention, not 80% absolute accuracy.

## Before experiments

- Confirm no other training/evaluation job is running. Only the idle local Ollama service was present.
- Verify baseline graph integrity, direction/provenance rendering, answer-set scoring, explicit abstentions, and common prompts.
- Run regression tests and generic-ontology/document fixtures. All 83 pass before development evaluation.
- Ensure the primary profile has no relation planner or trained R-GCN/query projector and no dataset-name conditions in retrieval.
- Treat native typed graph versus text corpus as input schemas. Adapters, output contracts and scoring may differ; query-time retrieval hyperparameters must be shared.
- Make 2Wiki corpus selection independent of evaluation question count. Report it as a bounded article pool, not full Wikipedia.
- Keep prior v7 test question IDs out of the new final MetaQA/MultiHop-RAG sample.
- Use train/dev data only for profile screening, then freeze source and profile before final evaluation.

## Measurements

- Same question IDs, corpus, Nomic embedding model, Qwen2 1.5B generator, system prompt, output ceiling and decoding settings within each paired comparison.
- No cached query embeddings or answers. Warm model runners first.
- Time fresh retrieval and actual retrieval-plus-generation separately in the same request.
- Measure driver plus Ollama process-tree CPU core-seconds. Record Ollama embedding-service and LLM-evaluation time as model-work proxies, plus prompt/output token counts and dense-scoring MAC estimates.
- Do not call proxy timings GPU FLOPs, exact GPU kernel time, energy or total compute.
- Rotate the first system per question; execute sequentially. Wait for each process to finish before starting another phase. No unrelated tests run during timed evaluation.
- Report exact match and F1 retention separately. When baseline accuracy is zero, its relative retention is unassessable, not an automatic pass.
- Include paired uncertainty and absolute scores; do not hide a failing dataset with an average.

## Ablations and final report

- Main result: one planner-free profile across MetaQA 1/2/3-hop, MultiHop-RAG, and bounded-corpus 2Wiki.
- Separate controls: graph semantics disabled, legacy source fusion, native planner, compatible native R-GCN, capsule-only traversal, direct semantic graph search, and document dense-only retrieval.
- Keep specialized planner and symbolic answer results outside the general-framework claim.
- Record index preparation and actual corpus sizes separately from query cost.
- Produce an architecture explanation, frozen protocol, per-question results, per-dataset acceptance table, limitations, and reproducible commands.


## Completed study

All sequential development, final and component-control jobs have ended. The functional suite passed 84 tests before final timing. The 500-question primary comparison and 420 ablation answers are analyzed in [the final report](framework_final_report.md); [the method guide](framework_method.md) explains the settings in plain language. Both document datasets failed the 80% relative-quality target. RAM pressure and model-state variation limit latency conclusions. No benchmark jobs or loaded Ollama models remain. Raw outputs, exact configs, question IDs and validation records are retained under `reports/framework_v8/`.

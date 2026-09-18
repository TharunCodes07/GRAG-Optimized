# Shared retrieval architecture

The default `OptimizedGraphRAGConfig()` has no relation planner or dataset-specific
model dependency. MetaQA, MultiHop-RAG and 2Wiki share capsule construction,
indexing, bounded traversal, evidence rendering and evaluation infrastructure.

```mermaid
flowchart TD
    A[Dataset adapter] --> B[Documents and optional native graph]
    B --> C[Shared graph constructor]
    C --> D[Connected capsules and boundary facts]
    D --> E[Capsule and directed-neighbor indexes]
    B --> F[Source chunk vector index]
    Q[Question text] --> G[Entity linking and query embedding]
    G --> E
    G --> F
    E --> H[Bounded evidence search]
    H --> I[Source rank fusion and context budget]
    F --> I
    I --> J[Answer generation]
```

## Dataset boundaries

| Input | Shared behavior | Adapter-specific responsibility |
|---|---|---|
| Native triples, such as MetaQA | Connected capsule construction, indexed directed traversal, witness rendering | Entity/relation normalization and optional supervised relation-plan labels |
| Documents, such as MultiHop-RAG | Chunking, entity/chunk graph, semantic capsule routing, dense source fusion, LLM answers | Corpus loading, source provenance and held-out question split |
| Article collections, such as 2Wiki | Same document pipeline | Deduplicated articles, supporting sentences and official validation split |

Document questions use semantic capsule routing even when entity extraction finds
a capitalized name. One query embedding is reused for capsule routing and source
search. Generic document retrieval skips path enumeration by default; enable
`document_path_search=True` (CLI `--document-path-search`) to measure that ablation
or use a stronger semantic relation extractor. Questions without recognized entities still retrieve dense sources and
semantically relevant capsules. The general pipeline does not receive gold
question types, hop counts, supporting facts or answers.

The current inexpensive document extractor identifies entities and co-occurrence,
plus `MENTIONS` and `NEXT_CHUNK` links. Co-occurrence is not a verified semantic
relation. Original source text is therefore the evidence for document answers.
A stronger extractor can implement `EntityRelationExtractor` without changing
the capsule or retrieval layers; its indexing cost must be measured separately.

## Optional native-graph acceleration

The MetaQA evaluation preset explicitly enables a trained relation planner. Its
movie-role label conversion lives in `src/adapters/datasets/metaqa_schema.py`.
The runtime loads `class_plans` from the artifact and accepts arbitrary directed
relation names. The same interface can serve a separately trained planner for
another ontology. It does not automatically make the MetaQA weights useful on
another dataset.

When enabled for a native graph, confident plans can return answer endpoints from
rendered witnesses. Without a usable plan, retrieval uses bounded generic search;
`auto` answer mode uses the LLM, while explicit `symbolic` mode abstains. R-GCN
embeddings are optional and require matching artifacts; the default pipeline
does not compare incompatible semantic and handcrafted structural coordinates.

## Adding a dataset

Implement `DatasetAdapter.load()` returning `DatasetBundle`. Documents need stable
IDs, complete text and provenance metadata. Native edges need stable IDs,
directed endpoints and relation names. `EvaluationSample` contains question text,
answer labels and evaluation-only metadata. Keep question/answer annotations out
of indexed documents. Register the adapter and add an evaluation preset with
explicit corpus and question split limits. No changes to the capsule algorithms
or runtime relation vocabulary are required.

## Scope of the evidence

MetaQA's supervised symbolic answer accuracy and skipped embedding latency cannot
be extrapolated to document QA. Report each dataset separately, distinguishing
retrieval support recall, generated-answer exact match/F1, indexing cost, and
query latency. A small 2Wiki corpus is a corpus-size ablation, not a full-corpus
benchmark. See `corrected_implementation_report.md` for measured results.

## Answer cardinality

Both pipelines use the same prompt builder with an explicit `answer_cardinality`
contract. The default `auto` handles whole-question yes/no decisions and ordinary
answers. `set` requests all distinct supported values, including questions whose
grammar looks singular but whose graph answer contains several entities. MetaQA
presets set this contract for both systems. Any new dataset can use either
contract without adding relation names or question-type rules to the core.
Generation and saved-context reports record the selected contract.

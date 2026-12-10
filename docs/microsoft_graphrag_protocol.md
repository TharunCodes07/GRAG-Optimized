# Microsoft GraphRAG retrieval comparison

The requested baseline is **Microsoft GraphRAG Local Search**, using the published
`graphrag==3.3.0` implementation. The repository's older hybrid baseline and
SimGRAG are different methods and are excluded from this comparison.

Local Search is the entity-specific query mode documented by Microsoft:
https://microsoft.github.io/graphrag/query/local_search/ . Global Search answers
corpus-wide questions through community reports; it is not the primary mode for
the bracketed entity questions in MetaQA.

## Shared input and index

Use Microsoft's supported Bring Your Own Graph interface
(https://microsoft.github.io/graphrag/index/byog/) so both systems receive the
same authoritative native MetaQA facts: 40,124 normalized entities and 134,741
typed directed relationships. Each fact also supplies one linked source text
unit. There is no LLM re-extraction of the graph. Entity descriptions contain
the name and the first four incident facts, capped at 800 characters. The index
does not use QA answers, question types, or supporting-path annotations.

Use the official hierarchical Leiden operation, maximum cluster size 10, seed
42, keeping disconnected components (`use_lcc=False`). Query community level
0. Build its reports with the official degree-sorted report-context operation,
8,000 input tokens, default report prompt and response schema. The first five
level-0 reports were generated with Gemini 3.5 Flash-Lite through the supplied
API key; Gemini then began returning 503s mid-run, so the remaining 109
reports were completed with Groq's qwen/qwen3.8-27b (OpenAI-compatible API,
free-tier rate limits respected), on the identical official
context/prompt/schema pipeline, to keep all 114 reports homogeneous. Limit
reports to 600 words rather than the
default 2,000. Record these departures from the default Microsoft model and
index configuration; this is not an OpenAI-model reproduction.

Use Nomic Embed Text (768 dimensions, documented query/document prefixes) and
the official LanceDB vector-store adapter. Keep Local Search configuration
defaults: 12,000 context tokens, 50% source text, 15% reports, top-k entities 10,
top-k relationships 10. Do not modify official query or ranking code.

An initial Qwen2 1.5B report attempt copied the prompt's worked example instead
of the actual community. Those outputs were rejected before querying. Report
checks must reject malformed/truncated JSON, example copying and reports that
mention no member of the input community. This is an indexing check, with no QA
labels involved.

## Locked questions and conditions

Use the same 300 frozen TEST questions as the capsule-generation study, 100 per
hop. A 10-per-hop wiring check is allowed; it is part of those 300, not a fresh
test set. Do not tune parameters against their results.

Evaluate official Local Search in two explicitly named modes:

- **Standard**: semantic entity matching only, as in normal Local Search.
- **Explicit anchor**: additionally pass the entity name already bracketed in
  the question through the official `include_entity_names` argument. Capsules
  also receive this anchor. This uses no gold answer or relation path.

The capsule comparators are the already selected reference, label propagation,
and radius-3/boundary-0.30 configurations, construction seed 42. Use the stock
exact-seed top-32 candidate pool. Greedily accept whole capsules whose union
fits the common 12,000-token ceiling. Token costs use the official tokenizer
and `id|fact` source rows; headers count. This is a new budget condition,
declared before scoring this comparison. It does not retune capsule generation.

## Quality and timing

Primary quality measures concern retrieval, **not generated-answer accuracy**:

- Gold-answer name presence in the delivered context (macro recall and all
  answers present). This can overstate useful evidence and is reported as such.
- Gold-answer reachability along the annotated relation path using only
  explicit facts actually delivered in source, relationship, or entity
  description rows (macro recall and complete coverage). Annotations are used
  only after retrieval for this scoring diagnostic. Reports may paraphrase
  additional useful evidence, so this is a lower bound on their factual content.

Do not credit every relationship in a retrieved community. Do not confuse
context coverage with answer EM/F1 or with published SimGRAG Hits@1. A secondary
common frozen-LAYA symbolic reader may be scored separately and must retain
that name and limitation.

Measure fresh, warm-model query latency on this laptop: Nomic query embedding,
LanceDB matching and official context assembly for Microsoft; anchor routing,
whole-capsule selection and context serialization for capsules. Record planning
and restricted execution separately when used. Exclude graph/model loading,
offline indexing, community report generation and the final answer LLM.
Record median and p95 across questions. Indexing jobs must have finished before
timing. Alternate the two Microsoft conditions' order per question. Keep
uncached query embeddings. Report token counts and realized fact counts so
the common ceiling is not mistaken for equal work.

This is a local native-KG adaptation of official Local Search. It does not
establish the accuracy or latency of Microsoft's default OpenAI-based indexing,
its Global/DRIFT modes, or an end-to-end document extraction pipeline.

# 5. Baseline RAG Systems

These baselines are useful for understanding the extra work performed by
GraphRAG. They live under `src/rag/`.

## 5.1 Dense NormalRAG

`NormalRAG` means plain vector RAG here.

### Indexing

```text
input Document/string/dict iterable
  -> normalize_documents
  -> if none: empty report
  -> chunk documents
  -> if no chunks: report with document/chunk counts
  -> embed every chunk text
  -> zip chunks with returned vectors
  -> VectorDocument metadata adds document_id and chunk_index
  -> vector_store.upsert_many
  -> RAGIndexingReport
```

Important edge case: this class does not explicitly verify that the embedding
adapter returned the same number of vectors. Python `zip` stops at the shorter
side. Normal GraphRAG does perform an explicit count check.

### Retrieval

`limit = top_k or config.top_k`. Because this uses truthiness, passing `top_k=0`
does not disable results; it falls back to the configured value. GraphRAG uses a
different explicit `None` check and can honor zero.

The question is embedded, the vector store returns the top matches, and each is
converted to:

```python
RetrievalResult(
    id=vector document ID,
    text=stored chunk text,
    score=cosine score,
    metadata=stored metadata,
    source="vector",
)
```

### Context

If results are empty, context is `""`. Otherwise:

```text
[Vector evidence]
1. source=... retriever=vector score=...
chunk text
```

Source choice is the first truthy value among `document_id`, `source`,
`source_document_id`, and result ID. If the assembled string exceeds the
character cap, it is sliced and trimmed to the preceding newline.

### Generation

The prompt contains question, context, and a concise-grounded-answer
instruction. `RAGConfig.system_prompt` tells the LLM to use only supplied
context and state what is missing. This is an instruction, not a formal
guarantee.

## 5.2 BM25RAG

BM25 is lexical. Tokenization uses `[A-Za-z0-9_]+` and lower-cases tokens.
Punctuation disappears; underscores remain part of tokens.

For query term `t` in document `d`:

```text
idf(t) = log(1 + (N - df(t) + 0.5) / (df(t) + 0.5))

score contribution =
idf(t) * tf(t,d) * (k1 + 1)
---------------------------------------------
tf(t,d) + k1 * (1 - b + b * |d| / avgdl)
```

Defaults: `k1=1.5`, `b=0.75`.

- rare terms have larger IDF;
- repeated terms help but saturate;
- document length is normalized;
- if average length is zero, denominator uses 1.0.

### Upsert and delete correctness

Upsert first deletes any old version so document frequencies are not counted
twice. Delete decrements document frequency for every unique term and removes a
term from the global counter when its count reaches zero. Average length is
recomputed after changes.

### Search branches

- no query terms or no documents -> `[]`;
- metadata filters do not match -> skip document;
- score at or below zero -> skip document;
- otherwise sort descending and truncate.

BM25RAG uses the same chunker, context builder, and answer prompt pattern as
dense RAG.

## 5.3 HybridRAG

HybridRAG composes an existing `NormalRAG` and `BM25RAG`.

Indexing normalizes documents once, then calls both child indexers. It reports:

- documents: normalized count;
- chunks: maximum of child chunk counts;
- vectors: dense child vector count;
- details: both child reports.

Retrieval asks each child for the same limit and combines rankings with
reciprocal rank fusion (RRF):

```text
contribution = 1 / (rank_constant + rank)
default rank_constant = 60
fused score = sum of contributions across result lists
```

RRF uses ranks rather than incomparable raw BM25/cosine scales.

If an ID appears in both lists, its contributions are added. The first observed
result supplies text/base metadata; metadata then records
`hybrid_sources` and `hybrid_score_parts`. Source becomes `hybrid`.

If two different chunks accidentally share an ID, they are treated as the same
result. Stable unique IDs are therefore an invariant.

## 5.4 What these baselines cannot directly do

Dense/BM25/hybrid retrieval returns independent chunks. It can retrieve two
supporting chunks, but it does not explicitly traverse:

```text
query entity -> relation -> intermediate entity -> relation -> answer
```

GraphRAG adds explicit entity/relation representation and bounded traversal.

## 5.5 Instrumentation

Each stage is wrapped in `ComputeTracker.track`. The no-op implementation costs
little and returns empty metrics. `InMemoryComputeTracker` records elapsed
milliseconds even when a stage raises, because timing is stored in `finally`.
It also stores counts and arbitrary values, optionally namespaced.

The tracker measures code stages; it does not measure GPU energy, peak memory,
or semantic correctness.


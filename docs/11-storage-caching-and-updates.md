# 11. Storage, Caching, and Updates

## 11.1 Storage interfaces

`GraphStore` supports node/edge upsert, node lookup, bounded neighborhoods,
text node search, raw query, and close.

`VectorStore` supports vector upsert, bulk upsert, existing-ID lookup, search,
get, delete, close, and optional flush.

Base bulk methods loop one item at a time. Batch-capable stores override them.

## 11.2 In-memory graph store

Useful for tests and the canonical CLI.

- node upsert merges labels/properties;
- edge upsert creates missing minimal endpoints;
- replacing edge ID removes old adjacency;
- BFS is deterministic;
- node search is case-insensitive substring search across ID, labels, and every
  property value;
- optional label filter requires any overlap;
- empty search text matches the first nodes up to limit;
- raw graph query raises `NotImplementedError`.

It disappears when the process exits.

## 11.3 Neo4j adapter

Optional external persistence.

- missing driver -> actionable `ImportError`;
- node labels and edge types are interpolated only after `_safe_identifier`;
- hyphens/spaces become underscores;
- values failing identifier regex raise `ValueError`;
- data values/properties are parameters;
- edge upsert merges generic `Entity` endpoints;
- neighborhood direction builds `->`, `<-`, or undirected Cypher pattern;
- optional edge type filter checks every relationship in path;
- returned nodes/edges deduplicate by ID.

The canonical experiment builder uses `InMemoryGraphStore`, not Neo4j.

## 11.4 In-memory vector store

- first inserted vector establishes dimension;
- empty vector -> `ValueError`;
- dimension mismatch -> `ValueError`;
- optional metadata filters require exact equality for every key/value;
- cosine uses minimum vector length internally, but dimension validation should
  already make lengths equal;
- zero norms return score 0;
- sort descending.

## 11.5 NumPy exact-cosine store

Canonical normal GraphRAG uses this with a fingerprinted cache directory.

### Initial build

- deduplicate each bulk call by ID, keeping final value;
- convert to nonempty 2-D float32 matrix;
- validate one dimension;
- normalize rows;
- append new batches without repeated full matrix copies;
- store documents without Python vector lists.

### Replacement branch

If any incoming ID already exists:

- materialize a mutable matrix copy once;
- overwrite existing rows/documents;
- append genuinely new rows;
- rebuild a contiguous matrix.

### Search

- nonpositive limit/no documents -> `[]`;
- empty/non-1D query -> `[]`;
- dimension mismatch -> `ValueError`;
- zero query norm -> `[]`;
- filters -> build candidate-position array, return `[]` if empty;
- matrix-vector dot product;
- `argpartition` chooses top pool;
- deterministic final sort by score then document ID.

This is exact scan, not approximate nearest neighbor search.

### Persistent files

```text
vectors.npy
documents.jsonl
manifest.json
```

Flush occurs only when cache directory exists and store is dirty. Files are
written to temporary names and then replaced, reducing partially-written final
indexes.

### Cache load validation

All three files must exist. Then require:

- format version 1;
- vectors are 2-D;
- matrix row count equals document lines;
- matrix shape equals manifest count/dimension;
- JSON/read/types valid.

Any validation exception or mismatch returns without loading. The caller will
rebuild. Successful matrix is memory-mapped read-only and `cache_loaded=True`.

## 11.6 Qdrant adapter

Optional external vector database.

- missing client -> actionable `ImportError`;
- optional recreate deletes collection (destructive when configured);
- collection created lazily from first vector dimension;
- document string ID maps to UUID5;
- payload retains original ID/text/metadata;
- supports newer `query_points` and older `search` clients;
- metadata filters become exact `metadata.{key}` matches.

Canonical CLI does not use Qdrant.

## 11.7 Persistent embedding cache

SQLite table key:

```text
(namespace, sha256(text bytes))
```

Value is JSON vector. WAL mode supports concurrent readers/writes better.

`embed_texts`:

1. convert inputs to strings;
2. empty -> no delegate call;
3. hash all texts;
4. bulk-load unique hashes in batches of 800 SQL parameters;
5. deduplicate identical missing text by hash;
6. delegate only missing unique texts;
7. require returned vector count to match;
8. store under write lock;
9. reconstruct vectors in original order, including duplicates;
10. report hit/miss counts.

The cache does not verify vector dimension/model content beyond namespace.
Choosing an incorrect shared namespace can silently mix semantics.

## 11.8 Evaluation cache

Files live below:

```text
artifacts/cache/evaluations/{namespace}/{fingerprint}.jsonl
```

Key inside a fingerprint is:

```text
{system}:{sample.id}
```

The runner:

- refresh -> ignore cache and optionally clear file when work begins;
- find missing samples;
- execute sequentially when worker count is 1;
- otherwise use thread pool;
- append checkpoints every configured count;
- append final partial checkpoint;
- reconstruct records in original sample order;
- set `cache_hit` for records reused in this invocation.

Checkpointing means a crash loses only the current small batch, not all earlier
questions.

Cached records retain original latency; `cache_hit_rate=1` in a report does not
mean measured retrieval latency was zero.

## 11.9 Fingerprints

### Bundle fingerprint

Includes schema version, dataset name, document IDs/text hashes, sorted native
nodes/names, sorted edges/endpoints/types, and selected sample IDs/questions/
answers.

Corpus fingerprint uses the same bundle with no samples.

### Source fingerprint

Hashes Python files under adapters, compute/evaluation, GraphRAG, helpers, and
optimized GraphRAG. It does not hash tests/docs/notebooks.

### Run fingerprint

Normalizes dataclasses/collections/values to stable JSON, sorts keys, hashes.
Includes system, config, models, cache namespace, generation flag, source,
bundle, and structural artifact hash where relevant.

### Vector index fingerprint

Includes corpus hash, embedding namespace, chunk settings, and store algorithm
label.

## 11.10 Graph updates

`GraphUpdateManager` accepts documents or explicit nodes/edges.

Document update:

1. construct graph/chunks;
2. upsert graph locally and optionally persistent store;
3. record affected node/edge IDs, including edge endpoints;
4. if `embed_chunks=True`, embed/upsert vector documents;
5. rebuild or skip capsules.

Explicit graph update skips document construction/vector embedding.

### Rebuild branches

- `rebuild_mode=="skip"` -> record skip, leave capsule index stale;
- no capsule pipeline -> record skip;
- otherwise rebuild full graph, not affected subgraph only;
- no capsule index or embedding adapter -> do not refresh index;
- otherwise rebuild capsule index.

The type annotation allows only `"full"`/`"skip"`, but runtime does not
explicitly reject another string; any value other than `"skip"` acts like full.

### Current consistency limitation

`OptimizedGraphRAG.rebuild_capsules` binds trained artifacts and prepares the
path index. `GraphUpdateManager` rebuild path does not call structural
`bind_capsules` or path-search `prepare_graph`. Changed graph terms are computed
lazily during search, and the capsule index may use the encoder’s previous
trained-space state. For high-integrity updates, rebuild through the full
pipeline or extend the update manager.


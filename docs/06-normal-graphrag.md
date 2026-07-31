# 6. Normal GraphRAG

The canonical comparison system is `src.g_rag.pipeline.GraphRAG`.

## 6.1 Constructor wiring

Required collaborators:

- `GraphStore`
- `VectorStore`
- `EmbeddingAdapter`
- `LLM`

Optional values default to:

- `SimpleEntityRelationExtractor`
- `GraphRAGConfig`
- `NoopComputeTracker`

The constructor also creates a shared character chunker, context builder, and
`ProductionEvidenceRanker`.

## 6.2 Indexing: native graph and source text are separate

`index_documents` can receive ordinary documents plus `extra_graph_nodes` and
`extra_graph_edges`.

The native graph is upserted first even if there are no documents. If the
document list is empty, the method returns after native graph insertion.

This enables graph-only ablations.

### Chunk batches

Documents are chunked, then processed in batches of:

```text
max(1, int(config.index_batch_size))
```

Each chunk follows one of two branches.

#### Extract a document graph

If `extract_document_graph=True`:

1. extractor returns nodes/edges;
2. graph counts increase;
3. nodes/edges are upserted;
4. vector metadata receives every extracted node ID.

#### Use authoritative/native graph metadata

If `False`, no second noisy graph is extracted. `_native_chunk_entity_ids`
collects:

- existing metadata `entity_ids`;
- normalized `subject`, `object`, `entity`, and `title` values.

For MetaQA, the fact document metadata contains `subject` and `object`, so its
vector can later propose graph seeds while the authoritative KB graph remains
unchanged.

### Avoid re-embedding persisted vectors

A placeholder `VectorDocument` is built with `vector=[]`. The vector store is
asked for existing IDs. Existing vectors count as cached and are not sent to
the embedding model.

If every item in a batch already exists, the code continues to the next batch.
Otherwise it embeds missing texts and explicitly requires:

```text
number of returned vectors == number of missing documents
```

Mismatch raises `ValueError`. Missing documents receive vectors and are
upserted. Finally `vector_store.flush()` persists buffered stores such as
NumPy.

## 6.3 `index_dataset_bundle`

The bundle’s native nodes/edges are copied.

```text
extract_document_graph = not bool(graph_nodes and graph_edges)
```

Therefore:

- both native nodes and edges present -> treat native graph as authoritative;
- either collection absent/empty -> extract from documents.

For a node-only native dataset, the current method does not treat it as a full
native graph and may extract another graph.

`include_documents=False` indexes only native graph objects.

## 6.4 Query step 1: top-k semantics

```text
if top_k is None: use config.top_k
else: max(0, int(top_k))
```

Unlike plain NormalRAG, zero is honored.

## 6.5 Query step 2: dense candidates then evidence reranking

The query is embedded.

Candidate count:

```text
max(final limit, vector_candidate_k)
```

The vector store returns that many exact-cosine candidates. The production
ranker then computes:

```text
dense = clamp((cosine + 1) / 2, 0, 1)
lexical = |query terms intersect document terms|
          / sqrt(|query terms| * |document terms|)
entity_exact = 1 if every term of subject/object/title value is in query terms
score = 0.72*dense + 0.23*lexical + 0.05*entity_exact
```

Stopwords are removed from term sets. Ties use document ID. Only the requested
final limit remains.

## 6.6 Query step 3: seed discovery

The question is wrapped in a temporary `Chunk`. It is not indexed.

### Query seeds

The extractor identifies query entities. An extracted ID becomes a query seed
only if `graph_store.get_node(id)` returns a node.

### Vector seeds

From at most `vector_seed_k` ranked source results, the pipeline reads
metadata `entity_ids`. IDs are order-deduplicated and capped at
`max_vector_seed_entities`.

Final seeds are query seeds followed by vector seeds, again order-deduplicated.

This makes retrieval robust when the question linker misses an entity but a
semantically relevant fact chunk carries the correct entity IDs. It can also
introduce noisy seeds from imperfect source retrieval.

## 6.7 Query step 4: graph expansion

The graph store receives:

- seed IDs;
- configured `graph_depth`;
- configured `graph_limit`;
- default direction `both`;
- no edge-type filter.

No seeds or depth below one produces an empty neighborhood in the in-memory
store. Neo4j performs an equivalent variable-length path query.

## 6.8 Query step 5: graph evidence ranking

If requested limit is nonpositive or no edges exist, return the neighborhood
nodes with no edges and empty score/depth maps.

Otherwise:

1. map node IDs to node objects;
2. tokenize/canonicalize query terms;
3. compute BFS depth of reachable edges from all seeds;
4. compute vector-support weights from ranked source entity IDs;
5. score edges;
6. collapse duplicate semantic triples;
7. preserve candidates across depths.

Canonical term examples:

```text
directed/director/directors -> director
starred/actors/appear       -> actor
released/year/years         -> year
film/movies                 -> movie
```

Edge score:

```text
0.38 * relation overlap
+ 0.20 * endpoint-name overlap
+ 0.20 * touches-a-seed
+ 0.12 * support from retrieved source rank
+ 0.07 * inverse depth
+ 0.03 * stable original-order signal
```

Duplicate fact key is `(source_id, edge.type, target_id)`. The highest
score/ID representative survives.

### Depth-balanced selection

The edge budget is divided across depths 1 through `max_depth`. Buckets are
interleaved so the beginning of a truncated prompt can contain shallow and deep
evidence. Unused capacity is filled from the global ranking.

The runtime is not told the benchmark’s gold hop count.

## 6.9 Query step 6: context

The builder appends complete lines only while under `max_context_chars`.

Order:

1. `[Ranked source evidence]`
2. optional blank line
3. `[Ranked graph evidence]`

Graph lines show score, optional depth, readable source name, relation type, and
readable target name. If a node object is missing, the endpoint ID is used.

Source evidence is rendered first; an enormous source block can leave little
room for graph evidence. That ordering is a deliberate behavior to remember
when diagnosing context recall.

## 6.10 Generation

`answer()` calls `retrieve()`, creates a grounded prompt, and calls the LLM.
Returned usage contains LLM usage plus the instrumentation snapshot.

Retrieval-only evaluation calls `retrieve()` and leaves exact match/F1 empty.

## 6.11 Principal failure modes

- rule-based entity extraction misses lowercase/complex names;
- vector candidates introduce wrong seeds;
- graph node limit truncates a useful branch;
- direction-agnostic traversal increases candidates;
- relation word canonicalization is handcrafted;
- character context cap can omit late evidence;
- multiple answers may require more evidence than top-k/budgets allow.


# 4. Common Objects and Chunking

## 4.1 Why a common model is necessary

MetaQA supplies triples, 2Wiki supplies nested per-question contexts, and
MultiHop-RAG supplies a separate article corpus. Retrieval code should not
contain three unrelated field-reading paths. Adapters therefore normalize raw
data once and pipelines operate on common Python objects.

## 4.2 Document normalization

`normalize_documents` accepts:

- an existing `Document`: return it unchanged;
- a string: create `Document(id="doc:{index}", text=string)`;
- a dictionary: use `dict["id"]` or fallback ID, `dict["text"]` or empty
  string, and `dict["metadata"]` or empty dictionary.

Truthy `or` semantics matter: `id=0` becomes the fallback ID and `text=None`
becomes `""`. Metadata is copied.

## 4.3 Character chunker validation

Defaults:

```text
chunk_size = 900 characters
overlap = 120 characters
```

Constructor checks:

- `chunk_size <= 0` -> `ValueError`;
- `overlap < 0` -> `ValueError`;
- `overlap >= chunk_size` -> `ValueError`.

These checks prevent an infinite/non-progressing loop and nonsensical windows.

## 4.4 Exact chunk algorithm

For each document:

1. strip outer whitespace;
2. if empty, return no chunks;
3. set `start=0`, `chunk_index=0`;
4. propose `end=min(start+chunk_size, text length)`;
5. when not at the document end, search backward inside the window for the
   last `.`, `?`, `!`, or newline;
6. use that boundary only when it lies after the halfway point of the window;
7. strip the selected substring;
8. if nonempty, create a `Chunk`;
9. if `end` reached text end, stop;
10. otherwise next `start=max(0, end-overlap)`.

Chunk ID:

```text
{document.id}:chunk:{chunk_index}
```

The chunk copies document metadata and adds no fields by itself. Pipelines later
add `document_id`, `chunk_index`, and sometimes `entity_ids`.

## 4.5 Worked chunk example

Teaching values:

```text
chunk_size=30, overlap=5
text="Alpha meets Beta. Beta directs Gamma. Gamma wins."
```

The proposed first window ends after 30 characters. If the last punctuation in
the window is beyond character 15, the chunk ends there rather than cutting a
sentence. The next chunk starts five characters before that endpoint.

Overlap can repeat evidence in adjacent vectors. This improves boundary recall
but increases storage and can create near-duplicate retrieval results.

## 4.6 GraphNode and GraphEdge normalization

`GraphNode`:

- ID is converted to string;
- empty labels become `("Entity",)`;
- labels become a tuple;
- properties become a copied dictionary.

`GraphEdge`:

- IDs/endpoints become strings;
- missing/empty type becomes `RELATED_TO`;
- type is upper-cased;
- properties become a copied dictionary.

In-memory and local graph upsert behavior:

- new node ID -> store it;
- existing node ID -> preserve label order while removing duplicates, and merge
  properties with the incoming values winning;
- edge with missing endpoint node -> create a minimal endpoint node;
- replacing an edge ID -> remove old adjacency references before adding new
  references.

## 4.7 Graph stores versus LocalGraph

`GraphStore` is a persistence/query interface. `InMemoryGraphStore` and
`Neo4jGraphStore` implement it.

`LocalGraph` is an optimized process-local structure used by capsule
construction and path search. It stores:

```text
nodes: id -> GraphNode
edges: id -> GraphEdge
outgoing: node id -> edge IDs
incoming: node id -> edge IDs
neighbor cache: (node id, direction) -> ordered neighbor/edge tuples
```

Changing an edge invalidates cached neighbor lists for both endpoints and all
directions.

## 4.8 In-memory graph BFS

`get_neighbors`:

- depth below 1 or no seed IDs -> empty nodes/edges with recorded seed tuple;
- optional edge types are upper-cased;
- BFS starts all seeds at depth 0;
- direction can be `out`, `in`, or `both`;
- edges are inspected in sorted ID order;
- new nodes are appended in deterministic discovery order;
- traversal stops expanding at depth and stops adding when node limit is met.

The deterministic ordering is important because context can be truncated. Seed
and near nodes should not move behind deeper nodes because of hash-set order.

## 4.9 Vector objects and stores

`VectorDocument` contains ID, numeric vector, text, and metadata. Vector values
are converted to floats.

`VectorSearchResult` couples a document with a score.

Stores enforce one vector dimension. Empty vectors and dimension changes are
rejected by concrete stores where relevant. Cosine search:

1. validate query dimension;
2. filter metadata if requested;
3. compute cosine score;
4. sort descending;
5. return at most the limit.

The NumPy implementation normalizes rows once and performs a matrix-vector dot
product. Chapter 11 covers persistence and cache validation.

## 4.10 Why provenance metadata matters

A retriever must not only say “this vector scored 0.83.” It must retain where
the text came from. Common metadata:

- `document_id`
- `chunk_index`
- `source_document_id`
- `source_chunk_id`
- `entity_ids`
- dataset/source/url/title fields

This supports source rendering, graph seed discovery, evidence metrics, and
debugging. It is also why accidentally copying gold labels into retrievable
metadata is a leakage risk even when current code ignores them.


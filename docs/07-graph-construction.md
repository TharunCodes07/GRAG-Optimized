# 7. Graph Construction

This chapter concerns how non-native text becomes a `LocalGraph`. MetaQA usually
bypasses it by supplying an authoritative graph.

## 7.1 Configuration

`GraphConstructionConfig`:

| Field | Default | Meaning |
|---|---:|---|
| `chunk_size` | 900 | character chunk window |
| `chunk_overlap` | 120 | repeated characters |
| `use_native_graph` | true | prefer complete bundle graph |
| `min_extracted_edges` | 2 | sparsity threshold |
| `fallback_to_document_chain` | true | build minimal chain when sparse |
| `include_chunk_nodes` | true | add source-bearing chunk nodes |

`from_mapping` recognizes `graph_from_documents`. When true,
`use_native_graph=False`. Other values are converted to `int`/`bool`, so
callers must supply sensible types.

## 7.2 Native graph decision

`from_dataset_bundle` defines a complete native graph as:

```text
bool(bundle.graph_nodes) and bool(bundle.graph_edges)
```

If configuration allows native use and both are nonempty:

- create `LocalGraph.from_nodes_edges`;
- do not chunk documents;
- report `source="native_dataset_graph"`;
- return exact graph nodes/edges.

Otherwise construct from `bundle.documents`.

## 7.3 Simple entity extraction

The default extractor first finds:

1. bracketed strings of length 1 through 120;
2. capitalized name-like phrases of one through five words.

Common question words such as `Who`, `What`, `The`, `Does`, and `Is` are
excluded. Values are order-deduplicated case-insensitively.

Each entity becomes:

```python
GraphNode(
    id=normalized lowercase underscore ID,
    labels=("Entity",),
    properties={
        "name": original text,
        "source_document_id": chunk.document_id,
        "source_chunk_id": chunk.id,
    },
)
```

Consecutive extracted entities receive `CO_OCCURS_WITH` edges. This relation
means “appeared consecutively in the extractor output,” not a semantic fact such
as director or birthplace.

If no entities are found, extraction returns empty lists.

## 7.4 Optional LLM extraction

`LLMEntityRelationExtractor` asks the LLM for a strict JSON object containing
entities and relations.

JSON cleanup:

- strip whitespace;
- remove opening/closing Markdown code fences;
- try full `json.loads`;
- on decode failure, find the first `{` and last `}` and parse that substring;
- if no valid braces, propagate JSON decode error;
- parsed non-object -> `ValueError`.

Entity rules:

- require `id` or `name`;
- normalize ID/name;
- default labels to `("Entity",)`;
- source provenance is inserted before model-provided properties, but the
  model-provided property dictionary is expanded last and can overwrite it.

Relation rules:

- normalize source/target IDs;
- skip relation with empty source or target;
- create minimal missing endpoint nodes;
- missing relation type -> `RELATED_TO`;
- upper-case relation type.

LLM extraction is more expressive but slower, nondeterministic across model
versions, and vulnerable to malformed output.

## 7.5 Chunk nodes and provenance edges

When `include_chunk_nodes=True`, every chunk gets a `Chunk`-labeled node.

ID:

```text
chunk:{slug(chunk.id)}
```

Properties include dataset, readable name, source IDs, chunk index, and a
whitespace-normalized text preview capped at 700 characters.

For every extracted entity:

```text
Chunk -[MENTIONS]-> Entity
```

For consecutive chunks of the same document:

```text
PreviousChunk -[NEXT_CHUNK]-> CurrentChunk
```

`previous_chunk_by_document` is separate per document, so documents are not
accidentally chained together.

Chunk nodes are essential for optimized source snippets because their `text`
property gives capsules retrievable prose.

## 7.6 Sparse extraction fallback

After all chunks:

```text
if fallback_to_document_chain
and extracted graph edge count < min_extracted_edges:
    replace the graph with a document chain
```

This is replacement, not augmentation. `chunk_graphs` remain in the result for
vector indexing, but `nodes`/`edges` and report refer to the fallback graph.

Fallback graph:

```text
Document0 -[NEXT_DOCUMENT]-> Document1 -[NEXT_DOCUMENT]-> ...
```

Every source document becomes a `Document` node. Its name is metadata title or
document ID. This guarantees some connected structure, but it invents adjacency
from dataset order; it is not evidence that documents are semantically related.

For zero documents, the graph stays empty. Capsule construction considers an
empty graph fully covered and returns no capsules.

## 7.7 Slug behavior

`slug_id`:

1. stringifies truthy value or empty string;
2. trims/lower-cases;
3. replaces non-alphanumeric runs with underscores;
4. trims underscores;
5. keeps at most 80 characters;
6. if empty, uses caller fallback.

Truncation/canonicalization can collide. Graph upsert then merges nodes with the
same ID.

## 7.8 Graph construction report

Report contains source, document/chunk/node/edge counts, `fallback_used`, and
details. For extraction, details preserve pre-fallback extracted counts and
threshold. `to_dict` includes both `nodes`/`edges` and
`graph_nodes`/`graph_edges` aliases for compatibility.

## 7.9 Training/runtime consistency

Training notebooks call `construct_training_graph` or `build_training_graph`,
which use the same constructor. Runtime optimized indexing also creates a
`DocumentGraphConstructor`. If configuration/extractor changes, capsule
membership changes, the fingerprint changes, and old learned artifacts should
be disabled.


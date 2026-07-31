# 2. Whole-System Map

## 2.1 Repository layers

```text
data/
  local MetaQA text files and Hugging Face Arrow datasets

src/adapters/
  dataset loaders, embedding/LLM clients, graph stores, vector stores

src/helpers/
  shared Document/Chunk types and character chunker

src/rag/
  dense RAG, BM25 RAG, hybrid fusion

src/g_rag/
  normal GraphRAG extraction, indexing, ranking, context, answer flow

src/optimized_grag/
  local graph, graph construction, partitioning, capsules, models,
  routing, bounded path search, context, graph updates

src/evaluation/ and src/compute_eval/
  records, metrics, fingerprints, caches, timing/count instrumentation

scripts/
  canonical evaluation, projector evaluation, semantic artifact build,
  R-GCN repooling, and latency profiling

artifacts/
  learned weights, capsule embeddings, semantic targets, persistent caches

reports/
  saved metrics and reproducibility metadata
```

Adapters isolate external formats. Pipelines depend on abstract interfaces such
as `EmbeddingAdapter`, `LLM`, `GraphStore`, and `VectorStore`, so the in-memory,
NumPy, Qdrant, Neo4j, Ollama, and llama.cpp implementations can be exchanged.

## 2.2 Shared dataset contract

Every adapter returns:

```text
DatasetBundle
|- name
|- documents: list[Document]
|- eval_samples: list[EvaluationSample]
|- graph_nodes: list[GraphNode]
|- graph_edges: list[GraphEdge]
`- metadata
```

MetaQA fills every collection. 2Wiki and MultiHop-RAG fill documents and
evaluation samples but no native graph. Later graph construction decides
whether to use native nodes/edges or extract a graph from documents.

`EvaluationSample` is not corpus text. It contains the question, accepted
answers, and gold/descriptive metadata for training/evaluation.

## 2.3 Offline flow for MetaQA

```text
kb.txt
  -> 134,741 parsed triples
  -> 40,124 unique normalized graph nodes
  -> 134,741 readable fact Documents
  -> native LocalGraph
  -> hubs
  -> bounded regions
  -> anchor-centered capsules
  -> validation/repair
  -> fallback capsules for uncovered nodes
  -> 13,717 saved capsule identities in the checked-in artifact
  -> capsule supergraph + fingerprints
```

The same knowledge graph is shared by 1/2/3-hop MetaQA. Hop-specific files
contain questions, not different graphs.

## 2.4 Offline flow for 2Wiki and MultiHop-RAG

```text
Arrow rows
  -> adapter-created Documents
  -> character chunks
  -> entity/relation extraction
  -> optional Chunk nodes
  -> MENTIONS and NEXT_CHUNK edges
  -> if too sparse: document-chain fallback
  -> LocalGraph
  -> same capsule construction pipeline
```

The default extractor is rule based. It finds bracketed entities and
capitalized name-like phrases, then creates `CO_OCCURS_WITH` edges between
consecutive extracted nodes. An LLM-backed extractor exists but the canonical
evaluation builder does not instantiate it.

## 2.5 Learned artifact flow

```text
exact deterministic capsule build
  + graph edges
  -> R-GCN trains node embeddings with relation-aware messages
  -> pool node embeddings per capsule
  -> structural capsule artifact

capsule summaries/search texts
  -> nomic-embed-text
  -> semantic capsule target matrix

MetaQA train questions + gold answers + graph + capsule memberships
  -> find valid <= hop-limit gold paths
  -> label capsules containing a valid first edge
  -> mine hard negatives
  -> embed questions
  -> train residual MLP projector into semantic capsule target space
```

R-GCN and the projector do different jobs. R-GCN represents graph structure.
The projector maps text-query embeddings toward routing targets. Neither is the
answer-generating LLM.

## 2.6 Normal GraphRAG online flow

```text
question
  -> embed query
  -> exact cosine search over source chunks/facts
  -> dense candidates
  -> dense + lexical + exact-metadata reranking
  -> query entity extraction
  -> add entity IDs attached to top source chunks
  -> deduplicated seed list
  -> bounded graph neighborhood
  -> relation/entity/seed/source/depth edge ranking
  -> depth-balanced graph evidence
  -> source evidence first, graph evidence second
  -> 12,000-character context cap
  -> optional qwen3 answer
```

If there are no seeds, the in-memory graph store returns an empty neighborhood.
Source evidence can still be present.

## 2.7 Optimized GraphRAG online flow

```text
question
  -> embed query
  -> extract query entities
  -> retain extracted IDs that exist in LocalGraph

if exact seeds exist and exact routing is enabled
  -> node-to-capsule inverted index
  -> reserve one capsule per seed
  -> supergraph neighbors
  -> same-region fill
  -> stable global fill
else
  -> semantic/trained first-stage capsule scores
  -> structural/proximity reranking
  -> seed-coverage reservation

selected capsules + exact seeds
  -> direct full-local-graph bounded path walk when possible
  -> otherwise merged-capsule fallback and optional seed-neighborhood injection
  -> fair candidate budget per seed and depth
  -> select final depth-balanced paths
  -> query-rank source snippets
  -> render paths, snippets, capsule overview under character cap
  -> optional qwen3 answer
```

Exact routing bypasses the query projector because an exact graph identifier is
stronger and cheaper than scoring every capsule. The learned projector matters
when exact linking is missing/ambiguous and in standalone projection evaluation.

## 2.8 Canonical CLI orchestration

`scripts/run_grag_evaluation.py`:

1. selects a dataset registry entry;
2. applies one query-time hop ceiling to both systems;
3. rejects conflicting `--full-eval` and `--max-questions`;
4. loads the dataset bundle;
5. verifies configured corpus-answer coverage;
6. creates Ollama or llama.cpp embedding transport behind one semantic cache;
7. creates the LLM client;
8. fingerprints corpus, samples, code, configs, models, and artifacts;
9. skips pipeline/index construction when every requested record is cached;
10. otherwise precaches query embeddings, builds and indexes a pipeline;
11. runs retrieval or generation per sample with checkpoints;
12. writes JSONL, CSV, summary JSON, and run configuration.

The canonical “normal_grag” pipeline is `src.g_rag.GraphRAG`, not
`src.rag.normal.NormalRAG`. The latter is a plain dense baseline.

## 2.9 Dependencies between outputs

```text
dataset bytes
  -> bundle fingerprint
code bytes
  -> source fingerprint
capsule memberships/config
  -> capsule fingerprint
R-GCN + projector files
  -> artifact fingerprint
all run inputs
  -> run fingerprint
run fingerprint + system + sample ID
  -> evaluation cache key
```

Changing a filename is not enough to guarantee compatibility; hashes capture
content. A projector is enabled only when runtime capsule fingerprint, R-GCN
fingerprint, projector fingerprint, ID match rate, and routing-vector match
rate satisfy the runtime checks.


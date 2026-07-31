# 14. Viva Mastery

## 14.1 Two-minute explanation

This project evaluates retrieval strategies for multi-hop question answering.
Dataset adapters normalize MetaQA triples/QA text, 2Wiki nested contexts, and
MultiHop-RAG corpus/QA tables into common documents, evaluation samples, and
optional native graph objects. Normal GraphRAG embeds source chunks, reranks
dense evidence with lexical signals, derives seeds from the query and retrieved
chunk metadata, expands a bounded graph neighborhood, and ranks graph edges
across depths. The optimized system preprocesses the graph into bounded
overlapping capsules using hub detection, recursive regions, anchor-centered
BFS, repair, and complete node coverage. At query time exact linked seeds use a
node-to-capsule inverted index and direct bounded graph path search; missing
exact links use learned/semantic capsule routing. R-GCN learns structural
representations, while a separate residual projector maps query embeddings
toward semantic capsule targets. Retrieval and generation are evaluated
separately with fingerprints/caches for reproducibility.

## 14.2 Thirty-second dataset answer

MetaQA has a shared movie KB of 134,741 triples plus hop-specific QA text; the
adapter creates readable fact documents and a native typed graph. 2Wiki has
question, answer, reasoning evidence, supporting sentence pointers, and ten
candidate context pages in each row; the adapter flattens the aligned
title/sentence lists into one document. MultiHop-RAG has 609 global corpus
articles and 2,556 QA rows with evidence dictionaries. Answers/supporting
evidence are gold-only and are not passed to runtime retrieval.

## 14.3 Thirty-second capsule answer

A capsule is a bounded local subgraph around an anchor. Construction detects
hubs, splits large components into regions, scores anchors, grows limited BFS
ego graphs, adds controlled boundary overlap, repairs size/connectivity/hub
issues, adds fallback capsules for uncovered nodes, asserts 100% node coverage,
and connects overlapping capsules in a supergraph. It reduces query-time search
but budgets can omit edges, so exact seeds may walk the full local graph
directly.

## 14.4 Thirty-second model answer

`nomic-embed-text` represents text. R-GCN represents graph nodes using
relation-specific messages and DistMult training. Capsule structural vectors
are pooled from R-GCN nodes. A separate residual MLP maps 768-D query embeddings
toward 768-D semantic capsule text targets using multi-positive contrastive
loss. `qwen3:4b-instruct` only phrases an answer from retrieved context. These
four roles are distinct.

## 14.5 Likely questions

### Why graph rather than only dense RAG?

Dense retrieval ranks independent text. A graph explicitly represents typed
relations and lets the system traverse intermediate entities.

### Why capsules rather than searching the whole graph?

They prepackage bounded local structure, cap query work, and support inverted
routing. Overlap/coverage reduce partition loss.

### Why does exact routing bypass the projector?

An exact graph ID is stronger and cheaper evidence than an approximate learned
score. The saved seed-conditioned projection analysis confirms exact candidate
sets are already tiny and usually valid.

### What happens when entity linking fails?

No exact seeds means capsule candidates are scored using semantic query/capsule
vectors, entity-token overlap, source coverage, optional structural score, and
supergraph proximity. Path search then uses merged capsules/anchors.

### What happens when a dataset field is missing?

Optional descriptive fields default to `None`, `{}`, `[]`, or empty string.
Empty documents produce no chunks. Optional qtype becomes `None`. Missing
required file/split/dependency raises. Sparse extracted graph can become a
document chain. Missing/incompatible learned artifact disables trained space.

### Is the hop count leaked?

No gold hop label is passed to `retrieve`. The CLI applies one shared maximum
depth to both systems and final ranking preserves candidates across all depths.
MetaQA projection label mining uses hop metadata offline because it is training
supervision.

### Does R-GCN answer questions?

No. It learns structural node/capsule features. Retrieval gathers evidence; the
LLM optionally answers.

### Does the projector generate query text?

No. It transforms an embedding vector.

### Are capsules generated per query?

No. They are generated during indexing/rebuild. A query selects existing
capsules.

### Are Neo4j and Qdrant used in the reported experiment?

Adapters exist, but canonical CLI builds in-memory graphs and a NumPy exact
vector store for normal GraphRAG.

### What is the strongest result?

On the saved 500-question MetaQA 2-hop retrieval-only comparison, optimized
retrieval was much faster and ranked answer evidence earlier with smaller
context, while normal GraphRAG achieved higher overall context-answer recall.
The conclusion is a trade-off, not universal dominance.

### What are the major limitations?

- simple entity extraction;
- heuristic relation stemming/canonicalization;
- character rather than token chunking;
- approximate region partitioner;
- full rebuild on updates;
- exact NumPy scan;
- MetaQA answer endpoints as evidence proxy;
- bounded paths/snippets can lose recall;
- saved headline run is retrieval-only and one 500-question slice;
- 2Wiki document metadata unnecessarily carries answer;
- capsule validator has post-hub-trim edge/stat consistency limitations.

## 14.6 “What if” questions

### What if no documents are supplied to GraphRAG?

Native graph can still be inserted; no chunks/vectors are created.

### What if a document is empty?

Chunker returns no chunks. It can still become a node in document-chain fallback.

### What if embeddings return the wrong count?

Normal GraphRAG and cache adapters raise `ValueError`; plain dense NormalRAG
would silently truncate through `zip`.

### What if a graph edge references a missing node?

In-memory/local graph creates a minimal endpoint node.

### What if a capsule anchor is missing?

Builder returns `None`; caller skips it.

### What if normal capsules miss a node?

Coverage fallback tries an ego capsule around it; any remaining missing node
causes `RuntimeError`.

### What if artifact files exist but capsule build changed?

Fingerprint/match checks disable trained space and use feature/semantic
fallback.

### What if exact seeds exist but no capsule contains them?

Exact candidate method returns empty. Because coverage should guarantee every
graph node belongs to a capsule, this indicates stale/inconsistent indexing.

### What if selected capsule supergraph is disconnected?

Exact routing fills from same region, then stable global capsule order.

### What if direct path search has too many neighbors?

Hard fan-out keeps relation matches first up to `max_seed_neighbors`, then
deterministic fillers.

### What if no path seeds remain after capsule merge?

Use capsule anchors; if none, first three graph nodes.

### What if context limit is reached?

Normal context builder stops appending full lines; optimized builder stops
before an entire block that would overflow. Later sections may be absent.

### What if generation is disabled?

Retrieval records/metrics still run; EM/F1/boolean accuracy are `None`.

## 14.7 Statements to avoid

- “Optimized is more accurate.” Name the exact metric.
- “The model searches three hops because it knows this is a 3-hop question.”
- “R-GCN and the LLM are the same model.”
- “Capsules are neural capsule layers.”
- “2Wiki context contains only supporting pages.”
- “Every dataset supplies a graph.”
- “Cache-hit latency is zero.”
- “A semantic score proves a fact.”
- “The projector is always used at runtime.”
- “The saved result is full-dataset generated-answer accuracy.”

## 14.8 How to answer an unfamiliar code question

Use:

```text
input object
-> condition/fallback
-> transformation/formula
-> output object
-> invariant
-> limitation
```

Then use the branch atlas and symbol index for the exact file/line.


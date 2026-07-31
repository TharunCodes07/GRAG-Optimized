# 1. First Principles

## 1.1 The problem before the terminology

Suppose a user asks:

> Which person directed the movies starred by John Krasinski?

A model may know some movies, but the benchmark expects answers from a specific
local dataset. One text may say “John Krasinski starred in *Away We Go*” and
another fact may say “Sam Mendes directed *Away We Go*.” The answer requires
joining facts. That is **multi-hop question answering**.

The project separates two jobs:

1. **Retrieval** finds evidence likely to contain the answer and reasoning path.
2. **Generation** optionally asks a language model to phrase an answer from that
   evidence.

Retrieval can succeed while generation fails, or the reverse can appear to
happen by luck. The evaluation code therefore measures evidence, answer
presence in context, and generated-answer quality separately.

## 1.2 RAG

RAG means retrieval-augmented generation.

```text
question -> retrieve local evidence -> build context -> optional LLM answer
```

“Augmented” means the language model receives retrieved evidence in addition to
the question. The evidence is not inserted into the model’s weights. It is
placed in the prompt at request time.

Benefits:

- local or updated facts can be used without retraining the LLM;
- the retrieved context can be inspected;
- retrieval metrics can be measured independently;
- the system can say evidence is insufficient.

Limits:

- retrieval can miss the required fact;
- a context character cap can truncate it;
- the LLM can ignore or distort correct context;
- embedding similarity does not automatically perform multi-step reasoning.

## 1.3 Document, chunk, and context

A **document** is one retrievable source container made by an adapter. A long
document is split into **chunks** because embedding and retrieving one enormous
string is inefficient. A **context** is the final bounded text assembled from
ranked results and sent to the LLM.

These are different:

```text
raw dataset row
  -> adapter-created Document
  -> pipeline-created Chunk(s)
  -> retrieved/ranked evidence
  -> final context string
```

The word `context` is overloaded in 2Wiki: the raw dataset has a field called
`context`, while the pipelines also create final retrieval context. Chapter 3
always labels which one it means.

## 1.4 Lexical versus semantic retrieval

**Lexical** retrieval compares words. BM25 rewards query words that appear in a
document, especially rare words. It is excellent for names and exact phrases,
but “filmmaker” and “director” do not match unless both words occur.

**Semantic** retrieval converts text into an embedding: a fixed-length numeric
vector. Similar meanings are expected to point in similar directions. Cosine
similarity compares their angle:

```text
cosine(q, d) = dot(q, d) / (length(q) * length(d))
```

A score near 1 means aligned direction, 0 means orthogonal, and -1 means
opposite direction. This repository normally uses 768-dimensional
`nomic-embed-text` vectors in its saved MetaQA run.

An embedding is not a fact database and does not prove an answer. It is a
ranking signal.

## 1.5 Graph vocabulary

A graph contains:

- **node**: an entity or source unit, such as a movie, person, year, or chunk;
- **edge**: a typed relationship between nodes;
- **degree**: how many edges touch a node;
- **path**: a sequence of connected edges;
- **hop**: one edge traversal;
- **seed**: a starting node linked from a query or retrieved source;
- **neighborhood**: nodes/edges reached within a bounded number of hops;
- **hub**: an unusually high-degree node;
- **connected component**: a set in which every node is reachable from another.

Example:

```text
John Krasinski -[STARRED_ACTORS]-- Away We Go
Away We Go      -[DIRECTED_BY]---- Sam Mendes
```

The stored edges are directed, but several traversal algorithms treat them as
undirected so a question can start at either endpoint. Edge type is preserved
for scoring and display.

## 1.6 Normal GraphRAG

Normal GraphRAG combines source retrieval and graph expansion:

```text
question
  -> query embedding
  -> dense source candidates
  -> ranked source chunks
  -> query entities + entity IDs stored on retrieved chunks
  -> seed nodes
  -> bounded graph expansion
  -> ranked graph edges
  -> final context
```

“Normal” is the comparison system in this repository, not a universal standard.

## 1.7 Capsule GraphRAG

A **graph capsule** here is a bounded, overlapping local subgraph prepared
offline. It is not capsule neural-network terminology.

Why capsules exist:

- a full graph may contain many nodes and hubs;
- query-time traversal needs predictable memory and latency;
- related local structure can be packaged before queries arrive;
- overlap and coverage repair reduce information lost at partition boundaries.

A capsule stores membership, node/edge objects, an anchor, relation types,
source IDs, a summary, statistics, and metadata.

## 1.8 Offline, training, and online phases

Do not mix these phases in an oral explanation.

### Offline deterministic preparation

Dataset loading, graph construction, hub detection, region partitioning,
capsule construction, validation, coverage repair, capsule supergraph building,
and fingerprints.

### Offline learned preparation

R-GCN training, semantic capsule embedding generation, projection-label mining,
query-projector training, and artifact export.

### Online query execution

Question embedding, entity extraction, exact or fallback capsule routing, path
search, source-snippet ranking, context building, and optional LLM generation.

Gold answers and gold supporting evidence belong only to training/evaluation.
They do not enter online retrieval.

## 1.9 Training, validation, and test

- **Train** adjusts model parameters.
- **Validation** selects hyperparameters or the best checkpoint.
- **Test** estimates final behavior on held-out examples.

MetaQA’s 1/2/3-hop test files select different question sets. The runtime is
not told the gold hop count. The CLI applies one shared maximum traversal depth
to both compared systems.

## 1.10 What “missing data” can mean

There are several different cases:

1. a raw field is absent or `null`;
2. a string is empty;
3. a dataset split/file cannot be found;
4. an optional annotation such as question type is unavailable;
5. extraction returns no entities/edges;
6. an exact query entity does not match a graph node;
7. a trained artifact is absent or incompatible;
8. a cache entry is absent or corrupt;
9. retrieval returns no evidence;
10. the context lacks the answer.

These do not all receive the same response. Some become empty/default values,
some trigger fallbacks, and invalid benchmark/artifact states fail loudly.
Chapter 3 and the failure matrix enumerate the exact behavior.

## 1.11 Five questions to answer for any component

For viva preparation, explain each component with:

1. What problem does it solve?
2. What exact object enters?
3. What transformation is performed?
4. What exact object leaves?
5. What failure/trade-off remains?


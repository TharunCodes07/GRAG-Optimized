# Glossary

- **Ablation**: controlled experiment changing/removing one component.
- **Adapter**: code translating an external format/service into a project
  interface.
- **Adjacency**: list/map of edges touching a graph node.
- **Anchor**: node used as the center from which a capsule grows.
- **Answer recall at K**: whether any accepted answer text occurs in the first K
  retrieved evidence units.
- **Arrow**: Apache Arrow columnar storage used by Hugging Face datasets here.
- **Artifact**: saved trained weights, embeddings, metadata, or cache output.
- **Batch**: group processed in one model/storage operation.
- **Beam**: bounded set of partial paths retained for further expansion.
- **BM25**: lexical ranking formula using term frequency, rarity, and document
  length.
- **Boolean question**: accepted answer is yes/no.
- **Boundary node**: limited overlap node added around a capsule core.
- **Cache hit**: requested value/work was found in persistent storage.
- **Candidate**: item considered before final ranking/truncation.
- **Capsule**: bounded overlapping local graph used as a retrieval unit.
- **Capsule fingerprint**: SHA-256 identity of sorted capsule IDs/memberships/
  edges.
- **Capsule supergraph**: graph whose nodes are capsules and whose weighted
  links represent shared original nodes/sources.
- **Character cap**: maximum rendered context length measured in Python
  characters, not model tokens.
- **Chunk**: smaller overlapping text slice made from a document.
- **Co-occurrence edge**: heuristic edge saying extracted entities appeared
  consecutively, not a typed real-world relation.
- **Connected component**: maximal graph subset whose nodes can reach each
  other under the traversal interpretation.
- **Context**: final retrieved evidence string; also a different raw 2Wiki field.
- **Corpus**: searchable source document collection.
- **Cosine similarity**: vector-angle similarity.
- **Coverage capsule**: fallback capsule built around an otherwise uncovered
  graph node.
- **Dense retrieval**: embedding-vector retrieval.
- **Deterministic**: same input/config/order rules produce the same result.
- **Dimension**: number of numeric components in a vector.
- **DistMult**: relation-aware triple score using elementwise products.
- **Document**: project’s normalized source-text container.
- **Dropout**: training regularization that randomly zeros activations.
- **Edge**: typed connection between graph nodes.
- **Embedding**: numeric vector intended to represent text/entity meaning.
- **Endpoint**: source or target node of an edge.
- **Entity linking**: matching a query mention to an existing graph node ID.
- **Evaluation sample**: normalized question, answers, and gold metadata.
- **Evidence MRR**: reciprocal rank of the first evidence unit matching any gold
  evidence item.
- **Exact match**: normalized prediction equals a normalized accepted answer.
- **Extractor**: component creating entity nodes/relations from text.
- **Fallback**: alternative path used when preferred information/component is
  unavailable.
- **Fan-out**: number of neighbors expanded from a node.
- **Fingerprint**: content/config hash used to identify compatibility/reuse.
- **F1**: harmonic mean of token precision and recall.
- **Gold**: benchmark-provided correct answer/evidence annotation.
- **Graph**: nodes plus relationships.
- **GraphRAG**: retrieval system combining source retrieval and graph traversal.
- **Grounding**: basing an answer on supplied retrieved evidence.
- **Hard negative**: plausible but incorrect training candidate.
- **Hop**: one traversed graph edge.
- **Hub**: unusually high-degree node.
- **Hybrid retrieval**: combination of dense and lexical rankings.
- **IDF**: inverse document frequency; rewards rare query terms in BM25.
- **Index**: data structure prepared for search.
- **Inference**: running a trained model without updating its weights.
- **Invariant**: condition implementation promises/checks must hold.
- **Label propagation**: iterative region heuristic adopting common neighbor
  labels.
- **Latency**: elapsed query time.
- **Leakage**: giving training/evaluation-only information to runtime in a way
  that unfairly helps results.
- **Lexical**: based on literal token overlap.
- **LocalGraph**: process-local graph optimized for capsule/search algorithms.
- **L2 normalization**: scale vector to Euclidean length 1.
- **LLM**: large language model used here for optional extraction or answering.
- **Manifest**: metadata naming/describing exact exported artifact contents.
- **Metadata**: descriptive/provenance values stored beside text/objects.
- **MRR**: mean reciprocal rank; rewards early first correct result.
- **Multi-hop**: requires following/joining multiple facts.
- **Multi-positive loss**: objective allowing any of several valid capsules to
  satisfy one query.
- **Native graph**: graph supplied directly by a dataset rather than extracted
  from prose.
- **Neighborhood**: nodes/edges reachable from seeds under depth/limit.
- **Node**: graph entity/source unit.
- **Normalized ID**: lowercase underscore identifier derived from raw text.
- **NTM**: MetaQA paraphrased/noisy natural-language question variant stored
  beside vanilla questions.
- **Offline**: preparation/training before serving a query.
- **Online**: work performed for the current query.
- **Path**: connected sequence of nodes and edges.
- **Projector**: small learned network transforming query embeddings toward
  capsule routing targets.
- **Prompt**: text supplied to an LLM.
- **Provenance**: origin of a fact/chunk/evidence item.
- **Query vector**: embedding of the question.
- **RAG**: retrieval-augmented generation.
- **R-GCN**: relation-aware graph convolutional network.
- **Rank**: ordered position, normally 1 is best.
- **Reciprocal rank fusion**: adds `1/(constant+rank)` across result lists.
- **Region**: bounded construction partition from which capsules are built.
- **Reranking**: applying additional signals to reorder initial candidates.
- **Residual MLP**: learned correction added to a base/identity projection.
- **Retrieval-only evaluation**: evaluates evidence/context without LLM answer.
- **Routing**: selecting capsules to inspect for a query.
- **Schema**: field/object structure and types.
- **Seed**: graph node used as traversal start.
- **Semantic**: meaning-oriented rather than literal word-only.
- **Snippet**: source-text preview selected from a text-bearing graph node.
- **Source evidence**: retrieved human-readable text/provenance.
- **Span answer**: nonboolean answer represented as text phrase(s).
- **Split**: train/validation/test dataset partition.
- **Stopword**: common word removed from selected lexical comparisons.
- **Structural vector**: capsule representation based on graph structure.
- **Supervision**: labels/signals used to train a model.
- **Temperature**: contrastive-loss scale controlling logit sharpness.
- **Token**: unit produced by a tokenizer; project lexical regex tokens are not
  necessarily LLM subword tokens.
- **Top K**: first K ranked results.
- **Triple**: subject, relation, object graph fact.
- **Upsert**: insert a new record or replace/merge an existing same-ID record.
- **Vector store**: component storing/searching embedding vectors.
- **Viva**: oral examination/defense.

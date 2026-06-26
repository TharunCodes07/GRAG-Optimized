# Implementation Status

This report compares the working root codebase against the staged blueprint in
`latent-subgraph-router-blueprint/`.

Legend:

- `[x]` implemented in the root codebase.
- `[ ]` not fully implemented yet.

## Stage Checklist

- [x] Stage 0: Core contracts and fixture dataset.
  - Domain entities, ports, provider errors, versioning helpers, and fixture QA flow exist.
  - Tests cover one-hop and two-hop fixture answering.

- [x] Stage 1: MetaQA dataset adapter.
  - `kb.txt` parsing and nested `qa_<split>.txt` discovery are implemented.
  - Dataset stats and layout-check CLI support are implemented.

- [x] Stage 2: Local graph baseline.
  - `NetworkXGraphStore` supports triple upsert, snapshots, k-hop traversal, path search, and subgraph fetch.
  - The no-LLM answerer can answer from evidence triples.

- [x] Stage 3: Fine-grained subgraph registry.
  - Relation-slice, k-hop ego, Louvain/community, boundary expansion, and edge-hash dedupe are implemented.
  - Subgraph refs include metadata such as relation lists and edge hashes.

- [x] Stage 4: Gold label builder.
  - Labeling supports explicit gold triples and graph-discovered shortest paths.
  - Router training records store positive subgraph IDs and gold triples.

- [x] Stage 5: Text embeddings and classifier router.
  - Hashing, SentenceTransformers, and OpenAI-compatible embedders are registered.
  - MLP classifier training, persistence, loading, and routing evaluation are implemented.

- [x] Stage 6: Versioned artifacts and runtime cache foundations.
  - Local artifact manifests, JSON model registry, content hashes, dependency metadata, in-memory cache, Redis cache, and runtime cache decorators exist.
  - The generic `WorkflowRunner` has artifact-signature cache lookup support.
  - The concrete local CLI executor writes content-addressed artifacts, but does not yet skip whole steps across separate CLI runs by artifact signature.

- [x] Stage 7: Graph encoder and subgraph embeddings.
  - Deterministic graph encoder and PyTorch R-GCN + DistMult encoder are implemented.
  - Subgraph pooling writes graph-space subgraph embedding artifacts.
  - R-GCN model serialization/reload is covered by tests.

- [x] Stage 8: Hybrid router.
  - Classifier router, embedding projector router, entity hint router, relation hint router, vector similarity router, and weighted hybrid fusion are implemented.
  - Runtime can load classifier/projector/hybrid router artifacts by manifest path, artifact ID, or registry stage.

- [ ] Stage 9: Full product storage adapter gate.
  - Implemented subset: Neo4j, Qdrant, FAISS, in-memory vector store, Redis cache, and Docker Compose/product config are present.
  - Left: Docker-backed integration tests and full-scale validation that NetworkX/FAISS can be swapped for Neo4j/Qdrant without behavior changes.

- [ ] Stage 10: Full API and observability gate.
  - Implemented subset: FastAPI query, subgraph, health, request ID middleware, config loading, and simple Prometheus text output.
  - Left: admin workflow endpoints, structured JSON query logs, full latency/cache/provider Prometheus metric set, auth/rate limits, and full debug version fields.

- [ ] Stage 11: KQA Pro integration.
  - Left: KQA Pro adapter, KoPL/SPARQL parsing, KQA-specific label extraction, and config/test coverage.

- [ ] Stage 12: Final experiments and report.
  - Left: full benchmark runs, ablations, baseline comparisons, product-mode comparison, latency/cost tables, and failure analysis.

## Current Workflow Status

- [x] `ingest`: writes graph snapshot artifacts.
- [x] `partition`: writes subgraph registry artifacts.
- [x] `label`: writes router training records.
- [x] `encode_questions`: writes question embedding artifacts.
- [x] `train_graph_encoder`: writes graph encoder model and graph-space subgraph embeddings.
- [x] `encode_subgraphs`: writes text subgraph embeddings and ensures graph embeddings exist.
- [x] `build_vector_index`: upserts graph-space subgraph embeddings into the configured vector store.
- [x] `train_router`: trains classifier and projector, then writes a hybrid router artifact.
- [x] `evaluate`: writes classifier, projector, and hybrid routing evaluation reports.
- [x] `publish`: registers the hybrid router under the configured model-registry stage.

## Current Runtime Status

- [x] Config-driven runtime assembly.
- [x] Fixture and MetaQA datasets.
- [x] NetworkX graph runtime.
- [x] Optional Neo4j graph runtime.
- [x] In-memory and FAISS vector stores.
- [x] Optional Qdrant vector store.
- [x] Hashing, SentenceTransformers, and OpenAI-compatible embedders.
- [x] No-LLM and OpenAI Responses answerers.
- [x] Rule-based, vector, trained, classifier, projector, and hybrid router providers.
- [x] In-memory and Redis runtime cache providers.
- [x] FastAPI query flow with grounded evidence output.

## Differences From The Blueprint

- [ ] The API metrics endpoint is not the full blueprint Prometheus set.
  - Current: `graphrag_query_total`, `graphrag_query_errors_total`, `graphrag_last_query_latency_ms`.
  - Blueprint wanted router/graph/answer latency, retrieved-edge count, fallback count, router score, cache hits/misses, and provider errors.

- [ ] Admin API endpoints are not implemented.
  - Current workflow control is through `run_step` and `run_workflow` CLIs.
  - Blueprint wanted authenticated admin endpoints for ingest, partition, train, evaluate, and publish.

- [ ] Structured production logging is not implemented.
  - Current API attaches request IDs and returns debug data.
  - Blueprint wanted JSON logs with hashed question text, router model, subgraph IDs, evidence counts, latency, confidence, and fallback status.

- [ ] Product adapters are implemented but not proven by integration tests.
  - Neo4j, Qdrant, and Redis adapters exist.
  - The remaining gate is Docker-backed integration testing and full dataset validation.

- [ ] Offline artifact reuse is not complete in the concrete CLI executor.
  - Artifacts are content-addressed and manifests contain dependency/config hashes.
  - The generic workflow runner can look up cache signatures.
  - The local CLI executor currently recomputes in-process state and rewrites the same content-addressed artifacts instead of skipping whole steps from a persistent signature index.

- [ ] Default experiment configs still favor smoke-test determinism.
  - Fixture and MetaQA smoke configs use hashing/deterministic encoders by default.
  - SentenceTransformers and R-GCN are available through config, but full measured runs still need to be executed.

- [ ] Router evaluation is focused on routing metrics.
  - Current reports cover top-k routing accuracy, coverage, and retrieved-edge counts.
  - Final answer-level EM/F1/evidence precision/evidence recall and hallucination-rate tables are still future work.

- [ ] KQA Pro and final report work are not started.
  - This is expected because they are stages 11 and 12 in the blueprint.

## Automated Coverage

- [x] Fixture query flow tests.
- [x] NetworkX graph traversal/path tests.
- [x] Partitioning and label-building tests.
- [x] MetaQA parsing and nested layout tests.
- [x] Artifact store and cache decorator tests.
- [x] FAISS vector store tests.
- [x] Classifier/projector training tests.
- [x] Deterministic and R-GCN graph encoder tests.
- [x] FastAPI query, health, and metrics tests.
- [x] OpenAI-compatible embedding and Responses answerer tests.

## Recommended Next Work

- [ ] Add the full Prometheus metric set and structured JSON query logs.
- [ ] Add Docker-backed Neo4j/Qdrant/Redis integration tests.
- [ ] Add persistent step-cache lookup to the concrete local workflow executor.
- [ ] Run full MetaQA deterministic and R-GCN workflows without smoke caps.
- [ ] Add answer-level evaluation metrics and final ablation runner.
- [ ] Implement KQA Pro adapter and supervision extraction.
- [ ] Produce final report tables for accuracy, coverage, compression, latency, cache effect, and failure analysis.

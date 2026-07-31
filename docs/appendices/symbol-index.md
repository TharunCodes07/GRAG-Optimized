# Code Symbol Index

Generated from runtime Python files. This is the quick map from a name used in
the handbook to the exact implementation location.

## `logger/config.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 14 | function | `_coerce_level(level: LogLevel)` | No docstring. |
| 23 | function | `setup_logging(*, log_dir: Union[str, Path]='logs', level: LogLevel='INFO', filename: str='app.log', error_filename: str='errors.log', enable_console: bool=True, enable_file: bool=True, max_bytes: int=10000000, backup_count: int=5, ...)` | Configure the project logger once with console and rotating file output. |
| 89 | function | `get_logger(name: Optional[str]=None)` | Return a child of the global project logger, configuring defaults if needed. |

## `scripts/build_capsule_semantic_artifact.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 22 | function | `main()` | No docstring. |
| 110 | function | `parse_args()` | No docstring. |
| 126 | function | `_fingerprint(capsule_fingerprint: str, model: str, capsule_ids: list[str], search_texts: list[str])` | No docstring. |

## `scripts/build_documentation_indexes.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 14 | class | `Decision` | No docstring. |
| 25 | function | `_one_line(value: str, limit: int=240)` | No docstring. |
| 30 | function | `_source(source: str, node: ast.AST)` | No docstring. |
| 40 | function | `_target_name(node: ast.AST)` | No docstring. |
| 47 | function | `_statement_summary(statement: ast.stmt, source: str)` | No docstring. |
| 81 | function | `_block_summary(statements: list[ast.stmt], source: str)` | No docstring. |
| 90 | function | `_teaching_note(condition: str, true_action: str, false_action: str)` | No docstring. |
| 113 | class | `ScopeVisitor` | No docstring. |
| 114 | method | `ScopeVisitor.__init__(self, path: Path, source: str)` | No docstring. |
| 120 | method | `ScopeVisitor._scope_name(self)` | No docstring. |
| 123 | method | `ScopeVisitor.visit_ClassDef(self, node: ast.ClassDef)` | No docstring. |
| 128 | method | `ScopeVisitor.visit_FunctionDef(self, node: ast.FunctionDef)` | No docstring. |
| 135 | method | `ScopeVisitor.visit_If(self, node: ast.If)` | No docstring. |
| 157 | method | `ScopeVisitor.visit_IfExp(self, node: ast.IfExp)` | No docstring. |
| 175 | method | `ScopeVisitor.visit_Assert(self, node: ast.Assert)` | No docstring. |
| 194 | method | `ScopeVisitor.visit_Try(self, node: ast.Try)` | No docstring. |
| 218 | method | `ScopeVisitor.visit_Match(self, node: ast.Match)` | No docstring. |
| 240 | function | `_runtime_python_files()` | No docstring. |
| 247 | function | `_collect_decisions()` | No docstring. |
| 257 | function | `_render_branch_atlas(decisions: list[Decision])` | No docstring. |
| 302 | function | `_signature(node: ast.FunctionDef | ast.AsyncFunctionDef)` | No docstring. |
| 309 | function | `_render_symbol_index()` | No docstring. |
| 362 | function | `main()` | No docstring. |

## `scripts/evaluate_query_projection.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 34 | function | `main()` | No docstring. |
| 249 | function | `parse_args()` | No docstring. |
| 274 | function | `_best_positive_ranks(*, encoder: TrainedStructuralEncoder, query_vectors: np.ndarray, capsule_embeddings: np.ndarray, positive_indices: list[list[int]], candidate_indices: list[list[int]], batch_size: int, device_name: str)` | No docstring. |
| 321 | function | `_raw_semantic_ranks(*, query_vectors: np.ndarray, capsule_embeddings: np.ndarray, positive_indices: list[list[int]], candidate_indices: list[list[int]], batch_size: int)` | No docstring. |
| 352 | function | `_seed_candidate_indices(examples, payload, capsule_ids: list[str])` | No docstring. |
| 372 | function | `_evaluation_fingerprint(*, args, samples, manifest_path: Path, projector_dir: Path, target_path: Path | None)` | No docstring. |
| 397 | function | `_read_json(path: Path)` | No docstring. |

## `scripts/profile_optimized_latency.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 25 | function | `main()` | No docstring. |
| 113 | function | `parse_args()` | No docstring. |
| 131 | function | `_summary(values: list[float])` | No docstring. |
| 141 | function | `_percentile(values: list[float], fraction: float)` | No docstring. |

## `scripts/profile_retrieval_latency.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 33 | function | `main()` | No docstring. |
| 165 | function | `parse_args()` | No docstring. |
| 202 | function | `_summary(values: list[float])` | No docstring. |
| 212 | function | `_percentile(values: list[float], fraction: float)` | No docstring. |
| 218 | function | `_jsonable(value)` | No docstring. |

## `scripts/repool_rgcn_artifact.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 27 | function | `main()` | No docstring. |

## `scripts/run_grag_evaluation.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 42 | function | `_metaqa_dataset(hop: int)` | No docstring. |
| 167 | function | `main()` | No docstring. |
| 410 | function | `parse_args()` | No docstring. |
| 499 | function | `_build_pipeline(*, system, dataset, config, embedding_adapter, llm, vector_index_cache=None)` | No docstring. |
| 540 | function | `_retrieval_configs(dataset: dict, max_hops: int)` | Apply one query-time hop ceiling to both comparison systems. |
| 558 | function | `_index_pipeline(pipeline, bundle, dataset)` | No docstring. |
| 573 | function | `_has_structural_artifact(artifact_dir: Path)` | No docstring. |
| 586 | function | `_read_json_object(path: Path)` | No docstring. |
| 594 | function | `_validate_corpus_coverage(bundle, samples, minimum)` | No docstring. |
| 619 | function | `_source_fingerprint()` | No docstring. |
| 636 | function | `_structural_artifact_fingerprint(structural_artifact_name: str, projector_artifact_name: str | None=None)` | No docstring. |
| 670 | function | `_precache_query_embeddings(embedding_adapter: CachingEmbeddingAdapter, samples, *, batch_size: int=256)` | Batch query embedding work before per-question retrieval. |
| 686 | function | `_jsonable_report(report)` | No docstring. |
| 695 | function | `_dataset_config_json(dataset)` | No docstring. |

## `src/adapters/datasets/base.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 12 | class | `EvaluationSample` | No docstring. |
| 18 | method | `EvaluationSample.__post_init__(self)` | No docstring. |
| 26 | class | `DatasetBundle` | No docstring. |
| 34 | method | `DatasetBundle.seed_graph_store(self, graph_store: GraphStore)` | No docstring. |
| 41 | class | `DatasetAdapter` | No docstring. |
| 43 | method | `DatasetAdapter.load(self, *, limit_documents: Optional[int]=None, limit_eval_samples: Optional[int]=None)` | No docstring. |

## `src/adapters/datasets/hf_disk.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 7 | function | `load_dataset_split(path: str | Path, split: str)` | No docstring. |

## `src/adapters/datasets/metaqa.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 16 | class | `MetaQADatasetConfig` | No docstring. |
| 23 | class | `MetaQADatasetAdapter` | Adapter for MetaQA text QA and movie knowledge-base triples. |
| 26 | method | `MetaQADatasetAdapter.__init__(self, config: MetaQADatasetConfig | None=None)` | No docstring. |
| 30 | method | `MetaQADatasetAdapter.load(self, *, limit_documents: Optional[int]=None, limit_eval_samples: Optional[int]=None)` | No docstring. |
| 139 | function | `_resolve_metaqa_kb_root(root: Path)` | No docstring. |
| 149 | function | `_find_metaqa_file(root: Path, *parts: str)` | No docstring. |
| 164 | function | `_read_kb(path: Path, limit: Optional[int])` | No docstring. |
| 174 | function | `_read_limited_lines(path: Path, limit: Optional[int])` | No docstring. |
| 188 | function | `_read_optional_lines(path: Path)` | No docstring. |
| 194 | function | `_entity_id(value: str)` | No docstring. |
| 198 | function | `_relation_id(value: str)` | No docstring. |

## `src/adapters/datasets/multihop_rag.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 15 | class | `MultiHopRAGDatasetConfig` | No docstring. |
| 20 | class | `MultiHopRAGDatasetAdapter` | Adapter for yixuantt/MultiHopRAG saved with load_from_disk. |
| 23 | method | `MultiHopRAGDatasetAdapter.__init__(self, config: MultiHopRAGDatasetConfig | None=None)` | No docstring. |
| 27 | method | `MultiHopRAGDatasetAdapter.load(self, *, limit_documents: Optional[int]=None, limit_eval_samples: Optional[int]=None)` | No docstring. |
| 83 | function | `_limited(dataset, limit: Optional[int])` | No docstring. |
| 89 | function | `_join_present(*parts: object)` | No docstring. |

## `src/adapters/datasets/paths.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 6 | function | `resolve_dataset_root(path: str | Path)` | Resolve repo-relative dataset paths when notebooks run from subfolders. |
| 20 | function | `_find_project_root(start: Path)` | No docstring. |

## `src/adapters/datasets/registry.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 11 | function | `get_dataset_adapter(name: str, **kwargs: Any)` | No docstring. |

## `src/adapters/datasets/wiki_multihop_qa.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 15 | class | `WikiMultiHopQAConfig` | No docstring. |
| 20 | class | `WikiMultiHopQAAdapter` | Adapter for the local 2WikiMultiHopQA dataset. |
| 23 | method | `WikiMultiHopQAAdapter.__init__(self, config: WikiMultiHopQAConfig | None=None)` | No docstring. |
| 27 | method | `WikiMultiHopQAAdapter.load(self, *, limit_documents: Optional[int]=None, limit_eval_samples: Optional[int]=None)` | No docstring. |
| 81 | function | `_limited(dataset, limit: Optional[int])` | No docstring. |
| 87 | function | `_context_to_text(context: dict)` | No docstring. |

## `src/adapters/embedding/adapter.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 9 | class | `EmbeddingResult` | No docstring. |
| 16 | class | `EmbeddingAdapter` | Common interface for embedding providers. |
| 20 | method | `EmbeddingAdapter.embed_texts(self, texts: Sequence[str])` | No docstring. |
| 23 | method | `EmbeddingAdapter.embed_text(self, text: str)` | No docstring. |

## `src/adapters/embedding/cache.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 13 | function | `local_embedding_cache_namespace(model_name: str)` | Identify local embedding semantics independently of API transport. |
| 18 | class | `CachingEmbeddingAdapter` | Persistent content-addressed cache around any embedding adapter. |
| 21 | method | `CachingEmbeddingAdapter.__init__(self, adapter: EmbeddingAdapter, *, cache_path: str | Path='artifacts/cache/embeddings.sqlite3', namespace: str, model_name: str | None=None)` | No docstring. |
| 36 | method | `CachingEmbeddingAdapter.embed_texts(self, texts: Sequence[str])` | No docstring. |
| 85 | method | `CachingEmbeddingAdapter._initialize(self)` | No docstring. |
| 100 | method | `CachingEmbeddingAdapter._load_vectors(self, keys: set[str])` | No docstring. |
| 118 | method | `CachingEmbeddingAdapter._store_vectors(self, vectors: dict[str, list[float]])` | No docstring. |
| 133 | function | `_text_key(text: str)` | No docstring. |

## `src/adapters/embedding/llama_cpp.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 15 | class | `LlamaCppEmbeddingConfig` | No docstring. |
| 23 | class | `LlamaCppEmbeddingAdapter` | Batched OpenAI-compatible adapter for a local llama.cpp server. |
| 26 | method | `LlamaCppEmbeddingAdapter.__init__(self, config: LlamaCppEmbeddingConfig | None=None)` | No docstring. |
| 29 | method | `LlamaCppEmbeddingAdapter.embed_texts(self, texts: Sequence[str])` | No docstring. |
| 60 | method | `LlamaCppEmbeddingAdapter._embed_batch(self, batch: Sequence[str])` | No docstring. |
| 81 | method | `LlamaCppEmbeddingAdapter._post(self, path: str, payload: dict[str, Any])` | No docstring. |

## `src/adapters/embedding/ollama.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 16 | class | `OllamaEmbeddingConfig` | No docstring. |
| 26 | class | `OllamaEmbeddingAdapter` | Ollama embedding adapter using the current /api/embed endpoint. |
| 29 | method | `OllamaEmbeddingAdapter.__init__(self, config: OllamaEmbeddingConfig)` | No docstring. |
| 33 | method | `OllamaEmbeddingAdapter.embed_texts(self, texts: Sequence[str])` | No docstring. |
| 60 | method | `OllamaEmbeddingAdapter._embedding_payload(self, texts: Sequence[str])` | No docstring. |
| 73 | method | `OllamaEmbeddingAdapter._batches(self, texts: Sequence[str])` | No docstring. |
| 83 | method | `OllamaEmbeddingAdapter._post_json(self, path: str, payload: dict[str, Any])` | No docstring. |
| 107 | function | `_vectors_from_ollama(raw: dict[str, Any])` | No docstring. |
| 115 | function | `_usage_from_ollama(raw: dict[str, Any])` | No docstring. |
| 120 | function | `_merge_raw_responses(responses: Sequence[dict[str, Any]], fallback_model: str)` | No docstring. |
| 132 | function | `_merge_usage(responses: Sequence[dict[str, Any]])` | No docstring. |

## `src/adapters/llm/adapter.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 11 | class | `ChatMessage` | No docstring. |
| 16 | method | `ChatMessage.as_dict(self)` | No docstring. |
| 24 | class | `LLMResponse` | No docstring. |
| 31 | class | `LLM` | Common interface for text-generation providers. |
| 35 | method | `LLM.generate(self, prompt: str, *, system_prompt: Optional[str]=None, **kwargs: Any)` | No docstring. |
| 44 | method | `LLM.chat(self, messages: Sequence[ChatMessage], **kwargs: Any)` | No docstring. |

## `src/adapters/llm/ollama.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 14 | class | `OllamaLLMConfig` | No docstring. |
| 24 | class | `OllamaLLM` | Ollama text-generation adapter using the local HTTP API. |
| 27 | method | `OllamaLLM.__init__(self, config: OllamaLLMConfig)` | No docstring. |
| 31 | method | `OllamaLLM.generate(self, prompt: str, *, system_prompt: Optional[str]=None, **kwargs: Any)` | No docstring. |
| 57 | method | `OllamaLLM.chat(self, messages: Sequence[ChatMessage], **kwargs: Any)` | No docstring. |
| 80 | method | `OllamaLLM._options(self, overrides: dict[str, Any])` | No docstring. |
| 90 | method | `OllamaLLM._post_json(self, path: str, payload: dict[str, Any])` | No docstring. |
| 106 | function | `_usage_from_ollama(raw: dict[str, Any])` | No docstring. |

## `src/adapters/storage/graph_store/base.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 11 | class | `GraphNode` | No docstring. |
| 16 | method | `GraphNode.__post_init__(self)` | No docstring. |
| 23 | class | `GraphEdge` | No docstring. |
| 30 | method | `GraphEdge.__post_init__(self)` | No docstring. |
| 39 | class | `GraphNeighborhood` | No docstring. |
| 45 | class | `GraphStore` | Minimal graph persistence API used by GraphRAG. |
| 49 | method | `GraphStore.upsert_node(self, node: GraphNode)` | No docstring. |
| 52 | method | `GraphStore.upsert_nodes(self, nodes: Iterable[GraphNode])` | No docstring. |
| 57 | method | `GraphStore.upsert_edge(self, edge: GraphEdge)` | No docstring. |
| 60 | method | `GraphStore.upsert_edges(self, edges: Iterable[GraphEdge])` | No docstring. |
| 65 | method | `GraphStore.get_node(self, node_id: str)` | No docstring. |
| 69 | method | `GraphStore.get_neighbors(self, node_ids: Sequence[str], *, depth: int=1, edge_types: Optional[set[str]]=None, direction: Direction='both', limit: int=100)` | No docstring. |
| 81 | method | `GraphStore.search_nodes(self, text: str, *, labels: Optional[set[str]]=None, limit: int=20)` | No docstring. |
| 91 | method | `GraphStore.run_query(self, query: str, parameters: Optional[Mapping[str, Any]]=None)` | No docstring. |
| 98 | method | `GraphStore.close(self)` | No docstring. |

## `src/adapters/storage/graph_store/in_memory.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 16 | class | `InMemoryGraphStore` | Process-local graph store for tests and small experiments. |
| 19 | method | `InMemoryGraphStore.__init__(self)` | No docstring. |
| 26 | method | `InMemoryGraphStore.upsert_node(self, node: GraphNode)` | No docstring. |
| 36 | method | `InMemoryGraphStore.upsert_edge(self, edge: GraphEdge)` | No docstring. |
| 51 | method | `InMemoryGraphStore.get_node(self, node_id: str)` | No docstring. |
| 54 | method | `InMemoryGraphStore.get_neighbors(self, node_ids: Sequence[str], *, depth: int=1, edge_types: Optional[set[str]]=None, direction: Direction='both', limit: int=100)` | No docstring. |
| 106 | method | `InMemoryGraphStore.search_nodes(self, text: str, *, labels: Optional[set[str]]=None, limit: int=20)` | No docstring. |
| 135 | method | `InMemoryGraphStore.run_query(self, query: str, parameters: Optional[Mapping[str, Any]]=None)` | No docstring. |
| 145 | method | `InMemoryGraphStore.clear(self)` | No docstring. |
| 151 | method | `InMemoryGraphStore._edge_ids_for_direction(self, node_id: str, direction: Direction)` | No docstring. |

## `src/adapters/storage/graph_store/neo4j.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 20 | class | `Neo4jConfig` | No docstring. |
| 27 | class | `Neo4jGraphStore` | Neo4j-backed graph store using the official Python driver. |
| 30 | method | `Neo4jGraphStore.__init__(self, config: Neo4jConfig)` | No docstring. |
| 45 | method | `Neo4jGraphStore.upsert_node(self, node: GraphNode)` | No docstring. |
| 50 | method | `Neo4jGraphStore.upsert_edge(self, edge: GraphEdge)` | No docstring. |
| 66 | method | `Neo4jGraphStore.get_node(self, node_id: str)` | No docstring. |
| 72 | method | `Neo4jGraphStore.get_neighbors(self, node_ids: Sequence[str], *, depth: int=1, edge_types: Optional[set[str]]=None, direction: Direction='both', limit: int=100)` | No docstring. |
| 119 | method | `Neo4jGraphStore.search_nodes(self, text: str, *, labels: Optional[set[str]]=None, limit: int=20)` | No docstring. |
| 140 | method | `Neo4jGraphStore.run_query(self, query: str, parameters: Optional[Mapping[str, Any]]=None)` | No docstring. |
| 147 | method | `Neo4jGraphStore.close(self)` | No docstring. |
| 150 | method | `Neo4jGraphStore._execute(self, query: str, **parameters: Any)` | No docstring. |
| 159 | function | `_safe_identifier(value: str)` | No docstring. |
| 166 | function | `_relationship_pattern(direction: Direction, depth: int)` | No docstring. |
| 174 | function | `_node_from_neo4j(raw_node: Any)` | No docstring. |
| 184 | function | `_edge_from_neo4j(raw_edge: Any)` | No docstring. |

## `src/adapters/storage/vector_store/base.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 9 | class | `VectorDocument` | No docstring. |
| 15 | method | `VectorDocument.__post_init__(self)` | No docstring. |
| 22 | class | `VectorSearchResult` | No docstring. |
| 27 | class | `VectorStore` | No docstring. |
| 29 | method | `VectorStore.upsert(self, document: VectorDocument)` | No docstring. |
| 32 | method | `VectorStore.upsert_many(self, documents: Iterable[VectorDocument])` | No docstring. |
| 36 | method | `VectorStore.existing_ids(self, document_ids: Iterable[str])` | Return IDs already present in the store. |
| 51 | method | `VectorStore.search(self, query_vector: list[float], *, limit: int=5, filters: Optional[dict[str, Any]]=None)` | No docstring. |
| 61 | method | `VectorStore.get(self, document_id: str)` | No docstring. |
| 65 | method | `VectorStore.delete(self, document_id: str)` | No docstring. |
| 68 | method | `VectorStore.close(self)` | No docstring. |
| 71 | method | `VectorStore.flush(self)` | Persist buffered writes when the adapter supports it. |

## `src/adapters/storage/vector_store/in_memory.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 14 | class | `InMemoryVectorStore` | Simple cosine-similarity vector store for local development. |
| 17 | method | `InMemoryVectorStore.__init__(self)` | No docstring. |
| 22 | method | `InMemoryVectorStore.upsert(self, document: VectorDocument)` | No docstring. |
| 26 | method | `InMemoryVectorStore.search(self, query_vector: list[float], *, limit: int=5, filters: Optional[dict[str, Any]]=None)` | No docstring. |
| 45 | method | `InMemoryVectorStore.get(self, document_id: str)` | No docstring. |
| 48 | method | `InMemoryVectorStore.delete(self, document_id: str)` | No docstring. |
| 51 | method | `InMemoryVectorStore.clear(self)` | No docstring. |
| 55 | method | `InMemoryVectorStore._validate_dimension(self, vector: list[float])` | No docstring. |
| 67 | function | `_matches_filters(metadata: dict[str, Any], filters: dict[str, Any])` | No docstring. |
| 71 | function | `_cosine_similarity(left: list[float], right: list[float])` | No docstring. |

## `src/adapters/storage/vector_store/numpy_store.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 19 | class | `NumpyVectorStore` | Vectorized exact-cosine store with an optional persistent local index. |
| 28 | method | `NumpyVectorStore.__init__(self, *, cache_directory: str | Path | None=None)` | No docstring. |
| 40 | method | `NumpyVectorStore.upsert(self, document: VectorDocument)` | No docstring. |
| 43 | method | `NumpyVectorStore.upsert_many(self, documents: Iterable[VectorDocument])` | No docstring. |
| 95 | method | `NumpyVectorStore.existing_ids(self, document_ids: Iterable[str])` | No docstring. |
| 102 | method | `NumpyVectorStore.search(self, query_vector: list[float], *, limit: int=5, filters: Optional[dict[str, Any]]=None)` | No docstring. |
| 153 | method | `NumpyVectorStore.get(self, document_id: str)` | No docstring. |
| 166 | method | `NumpyVectorStore.delete(self, document_id: str)` | No docstring. |
| 181 | method | `NumpyVectorStore.clear(self)` | No docstring. |
| 190 | method | `NumpyVectorStore.flush(self)` | No docstring. |
| 237 | method | `NumpyVectorStore.document_count(self)` | No docstring. |
| 241 | method | `NumpyVectorStore.dimension(self)` | No docstring. |
| 244 | method | `NumpyVectorStore._materialize(self, *, copy: bool=False)` | No docstring. |
| 259 | method | `NumpyVectorStore._validate_dimension(self, dimension: int)` | No docstring. |
| 270 | method | `NumpyVectorStore._load_cache(self)` | No docstring. |
| 316 | function | `_without_vector(document: VectorDocument)` | No docstring. |
| 325 | function | `_normalize_rows(matrix: np.ndarray)` | No docstring. |
| 331 | function | `_top_positions(scores: np.ndarray, limit: int)` | No docstring. |
| 341 | function | `_matches_filters(metadata: dict[str, Any], filters: dict[str, Any])` | No docstring. |

## `src/adapters/storage/vector_store/qdrant.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 16 | class | `QdrantConfig` | No docstring. |
| 25 | class | `QdrantVectorStore` | Qdrant-backed vector store using qdrant-client. |
| 28 | method | `QdrantVectorStore.__init__(self, config: QdrantConfig)` | No docstring. |
| 46 | method | `QdrantVectorStore.upsert(self, document: VectorDocument)` | No docstring. |
| 62 | method | `QdrantVectorStore.search(self, query_vector: list[float], *, limit: int=5, filters: Optional[dict[str, Any]]=None)` | No docstring. |
| 91 | method | `QdrantVectorStore.get(self, document_id: str)` | No docstring. |
| 111 | method | `QdrantVectorStore.delete(self, document_id: str)` | No docstring. |
| 117 | method | `QdrantVectorStore.close(self)` | No docstring. |
| 122 | method | `QdrantVectorStore._ensure_collection(self, vector_size: int)` | No docstring. |
| 137 | function | `_qdrant_id(document_id: str)` | No docstring. |
| 141 | function | `_build_filter(models: Any, filters: Optional[dict[str, Any]])` | No docstring. |
| 155 | function | `_result_from_qdrant_point(point: Any)` | No docstring. |

## `src/compute_eval/base.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 7 | class | `ComputeTracker` | No docstring. |
| 8 | method | `ComputeTracker.track(self, stage: str, metadata: dict[str, Any] | None=None)` | No docstring. |
| 15 | method | `ComputeTracker.add_count(self, name: str, value: int=1)` | No docstring. |
| 18 | method | `ComputeTracker.set_value(self, name: str, value: Any)` | No docstring. |
| 21 | method | `ComputeTracker.snapshot(self)` | No docstring. |

## `src/compute_eval/in_memory.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 12 | class | `InMemoryComputeTracker` | Collect timing and count data for comparing RAG variants. |
| 15 | method | `InMemoryComputeTracker.__init__(self, *, log_stages: bool=True, namespace: str='')` | No docstring. |
| 24 | method | `InMemoryComputeTracker.track(self, stage: str, metadata: dict[str, Any] | None=None)` | No docstring. |
| 49 | method | `InMemoryComputeTracker.add_count(self, name: str, value: int=1)` | No docstring. |
| 53 | method | `InMemoryComputeTracker.set_value(self, name: str, value: Any)` | No docstring. |
| 57 | method | `InMemoryComputeTracker.snapshot(self)` | No docstring. |

## `src/compute_eval/metrics.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 8 | class | `OperationMetric` | No docstring. |

## `src/compute_eval/noop.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 7 | class | `NoopComputeTracker` | No docstring. |
| 9 | method | `NoopComputeTracker.track(self, stage: str, metadata: dict[str, Any] | None=None)` | No docstring. |
| 16 | method | `NoopComputeTracker.add_count(self, name: str, value: int=1)` | No docstring. |
| 19 | method | `NoopComputeTracker.set_value(self, name: str, value: Any)` | No docstring. |
| 22 | method | `NoopComputeTracker.snapshot(self)` | No docstring. |

## `src/evaluation/cache.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 10 | class | `EvaluationCache` | Atomic JSONL cache for expensive retrieval and generation records. |
| 13 | method | `EvaluationCache.__init__(self, *, root: str | Path='artifacts/cache/evaluations')` | No docstring. |
| 20 | method | `EvaluationCache.load(self, namespace: str, fingerprint: str)` | No docstring. |
| 42 | method | `EvaluationCache.save(self, namespace: str, fingerprint: str, records: dict[str, RetrievalRecord])` | No docstring. |
| 68 | method | `EvaluationCache.append(self, namespace: str, fingerprint: str, records: dict[str, RetrievalRecord])` | Append a checkpoint batch; `load` keeps the last value per key. |
| 93 | method | `EvaluationCache.path(self, namespace: str, fingerprint: str)` | No docstring. |

## `src/evaluation/core.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 19 | class | `EvidenceUnit` | No docstring. |
| 26 | method | `EvidenceUnit.to_dict(self)` | No docstring. |
| 30 | method | `EvidenceUnit.from_dict(cls, value: dict[str, Any])` | No docstring. |
| 41 | class | `RetrievalRecord` | No docstring. |
| 53 | method | `RetrievalRecord.to_dict(self)` | No docstring. |
| 68 | method | `RetrievalRecord.from_dict(cls, value: dict[str, Any])` | No docstring. |
| 86 | class | `GoldEvidenceItem` | No docstring. |
| 91 | function | `normalize_text(value: object)` | No docstring. |
| 95 | function | `answer_kind(answers: Sequence[str])` | No docstring. |
| 104 | function | `exact_match(prediction: str, answers: Sequence[str])` | No docstring. |
| 111 | function | `token_f1(prediction: str, answers: Sequence[str])` | No docstring. |
| 131 | function | `boolean_accuracy(prediction: str, answers: Sequence[str])` | No docstring. |
| 141 | function | `context_answer_recall(context: str, answers: Sequence[str])` | No docstring. |
| 148 | function | `gold_evidence_items(sample: EvaluationSample)` | No docstring. |
| 195 | function | `evaluate_record(sample: EvaluationSample, record: RetrievalRecord, *, recall_k: Sequence[int]=DEFAULT_RECALL_K)` | No docstring. |
| 252 | function | `summarize_metrics(rows: Sequence[dict[str, Any]])` | No docstring. |
| 286 | function | `fingerprint_bundle(bundle: DatasetBundle, samples: Sequence[EvaluationSample])` | No docstring. |
| 315 | function | `fingerprint_run(payload: Any)` | No docstring. |
| 326 | function | `_extract_boolean(value: str)` | No docstring. |
| 334 | function | `_evidence_recall(gold_items: Sequence[GoldEvidenceItem], units: Sequence[EvidenceUnit])` | No docstring. |
| 344 | function | `_evidence_mrr(gold_items: Sequence[GoldEvidenceItem], units: Sequence[EvidenceUnit])` | No docstring. |
| 356 | function | `_unit_matches(item: GoldEvidenceItem, unit: EvidenceUnit)` | No docstring. |
| 378 | function | `_answer_recall_at_k(answers: Sequence[str], units: Sequence[EvidenceUnit])` | No docstring. |
| 388 | function | `_identifier_recall(gold: Sequence[str], retrieved: Sequence[str])` | No docstring. |
| 395 | function | `_identifier_mrr(gold: Sequence[str], retrieved: Sequence[str])` | No docstring. |
| 405 | function | `_normalize_identifier(value: object)` | No docstring. |
| 409 | function | `_mean(values: Iterable[Any])` | No docstring. |
| 414 | function | `_percentile(values: Iterable[Any], fraction: float)` | No docstring. |
| 422 | function | `_jsonable(value: Any)` | No docstring. |

## `src/evaluation/runner.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 20 | class | `CachedEvaluationRunner` | No docstring. |
| 21 | method | `CachedEvaluationRunner.__init__(self, *, cache: EvaluationCache | None=None, max_workers: int=1, checkpoint_interval: int=25)` | No docstring. |
| 32 | method | `CachedEvaluationRunner.needs_execution(self, *, namespace: str, fingerprint: str, system: str, samples: Sequence[EvaluationSample], refresh: bool=False)` | No docstring. |
| 46 | method | `CachedEvaluationRunner.run(self, *, namespace: str, fingerprint: str, system: str, samples: Sequence[EvaluationSample], execute: Callable[[EvaluationSample], Any], refresh: bool=False)` | No docstring. |
| 101 | method | `CachedEvaluationRunner._execute_one(system: str, sample: EvaluationSample, execute: Callable[[EvaluationSample], Any])` | No docstring. |
| 117 | function | `retrieval_record_from_output(*, system: str, sample: EvaluationSample, output: Any, latency_seconds: float)` | No docstring. |
| 240 | function | `write_evaluation_report(output_dir: str | Path, *, records: Sequence[RetrievalRecord], rows: Sequence[dict[str, Any]], run_config: dict[str, Any])` | No docstring. |
| 281 | function | `_cache_key(system: str, sample: EvaluationSample)` | No docstring. |
| 285 | function | `_write_csv(path: Path, rows: Sequence[dict[str, Any]])` | No docstring. |

## `src/g_rag/context.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 7 | class | `ContextBuilder` | No docstring. |
| 8 | method | `ContextBuilder.__init__(self, *, max_chars: int=12000)` | No docstring. |
| 11 | method | `ContextBuilder.build(self, *, vector_results: list[VectorSearchResult], graph_neighborhood: GraphNeighborhood, graph_edge_scores: dict[str, float] | None=None, graph_edge_depths: dict[str, int] | None=None)` | No docstring. |

## `src/g_rag/extractors.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 24 | class | `GraphTriple` | No docstring. |
| 32 | class | `ExtractionResult` | No docstring. |
| 37 | class | `EntityRelationExtractor` | No docstring. |
| 39 | method | `EntityRelationExtractor.extract(self, chunk: Chunk)` | No docstring. |
| 43 | class | `SimpleEntityRelationExtractor` | Dependency-free extractor for initial experiments and smoke tests. |
| 46 | method | `SimpleEntityRelationExtractor.extract(self, chunk: Chunk)` | No docstring. |
| 93 | class | `LLMEntityRelationExtractor` | LLM-backed extractor for stronger graph construction. |
| 96 | method | `LLMEntityRelationExtractor.__init__(self, llm: LLM)` | No docstring. |
| 100 | method | `LLMEntityRelationExtractor.extract(self, chunk: Chunk)` | No docstring. |
| 158 | function | `_ordered_unique(values: list[str] | Any)` | No docstring. |
| 170 | function | `_entity_id(value: str)` | No docstring. |
| 175 | function | `_load_json_object(text: str)` | No docstring. |

## `src/g_rag/pipeline.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 28 | class | `GraphRAG` | No docstring. |
| 29 | method | `GraphRAG.__init__(self, *, graph_store: GraphStore, vector_store: VectorStore, embedding_adapter: EmbeddingAdapter, llm: LLM, extractor: Optional[EntityRelationExtractor]=None, config: Optional[GraphRAGConfig]=None, instrumentation: Op...)` | No docstring. |
| 55 | method | `GraphRAG.index_documents(self, documents: Iterable[Document | dict[str, Any] | str], *, extra_graph_nodes: Optional[list[GraphNode]]=None, extra_graph_edges: Optional[list[GraphEdge]]=None, extract_document_graph: bool=True)` | No docstring. |
| 169 | method | `GraphRAG.index_dataset_bundle(self, bundle: Any, *, include_documents: bool=True)` | Index source evidence and use a supplied native graph as authoritative. |
| 191 | method | `GraphRAG.retrieve(self, question: str, *, top_k: Optional[int]=None)` | No docstring. |
| 294 | method | `GraphRAG.answer(self, question: str, *, top_k: Optional[int]=None)` | No docstring. |
| 314 | function | `_ordered_unique(values: Iterable[str])` | No docstring. |
| 325 | function | `_native_chunk_entity_ids(chunk: Chunk)` | No docstring. |
| 336 | function | `_entity_id(value: str)` | No docstring. |

## `src/g_rag/ranking.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 62 | class | `RankedGraphEvidence` | No docstring. |
| 68 | class | `ProductionEvidenceRanker` | Fuse dense, lexical, entity, relation, and graph-depth evidence. |
| 71 | method | `ProductionEvidenceRanker.rank_vectors(self, *, query: str, results: list[VectorSearchResult], limit: int)` | No docstring. |
| 98 | method | `ProductionEvidenceRanker.rank_graph(self, *, query: str, neighborhood: GraphNeighborhood, seed_node_ids: list[str], vector_results: list[VectorSearchResult], max_depth: int, limit: int)` | No docstring. |
| 194 | function | `_select_depth_balanced(ranked: list[tuple[GraphEdge, float, int]], *, limit: int, max_depth: int)` | No docstring. |
| 239 | function | `_edge_depths(edges: list[GraphEdge], seed_ids: set[str], *, max_depth: int)` | No docstring. |
| 268 | function | `_vector_entity_support(results: list[VectorSearchResult])` | No docstring. |
| 280 | function | `_node_name(node: GraphNode)` | No docstring. |
| 284 | function | `_terms(value: str)` | No docstring. |
| 292 | function | `_canonical_terms(value: str)` | No docstring. |
| 296 | function | `_cosine_overlap(left: set[str], right: set[str])` | No docstring. |

## `src/g_rag/types.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 12 | class | `GraphRAGConfig` | No docstring. |
| 31 | class | `IndexingReport` | No docstring. |
| 42 | class | `RetrievedContext` | No docstring. |
| 52 | class | `GraphRAGAnswer` | No docstring. |

## `src/helpers/chunking.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 8 | class | `TextChunker` | Reusable text chunker for RAG, GraphRAG, and later uploaded files. |
| 11 | method | `TextChunker.__init__(self, *, chunk_size: int=900, overlap: int=120)` | No docstring. |
| 22 | method | `TextChunker.chunk_documents(self, documents: Iterable[Document])` | No docstring. |
| 28 | method | `TextChunker.chunk_document(self, document: Document)` | No docstring. |

## `src/helpers/documents.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 9 | class | `Document` | No docstring. |
| 14 | method | `Document.__post_init__(self)` | No docstring. |
| 21 | class | `Chunk` | No docstring. |
| 28 | method | `Chunk.__post_init__(self)` | No docstring. |
| 39 | function | `normalize_documents(documents: Iterable[DocumentInput])` | No docstring. |
| 43 | function | `_normalize_document(document: DocumentInput, index: int)` | No docstring. |

## `src/optimized_grag/config.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 7 | class | `OptimizedGraphRAGConfig` | No docstring. |

## `src/optimized_grag/graph/algorithms.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 8 | function | `connected_components(graph: LocalGraph, node_ids: set[str] | None=None)` | No docstring. |
| 32 | function | `largest_component_nodes(graph: LocalGraph, node_ids: set[str])` | No docstring. |
| 37 | function | `graph_density(node_count: int, edge_count: int)` | No docstring. |
| 44 | function | `percentile(values: list[int], q: float)` | No docstring. |

## `src/optimized_grag/graph/local.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 9 | class | `LocalGraph` | Small local graph representation used for capsule construction and search. |
| 12 | method | `LocalGraph.__init__(self)` | No docstring. |
| 22 | method | `LocalGraph.from_nodes_edges(cls, nodes: Iterable[GraphNode], edges: Iterable[GraphEdge])` | No docstring. |
| 32 | method | `LocalGraph.add_node(self, node: GraphNode)` | No docstring. |
| 43 | method | `LocalGraph.add_nodes(self, nodes: Iterable[GraphNode])` | No docstring. |
| 47 | method | `LocalGraph.add_edge(self, edge: GraphEdge)` | No docstring. |
| 64 | method | `LocalGraph.add_edges(self, edges: Iterable[GraphEdge])` | No docstring. |
| 68 | method | `LocalGraph.edge_ids(self, node_id: str, direction: Direction='both')` | No docstring. |
| 75 | method | `LocalGraph.neighbors(self, node_id: str, *, direction: Direction='both')` | No docstring. |
| 88 | method | `LocalGraph.degree(self, node_id: str)` | No docstring. |
| 91 | method | `LocalGraph.subgraph(self, node_ids: set[str])` | No docstring. |
| 101 | method | `LocalGraph.clear(self)` | No docstring. |
| 108 | method | `LocalGraph._invalidate_neighbors(self, *node_ids: str)` | No docstring. |

## `src/optimized_grag/graph_construction/builder.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 21 | class | `DocumentGraphConstructor` | Reusable document/dataset graph construction for training and indexing. |
| 24 | method | `DocumentGraphConstructor.__init__(self, *, config: GraphConstructionConfig | None=None, extractor: EntityRelationExtractor | None=None, instrumentation: ComputeTracker | None=None)` | No docstring. |
| 36 | method | `DocumentGraphConstructor.from_documents(self, documents: Iterable[Document | dict[str, Any] | str], *, dataset_name: str='documents')` | No docstring. |
| 127 | method | `DocumentGraphConstructor.from_dataset_bundle(self, bundle: Any, *, options: Mapping[str, Any] | None=None)` | No docstring. |
| 173 | function | `construct_training_graph(bundle: Any, options: Mapping[str, Any] | None=None, *, extractor: EntityRelationExtractor | None=None, instrumentation: ComputeTracker | None=None)` | No docstring. |
| 188 | function | `build_training_graph(bundle: Any, options: Mapping[str, Any] | None=None, *, extractor: EntityRelationExtractor | None=None, instrumentation: ComputeTracker | None=None)` | No docstring. |
| 205 | function | `_chunk_node(chunk: Any, dataset_name: str)` | No docstring. |
| 221 | function | `_chunk_edges(*, chunk: Any, chunk_node_id: str, entity_nodes: list[GraphNode], previous_chunk_id: str | None)` | No docstring. |

## `src/optimized_grag/graph_construction/fallbacks.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 11 | function | `build_document_chain_graph(documents: Iterable[Document], *, dataset_name: str='documents')` | Build a minimal document graph when entity extraction is too sparse. |
| 47 | function | `slug_id(value: object, fallback: str)` | No docstring. |

## `src/optimized_grag/graph_construction/types.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 12 | class | `GraphConstructionConfig` | Controls how raw documents or dataset bundles become a local graph. |
| 23 | method | `GraphConstructionConfig.from_mapping(cls, values: Mapping[str, Any] | None)` | No docstring. |
| 39 | class | `ConstructedChunkGraph` | No docstring. |
| 46 | class | `GraphConstructionReport` | No docstring. |
| 55 | method | `GraphConstructionReport.to_dict(self)` | No docstring. |
| 70 | class | `GraphConstructionResult` | No docstring. |

## `src/optimized_grag/graph_updates/types.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 12 | class | `GraphUpdateConfig` | No docstring. |
| 19 | class | `GraphUpdateReport` | No docstring. |
| 32 | method | `GraphUpdateReport.to_dict(self)` | No docstring. |

## `src/optimized_grag/graph_updates/updater.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 23 | class | `GraphUpdateManager` | Apply incremental graph changes and refresh optimized GraphRAG indexes. |
| 26 | method | `GraphUpdateManager.__init__(self, *, local_graph: LocalGraph, graph_store: GraphStore | None=None, vector_store: VectorStore | None=None, embedding_adapter: EmbeddingAdapter | None=None, capsule_pipeline: CapsuleConstructionPipeline | None=None,...)` | No docstring. |
| 50 | method | `GraphUpdateManager.apply_documents(self, documents: Iterable[Document | dict[str, Any] | str], *, dataset_name: str='documents', config: GraphUpdateConfig | None=None)` | No docstring. |
| 96 | method | `GraphUpdateManager.apply_graph(self, *, nodes: Iterable[GraphNode]=(), edges: Iterable[GraphEdge]=(), config: GraphUpdateConfig | None=None)` | No docstring. |
| 116 | method | `GraphUpdateManager._upsert_graph(self, nodes: list[GraphNode], edges: list[GraphEdge], report: GraphUpdateReport)` | No docstring. |
| 138 | method | `GraphUpdateManager._upsert_vectors(self, chunk_graphs: list[ConstructedChunkGraph])` | No docstring. |
| 166 | method | `GraphUpdateManager._maybe_rebuild_capsules(self, report: GraphUpdateReport, config: GraphUpdateConfig)` | No docstring. |
| 209 | function | `_chunk_to_vector_document(chunk: Chunk, nodes: list[GraphNode])` | No docstring. |

## `src/optimized_grag/models/projection_supervision.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 41 | class | `ProjectionExample` | One query with every retained positive and a set of hard negatives. |
| 51 | function | `mine_metaqa_path_projection_examples(samples: Iterable[object], capsule_search_text_by_id: Mapping[str, str], capsule_edge_ids_by_id: Mapping[str, Sequence[str]], graph_edges: Sequence[tuple[str, str, str]], *, capsule_node_ids_by_id: Mapping[str, Sequen...)` | Mine MetaQA router labels from gold paths rather than answer endpoints. |
| 235 | function | `normalized_tokens(text: str, *, remove_stopwords: bool=False)` | No docstring. |
| 242 | function | `mine_projection_examples(samples: Iterable[object], capsule_search_text_by_id: Mapping[str, str], *, max_examples: int | None=None, max_positives: int | None=16, max_negatives: int=20)` | Mine deterministic multi-positive supervision from gold evidence. |
| 420 | function | `any_positive_ranking_metrics(ranks: Sequence[int], positive_counts: Sequence[int], *, total_capsules: int | Sequence[int], ks: Sequence[int]=(1, 5, 10, 20))` | Summarize best-positive ranks and matching random-ranker baselines. |
| 465 | function | `_evidence_supervision(metadata: Mapping[str, object])` | No docstring. |
| 490 | function | `_gold_first_edge_ids(adjacency: Mapping[str, Sequence[tuple[str, str]]], *, seed_id: str, answer_ids: set[str], max_hops: int)` | No docstring. |
| 526 | function | `_entity_id(value: str)` | No docstring. |
| 530 | function | `_hop_limit(value: object)` | No docstring. |
| 535 | function | `_unique_phrases(texts: Iterable[str])` | No docstring. |
| 541 | function | `_deduplicate_phrases(phrases: Iterable[tuple[str, ...]])` | No docstring. |
| 551 | function | `_contains_normalized_phrase(normalized_text: str, phrase: tuple[str, ...])` | No docstring. |
| 555 | function | `_rotated_ids(values: Sequence[str], offset: int)` | No docstring. |
| 562 | function | `_random_recall(total: int, positives: int, k: int)` | No docstring. |
| 574 | function | `_random_best_rank_mrr(total: int, positives: int)` | No docstring. |
| 586 | function | `_mean(values: Sequence[float | int])` | No docstring. |

## `src/optimized_grag/models/rgcn.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 11 | class | `RGCNLayer` | No docstring. |
| 12 | method | `RGCNLayer.__init__(self, dim: int, num_relations: int, dropout: float=0.1, message_batch_size: int=16384)` | No docstring. |
| 27 | method | `RGCNLayer.forward(self, x, edge_index, edge_type)` | No docstring. |
| 46 | class | `CapsuleRGCN` | No docstring. |
| 47 | method | `CapsuleRGCN.__init__(self, num_nodes: int, num_relations: int, *, dim: int=64, layers: int=2, message_batch_size: int=16384)` | No docstring. |
| 70 | method | `CapsuleRGCN.encode(self, edge_index, edge_type)` | No docstring. |
| 76 | method | `CapsuleRGCN.score_triples(self, node_emb, left, relation, right)` | No docstring. |
| 82 | function | `split_edges(edge_rows: Sequence[tuple[int, int, int]], *, seed: int=42, val_ratio: float=0.1)` | No docstring. |
| 96 | function | `build_message_tensors(edge_rows: Sequence[tuple[int, int, int]], *, num_relations: int, device: torch.device)` | No docstring. |

## `src/optimized_grag/models/structural.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 12 | class | `StructuralEncoder` | No docstring. |
| 13 | method | `StructuralEncoder.encode_capsule(self, capsule: GraphCapsule)` | No docstring. |
| 16 | method | `StructuralEncoder.project_query(self, query_vector: list[float])` | No docstring. |
| 20 | class | `FoldedQueryProjector` | No docstring. |
| 21 | method | `FoldedQueryProjector.__init__(self, dimension: int=8)` | No docstring. |
| 24 | method | `FoldedQueryProjector.project(self, query_vector: list[float])` | No docstring. |
| 33 | class | `FeatureStructuralEncoder` | Runtime fallback until trained R-GCN capsule embeddings are exported. |
| 36 | method | `FeatureStructuralEncoder.__init__(self, *, dimension: int=8)` | No docstring. |
| 40 | method | `FeatureStructuralEncoder.encode_capsule(self, capsule: GraphCapsule)` | No docstring. |
| 56 | method | `FeatureStructuralEncoder.project_query(self, query_vector: list[float])` | No docstring. |
| 60 | class | `TrainedStructuralEncoder` | Loads exported capsule R-GCN embeddings and optional query projector artifacts. |
| 63 | method | `TrainedStructuralEncoder.__init__(self, artifact_dir: str | Path, *, projector_artifact_dir: str | Path | None=None, fallback: StructuralEncoder | None=None)` | No docstring. |
| 98 | method | `TrainedStructuralEncoder.is_available(self)` | No docstring. |
| 101 | method | `TrainedStructuralEncoder.bind_capsules(self, capsules: list[GraphCapsule], *, min_match_rate: float=0.95)` | Enable trained space only when it matches the runtime capsule build. |
| 135 | method | `TrainedStructuralEncoder.encode_capsule(self, capsule: GraphCapsule)` | No docstring. |
| 148 | method | `TrainedStructuralEncoder.encode_routing_capsule(self, capsule: GraphCapsule)` | No docstring. |
| 155 | method | `TrainedStructuralEncoder.project_query(self, query_vector: list[float])` | No docstring. |
| 177 | method | `TrainedStructuralEncoder.project_structural_query(self, query_vector: list[float])` | Return a structural-space query only for legacy structural targets. |
| 183 | method | `TrainedStructuralEncoder._load_capsule_vectors(self)` | No docstring. |
| 203 | method | `TrainedStructuralEncoder._load_projector(self)` | No docstring. |
| 259 | method | `TrainedStructuralEncoder._load_routing_vectors(self)` | No docstring. |
| 285 | method | `TrainedStructuralEncoder._metadata_value(self, filename: str, key: str, *, directory: Path | None=None)` | No docstring. |
| 303 | function | `cosine_similarity(left: list[float], right: list[float])` | No docstring. |
| 315 | function | `capsule_fingerprint(capsules: list[GraphCapsule])` | Stable identity for the exact capsule graph used by model artifacts. |
| 329 | function | `_l2_normalize(values: list[float])` | No docstring. |
| 336 | function | `_vector_dim(vectors: dict[str, list[float]])` | No docstring. |
| 342 | function | `_resize_and_normalize(values: list[float], dimension: int)` | No docstring. |

## `src/optimized_grag/partitioning/anchors.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 11 | class | `AnchorSelectorConfig` | No docstring. |
| 15 | class | `AnchorSelector` | No docstring. |
| 16 | method | `AnchorSelector.__init__(self, config: AnchorSelectorConfig | None=None)` | No docstring. |
| 19 | method | `AnchorSelector.select(self, graph: LocalGraph, region: Region, hubs: HubProfile)` | No docstring. |
| 37 | function | `_document_frequency(properties: dict)` | No docstring. |
| 45 | function | `_external_neighbor_count(graph: LocalGraph, node_id: str, region_nodes: set[str])` | No docstring. |

## `src/optimized_grag/partitioning/capsule_builder.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 12 | class | `CapsuleBuilderConfig` | No docstring. |
| 21 | class | `CapsuleBuilder` | No docstring. |
| 22 | method | `CapsuleBuilder.__init__(self, config: CapsuleBuilderConfig | None=None)` | No docstring. |
| 25 | method | `CapsuleBuilder.build_for_region(self, graph: LocalGraph, region: Region, anchors: list[str], hubs: HubProfile)` | No docstring. |
| 39 | method | `CapsuleBuilder.build(self, graph: LocalGraph, region: Region, anchor_id: str, hubs: HubProfile)` | No docstring. |
| 106 | method | `CapsuleBuilder._ranked_neighbors(self, graph: LocalGraph, node_id: str, region_nodes: set[str], hubs: HubProfile)` | No docstring. |
| 126 | method | `CapsuleBuilder._boundary_overlap(self, graph: LocalGraph, node_ids: set[str], region_nodes: set[str], hubs: HubProfile)` | No docstring. |

## `src/optimized_grag/partitioning/hubs.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 9 | class | `HubDetectorConfig` | No docstring. |
| 15 | class | `HubProfile` | No docstring. |
| 20 | method | `HubProfile.is_hub(self, node_id: str)` | No docstring. |
| 24 | class | `HubDetector` | No docstring. |
| 25 | method | `HubDetector.__init__(self, config: HubDetectorConfig | None=None)` | No docstring. |
| 28 | method | `HubDetector.detect(self, graph: LocalGraph)` | No docstring. |

## `src/optimized_grag/partitioning/pipeline.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 19 | class | `CapsuleBuildResult` | No docstring. |
| 27 | class | `CapsuleConstructionPipeline` | No docstring. |
| 28 | method | `CapsuleConstructionPipeline.__init__(self, *, config: OptimizedGraphRAGConfig, instrumentation: ComputeTracker | None=None)` | No docstring. |
| 58 | method | `CapsuleConstructionPipeline.build(self, graph: LocalGraph)` | No docstring. |
| 124 | method | `CapsuleConstructionPipeline._ensure_node_coverage(self, *, graph: LocalGraph, regions: list[Region], hubs: HubProfile, capsules: list[GraphCapsule])` | Add bounded ego capsules only where normal anchor coverage has gaps. |
| 158 | function | `_deduplicate_capsules(capsules: list[GraphCapsule])` | No docstring. |

## `src/optimized_grag/partitioning/regions.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 11 | class | `RegionPartitionerConfig` | No docstring. |
| 17 | class | `RegionPartitioner` | Dependency-free Leiden/METIS-style approximation for bounded regions. |
| 20 | method | `RegionPartitioner.__init__(self, config: RegionPartitionerConfig | None=None)` | No docstring. |
| 23 | method | `RegionPartitioner.partition(self, graph: LocalGraph)` | No docstring. |
| 31 | method | `RegionPartitioner._recursive_split(self, graph: LocalGraph, region: Region)` | No docstring. |
| 50 | method | `RegionPartitioner._label_propagation_split(self, graph: LocalGraph, node_ids: set[str])` | No docstring. |
| 78 | method | `RegionPartitioner._split_is_good(self, groups: list[set[str]], total_nodes: int)` | No docstring. |
| 84 | method | `RegionPartitioner._balanced_split(self, graph: LocalGraph, node_ids: set[str])` | No docstring. |

## `src/optimized_grag/partitioning/supergraph.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 11 | class | `CapsuleSupergraph` | No docstring. |
| 14 | method | `CapsuleSupergraph.neighbors(self, capsule_id: str)` | No docstring. |
| 18 | function | `build_capsule_supergraph(capsules: list[GraphCapsule])` | Build only real capsule links via inverted membership indexes. |

## `src/optimized_grag/partitioning/types.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 10 | class | `Region` | No docstring. |
| 18 | class | `CapsuleStats` | No docstring. |
| 28 | class | `GraphCapsule` | No docstring. |
| 44 | method | `GraphCapsule.__post_init__(self)` | No docstring. |
| 63 | class | `CapsuleCandidate` | No docstring. |
| 74 | function | `capsule_summary(capsule: GraphCapsule)` | No docstring. |

## `src/optimized_grag/partitioning/validation.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 11 | class | `CapsuleValidatorConfig` | No docstring. |
| 19 | class | `CapsuleValidator` | No docstring. |
| 20 | method | `CapsuleValidator.__init__(self, config: CapsuleValidatorConfig | None=None)` | No docstring. |
| 23 | method | `CapsuleValidator.repair(self, graph: LocalGraph, capsule: GraphCapsule, hubs: HubProfile)` | No docstring. |

## `src/optimized_grag/pipeline.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 34 | class | `OptimizedRetrievedContext` | No docstring. |
| 45 | class | `OptimizedGraphRAGAnswer` | No docstring. |
| 52 | class | `OptimizedGraphRAG` | Hierarchical capsule GraphRAG with bounded local path search. |
| 55 | method | `OptimizedGraphRAG.__init__(self, *, graph_store: GraphStore, vector_store: VectorStore, embedding_adapter: EmbeddingAdapter, llm: LLM, extractor: Optional[EntityRelationExtractor]=None, config: Optional[OptimizedGraphRAGConfig]=None, instrument...)` | No docstring. |
| 123 | method | `OptimizedGraphRAG.index_documents(self, documents: Iterable[Document | dict[str, Any] | str], *, extra_graph_nodes: Optional[list[GraphNode]]=None, extra_graph_edges: Optional[list[GraphEdge]]=None)` | No docstring. |
| 176 | method | `OptimizedGraphRAG.index_dataset_bundle(self, bundle: Any, *, include_documents: bool=True)` | Index a bundle, optionally building capsules from its native graph only. |
| 189 | method | `OptimizedGraphRAG.update_documents(self, documents: Iterable[Document | dict[str, Any] | str], *, dataset_name: str='documents', config: GraphUpdateConfig | None=None)` | No docstring. |
| 202 | method | `OptimizedGraphRAG.update_graph(self, *, nodes: Iterable[GraphNode]=(), edges: Iterable[GraphEdge]=(), config: GraphUpdateConfig | None=None)` | No docstring. |
| 211 | method | `OptimizedGraphRAG.rebuild_capsules(self, report: OptimizedIndexingReport | None=None)` | No docstring. |
| 254 | method | `OptimizedGraphRAG.retrieve(self, question: str)` | No docstring. |
| 328 | method | `OptimizedGraphRAG.answer(self, question: str)` | No docstring. |
| 347 | method | `OptimizedGraphRAG._add_graph_nodes(self, nodes: list[GraphNode])` | No docstring. |
| 351 | method | `OptimizedGraphRAG._add_graph_edges(self, edges: list[GraphEdge])` | No docstring. |
| 355 | method | `OptimizedGraphRAG._chunk_to_vector_document(self, chunk: Chunk, nodes: list[GraphNode])` | No docstring. |
| 369 | function | `_query_terms(question: str)` | No docstring. |

## `src/optimized_grag/retrieval/capsule_index.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 18 | class | `IndexedCapsule` | No docstring. |
| 25 | class | `CapsuleIndex` | In-memory capsule index for cheap first-stage retrieval and reranking. |
| 28 | method | `CapsuleIndex.__init__(self, *, structural_encoder: StructuralEncoder)` | No docstring. |
| 41 | method | `CapsuleIndex.build(self, *, capsules: list[GraphCapsule], embedding_adapter: EmbeddingAdapter, supergraph: CapsuleSupergraph)` | No docstring. |
| 112 | method | `CapsuleIndex.candidates(self, *, query: str, query_vector: list[float], query_entities: list[str], seed_node_ids: list[str] | None=None, limit: int)` | No docstring. |
| 209 | method | `CapsuleIndex.structural_vector(self, capsule_id: str)` | No docstring. |
| 213 | method | `CapsuleIndex.exact_seed_candidates(self, *, seed_node_ids: list[str], limit: int)` | Route exact linked entities without a redundant dense projection. |
| 354 | method | `CapsuleIndex.get(self, capsule_id: str)` | No docstring. |
| 358 | method | `CapsuleIndex.capsules(self)` | No docstring. |
| 362 | function | `_capsule_entity_tokens(capsule: GraphCapsule)` | No docstring. |
| 372 | function | `_tokenize(text: str)` | No docstring. |
| 376 | function | `_normalize_token(text: str)` | No docstring. |
| 380 | function | `_cosine_similarity(left: list[float], right: list[float])` | No docstring. |
| 392 | function | `_normalized_matrix(vectors: list[list[float]])` | No docstring. |
| 407 | function | `_matrix_cosine_scores(matrix, query_vector: list[float])` | No docstring. |
| 429 | function | `_l2_normalize(vector: list[float])` | No docstring. |
| 434 | function | `_float_array(values: list[float])` | No docstring. |
| 442 | function | `_zero_array(length: int)` | No docstring. |
| 450 | function | `_increment_positions(values, positions)` | No docstring. |
| 466 | function | `_divide_array(values, denominator: int)` | No docstring. |
| 473 | function | `_top_position_pool(scores, matched_seeds: dict[int, set[str]], limit: int)` | Return every seed match plus enough top scores for an exact top-limit sort. |
| 493 | function | `_weighted_scores(text_scores, entity_scores, source_scores)` | No docstring. |
| 503 | function | `_take_with_seed_coverage(candidates: list[CapsuleCandidate], seed_node_ids: list[str], limit: int)` | No docstring. |

## `src/optimized_grag/retrieval/context.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 18 | class | `OptimizedContextBuilder` | Build evidence-first context and expose exactly which sources were rendered. |
| 21 | method | `OptimizedContextBuilder.__init__(self, *, max_chars: int=12000, snippets_per_capsule: int=3, max_source_snippets: int=24)` | No docstring. |
| 32 | method | `OptimizedContextBuilder.build(self, *, query: str, candidates: list[CapsuleCandidate], paths: list[EvidencePath])` | No docstring. |
| 98 | method | `OptimizedContextBuilder.rank_source_snippets(self, *, query: str, candidates: list[CapsuleCandidate], paths: list[EvidencePath])` | No docstring. |
| 156 | function | `_content_terms(text: str)` | No docstring. |
| 160 | function | `_cosine_token_overlap(left: set[str], right: set[str])` | No docstring. |
| 166 | function | `_capsule_overview(capsule: object)` | No docstring. |

## `src/optimized_grag/retrieval/path_search.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 12 | class | `BoundedLocalPathSearcher` | No docstring. |
| 13 | method | `BoundedLocalPathSearcher.__init__(self, *, max_merged_nodes: int=1200, max_candidate_paths: int=200, max_path_length: int=3, final_paths: int=12, max_seed_neighbors: int=100, seed_expansion_depth: int=1, max_seed_expansion_nodes: int=1200, direct_seed...)` | No docstring. |
| 37 | method | `BoundedLocalPathSearcher.prepare_graph(self, graph: LocalGraph)` | Precompute immutable lexical features outside query latency. |
| 48 | method | `BoundedLocalPathSearcher.search(self, *, capsules: list[GraphCapsule], seed_node_ids: list[str], query_terms: set[str], seed_graph: LocalGraph | None=None)` | No docstring. |
| 123 | method | `BoundedLocalPathSearcher._merge_capsules(self, capsules: list[GraphCapsule])` | No docstring. |
| 140 | method | `BoundedLocalPathSearcher._add_seed_neighborhoods(self, *, graph: LocalGraph, source: LocalGraph, seed_node_ids: list[str], query_terms: set[str], relation_query_terms: set[str], ranked_neighbors_cache: dict[str, list[tuple[str, GraphEdge]]])` | Add a bounded, relation-aware neighborhood around every linked seed. |
| 188 | method | `BoundedLocalPathSearcher._walk_from_seed(self, graph: LocalGraph, seed_id: str, query_terms: set[str], relation_query_terms: set[str], *, max_paths: int, ranked_neighbors_cache: dict[str, list[tuple[str, GraphEdge]]], relation_only_neighbors: bool=False)` | No docstring. |
| 284 | method | `BoundedLocalPathSearcher._to_evidence_path(self, graph: LocalGraph, node_path: list[str], edge_path: list[str], query_terms: set[str], *, seed_id: str, score_override: float | None=None)` | No docstring. |
| 312 | method | `BoundedLocalPathSearcher._node_query_overlap(self, node: GraphNode, query_terms: set[str])` | No docstring. |
| 318 | method | `BoundedLocalPathSearcher._node_terms(self, node: GraphNode)` | No docstring. |
| 333 | method | `BoundedLocalPathSearcher._edge_query_overlap(self, edge: GraphEdge, query_terms: set[str], *, relation_query_terms: set[str] | None=None)` | No docstring. |
| 348 | method | `BoundedLocalPathSearcher._edge_terms(self, edge: GraphEdge)` | No docstring. |
| 365 | method | `BoundedLocalPathSearcher._ranked_neighbors(self, graph: LocalGraph, node_id: str, query_terms: set[str], relation_query_terms: set[str], *, ranked_neighbors_cache: dict[str, list[tuple[str, GraphEdge]]] | None=None, relation_only: bool=False)` | No docstring. |
| 433 | function | `_path_text(nodes: list[GraphNode], edges: list[GraphEdge])` | No docstring. |
| 443 | function | `_relation_stem(token: str)` | Tiny deterministic stemmer for relation words used in routing only. |
| 452 | function | `_select_paths_with_seed_coverage(paths: list[EvidencePath], seed_node_ids: list[str], limit: int, *, max_depth: int=1)` | No docstring. |

## `src/optimized_grag/retrieval/router.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 11 | class | `CapsuleRouter` | No docstring. |
| 12 | method | `CapsuleRouter.__init__(self, *, capsule_index: CapsuleIndex, structural_encoder: StructuralEncoder, weights: CapsuleScoreWeights | None=None)` | No docstring. |
| 23 | method | `CapsuleRouter.route(self, *, query: str, query_vector: list[float], query_entities: list[str], seed_node_ids: list[str] | None=None, first_stage_limit: int, top_k: int)` | No docstring. |
| 96 | function | `_proximity_score(capsule_id: str, selected_ids: set[str], index: CapsuleIndex)` | No docstring. |
| 105 | function | `_take_with_seed_coverage(candidates: list[CapsuleCandidate], seed_node_ids: list[str], limit: int)` | Reserve one best capsule per linked seed, then fill by hybrid score. |

## `src/optimized_grag/retrieval/scoring.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 7 | class | `CapsuleScoreWeights` | No docstring. |

## `src/optimized_grag/retrieval/types.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 10 | class | `EvidencePath` | No docstring. |
| 19 | class | `SourceSnippet` | No docstring. |
| 30 | class | `BuiltContext` | No docstring. |

## `src/optimized_grag/types.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 10 | class | `OptimizedIndexingReport` | No docstring. |

## `src/rag/bm25/index.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 15 | class | `BM25Document` | No docstring. |
| 21 | class | `BM25Index` | Dependency-free Okapi BM25 index. |
| 24 | method | `BM25Index.__init__(self, *, k1: float=1.5, b: float=0.75)` | No docstring. |
| 33 | method | `BM25Index.upsert(self, document: BM25Document)` | No docstring. |
| 45 | method | `BM25Index.upsert_many(self, documents: list[BM25Document])` | No docstring. |
| 49 | method | `BM25Index.search(self, query: str, *, limit: int=5, filters: Optional[dict[str, Any]]=None)` | No docstring. |
| 80 | method | `BM25Index.delete(self, document_id: str)` | No docstring. |
| 92 | method | `BM25Index.clear(self)` | No docstring. |
| 99 | method | `BM25Index._score_document(self, document_id: str, query_terms: list[str])` | No docstring. |
| 119 | method | `BM25Index._recompute_average_length(self)` | No docstring. |
| 126 | function | `tokenize(text: str)` | No docstring. |
| 130 | function | `_matches_filters(metadata: dict[str, Any], filters: dict[str, Any])` | No docstring. |

## `src/rag/bm25/pipeline.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 15 | class | `BM25RAG` | Lexical RAG using a local Okapi BM25 index. |
| 18 | method | `BM25RAG.__init__(self, *, llm: LLM, index: Optional[BM25Index]=None, config: Optional[RAGConfig]=None, instrumentation: Optional[ComputeTracker]=None)` | No docstring. |
| 37 | method | `BM25RAG.index_documents(self, documents: Iterable[Document | dict | str])` | No docstring. |
| 70 | method | `BM25RAG.retrieve(self, question: str, *, top_k: Optional[int]=None)` | No docstring. |
| 87 | method | `BM25RAG.answer(self, question: str, *, top_k: Optional[int]=None)` | No docstring. |

## `src/rag/context.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 6 | class | `RAGContextBuilder` | No docstring. |
| 7 | method | `RAGContextBuilder.__init__(self, *, max_chars: int=12000)` | No docstring. |
| 10 | method | `RAGContextBuilder.build(self, results: list[RetrievalResult], *, title: str='Retrieval evidence')` | No docstring. |

## `src/rag/hybrid/fusion.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 8 | function | `reciprocal_rank_fusion(result_sets: list[list[RetrievalResult]], *, limit: int, rank_constant: int=60)` | No docstring. |

## `src/rag/hybrid/pipeline.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 17 | class | `HybridRAG` | Hybrid retriever composed from NormalRAG + BM25RAG. |
| 20 | method | `HybridRAG.__init__(self, *, normal_rag: NormalRAG, bm25_rag: BM25RAG, llm: Optional[LLM]=None, config: Optional[RAGConfig]=None, instrumentation: Optional[ComputeTracker]=None, rank_constant: int=60)` | No docstring. |
| 39 | method | `HybridRAG.index_documents(self, documents: Iterable[Document | dict | str])` | No docstring. |
| 63 | method | `HybridRAG.retrieve(self, question: str, *, top_k: Optional[int]=None)` | No docstring. |
| 99 | method | `HybridRAG.answer(self, question: str, *, top_k: Optional[int]=None)` | No docstring. |

## `src/rag/normal/pipeline.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 16 | class | `NormalRAG` | Classic vector RAG: chunk, embed, vector search, generate. |
| 19 | method | `NormalRAG.__init__(self, *, vector_store: VectorStore, embedding_adapter: EmbeddingAdapter, llm: LLM, config: Optional[RAGConfig]=None, instrumentation: Optional[ComputeTracker]=None)` | No docstring. |
| 40 | method | `NormalRAG.index_documents(self, documents: Iterable[Document | dict | str])` | No docstring. |
| 84 | method | `NormalRAG.retrieve(self, question: str, *, top_k: Optional[int]=None)` | No docstring. |
| 115 | method | `NormalRAG.answer(self, question: str, *, top_k: Optional[int]=None)` | No docstring. |

## `src/rag/types.py`

| Line | Kind | Symbol | Purpose from docstring |
|---:|---|---|---|
| 8 | class | `RetrievalResult` | No docstring. |
| 15 | method | `RetrievalResult.__post_init__(self)` | No docstring. |
| 23 | class | `RAGConfig` | No docstring. |
| 35 | class | `RAGIndexingReport` | No docstring. |
| 43 | class | `RAGContext` | No docstring. |
| 52 | class | `RAGAnswer` | No docstring. |

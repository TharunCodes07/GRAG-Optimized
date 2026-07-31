# Configuration Reference

## RAGConfig

| Field | Default | Used by |
|---|---:|---|
| `chunk_size` | 900 | plain dense/BM25/hybrid chunking |
| `chunk_overlap` | 120 | chunking |
| `top_k` | 5 | final retrieval count |
| `max_context_chars` | 12,000 | context cap |
| `system_prompt` | grounded vector-context instruction | LLM generation |

## GraphRAGConfig

| Field | Default | Effect |
|---|---:|---|
| `chunk_size` | 900 | source chunk size |
| `chunk_overlap` | 120 | chunk overlap |
| `top_k` | 5 | ranked source results |
| `vector_candidate_k` | 40 | dense candidates before rerank |
| `vector_seed_k` | 12 | source results contributing seed IDs |
| `max_vector_seed_entities` | 64 | vector-derived seed cap |
| `graph_depth` | 2 | graph traversal ceiling |
| `graph_limit` | 80 | expanded graph node cap |
| `ranked_graph_limit` | 120 | final graph edge budget |
| `index_batch_size` | 512 | indexing chunks per batch |
| `max_context_chars` | 12,000 | rendered context cap |
| `system_prompt` | grounded vector+graph instruction | generation |

Canonical MetaQA overrides: top-k 12, vector candidates 64, graph depth 3,
graph limit 1,200, ranked graph limit 240, index batch 2,048.

## OptimizedGraphRAGConfig

### Construction

| Field | Default | MetaQA registry |
|---|---:|---:|
| `chunk_size` | 900 | 900 |
| `chunk_overlap` | 120 | 120 |
| `max_region_nodes` | 1,000 | 1,000 |
| `max_capsule_nodes` | 300 | 250 |
| `max_capsule_edges` | 1,000 | 900 |
| `max_hops` | 2 | 2 |
| `hub_percentile` | 95.0 | 95.0 |
| `max_hub_neighbors` | 20 | 20 |
| `max_overlap_ratio` | 0.15 | 0.15 |
| `anchors_per_region` | 5 | 5 |
| `max_capsules_per_region` | 5 | 5 |
| `ensure_node_coverage` | true | true |

`max_hops` here is offline capsule radius. CLI `--max-hops` deliberately does
not change it.

### Query routing/search/context

| Field | Default | MetaQA registry |
|---|---:|---:|
| `first_stage_candidate_capsules` | 100 | 100 |
| `top_k_capsules` | 10 | 12 |
| `max_merged_nodes` | 1,200 | 2,400 |
| `max_candidate_paths` | 200 | 11 |
| `max_path_length` | 3 | 3 |
| `final_paths_to_llm` | 12 | 11 |
| `max_seed_neighbors` | 100 | 200 |
| `seed_expansion_depth` | 1 | 3 |
| `max_seed_expansion_nodes` | 1,200 | 6,000 |
| `direct_seed_path_search` | true | true |
| `exact_seed_capsule_routing` | true | true |
| `snippets_per_capsule` | 3 | 3 |
| `max_source_snippets` | 24 | 24 |
| `max_context_chars` | 12,000 | 12,000 |

CLI applies `--max-hops` to `max_path_length` and `seed_expansion_depth`.

## Capsule internal fixed defaults

Not all are exposed by top-level config:

| Component | Setting | Value |
|---|---|---:|
| HubDetector | min degree | 3 |
| RegionPartitioner | label propagation rounds | 6 |
| RegionPartitioner | max largest-child ratio | 0.85 |
| CapsuleValidator | max hub ratio | 0.20 |
| CapsuleValidator | min connected ratio | 0.85 |
| CapsuleScoreWeights | text/entity/structural/source/proximity | .35/.25/.25/.10/.05 |

## Dataset registry

| Target | Corpus limit | Load eval limit | Default questions | Query hop ceiling |
|---|---:|---:|---:|---:|
| MetaQA 1/2/3 | all KB | 500 | 500 | 3 |
| 2Wiki train sample | 800 rows | 200 | 40 | 2 |
| MultiHop-RAG train | 1,000 request (609 exist) | 200 | 40 | 2 |

## Model/CLI defaults

| Option | Default |
|---|---|
| embedding backend | Ollama |
| embedding model | `nomic-embed-text` |
| answer model | `qwen3:4b-instruct` |
| Ollama URL | `http://localhost:11434` |
| llama.cpp URL | `http://127.0.0.1:11435` |
| embedding batch size | 16 |
| llama.cpp request workers | 8 |
| question workers | 1 |
| timeout | 180 seconds |
| generation | off |

## Cache/output defaults

| Purpose | Path |
|---|---|
| embedding cache | `artifacts/cache/embeddings.sqlite3` |
| vector index root | `artifacts/cache/vector_indexes` |
| evaluation cache | `artifacts/cache/evaluations` |
| reports | `reports/evaluation` |


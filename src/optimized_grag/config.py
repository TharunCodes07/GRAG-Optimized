from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class OptimizedGraphRAGConfig:
    chunk_size: int = 900
    chunk_overlap: int = 120
    max_region_nodes: int = 1000
    max_capsule_nodes: int = 300
    max_capsule_edges: int = 1000
    max_hops: int = 2
    hub_percentile: float = 95.0
    max_hub_neighbors: int = 20
    max_overlap_ratio: float = (
        0.15  # Fraction of max_capsule_nodes reserved for boundary nodes.
    )
    anchors_per_region: int = 5
    max_capsules_per_region: int = 5
    ensure_node_coverage: bool = True
    anchor_strategy: str = "betweenness_coverage"
    betweenness_samples: int = 16
    partition_seed: int = 42
    relation_plan_artifact: str | None = None
    plan_confidence_threshold: float = 0.55
    retrieval_scope: str = "capsules_with_portals"
    dense_source_candidates: int = 24
    document_path_search: bool = False
    answer_mode: str = "auto"
    answer_cardinality: str = "auto"
    first_stage_candidate_capsules: int = 100
    top_k_capsules: int = 10
    max_merged_nodes: int = 1200
    max_candidate_paths: int = 200
    max_path_length: int = 3
    final_paths_to_llm: int = 12
    max_seed_neighbors: int = 100
    seed_expansion_depth: int = 1
    max_seed_expansion_nodes: int = 1200
    direct_seed_path_search: bool = True
    exact_seed_capsule_routing: bool = True
    snippets_per_capsule: int = 3
    max_source_snippets: int = 24
    max_context_chars: int = 12_000
    # Semantic pathway. When enabled, capsule summaries, relation labels and
    # the query are embedded for every graph type (native KBs included), and
    # cosine similarity is fused additively with the symbolic signals instead
    # of only breaking ties after exact seed matches.
    semantic_routing: bool = True
    capsule_semantic_weight: float = 0.45
    capsule_entity_weight: float = 0.20
    capsule_seed_weight: float = 0.20
    capsule_structural_weight: float = 0.10
    capsule_proximity_weight: float = 0.10
    capsule_source_weight: float = 0.05
    # Exact native-KB seeds already pin the entity, so capsule-summary
    # similarity (mostly entity names) is a secondary signal on that route.
    exact_seed_semantic_weight: float = 0.15
    # Linked seeds are guaranteed a capsule, but only the first few: noisy
    # capitalised-word seeds must not crowd out semantically relevant capsules.
    max_reserved_seed_capsules: int = 3
    # Query/relation-label cosine added to lexical relation overlap during
    # path search; 1.0 makes the best-matching relation worth one query word.
    relation_semantic_weight: float = 1.0
    # Optional dense query/chunk cosine inside capsule snippet ranking. Off by
    # default: dense hits already enter the context through reciprocal-rank
    # fusion, and double-counting them lowered MultiHop-RAG supporting-evidence
    # recall on dev (0.542 at 0.0, 0.516 at 0.1, 0.495 at 0.2).
    snippet_dense_weight: float = 0.0
    source_fusion_mode: str = "rrf"
    system_prompt: str = (
        "You answer questions using compact graph capsule evidence. "
        "Use only the supplied evidence and follow the requested answer format."
    )

    def __post_init__(self) -> None:
        if self.source_fusion_mode not in {"rrf", "hybrid_rerank"}:
            raise ValueError("Unknown source_fusion_mode")
        if self.answer_cardinality not in {"auto", "set"}:
            raise ValueError("answer_cardinality must be auto or set")
        for name in (
            "max_region_nodes",
            "max_capsule_nodes",
            "max_capsule_edges",
            "max_hops",
            "anchors_per_region",
            "max_capsules_per_region",
            "top_k_capsules",
            "max_candidate_paths",
            "max_path_length",
            "final_paths_to_llm",
            "max_context_chars",
        ):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be positive")
        if not 0 <= self.max_overlap_ratio <= 1:
            raise ValueError("max_overlap_ratio must be between 0 and 1")
        if not 0 <= self.plan_confidence_threshold <= 1:
            raise ValueError("plan_confidence_threshold must be between 0 and 1")
        if self.anchor_strategy not in {"degree", "betweenness_coverage"}:
            raise ValueError("Unknown anchor strategy")
        if self.retrieval_scope not in {
            "capsules",
            "capsules_with_portals",
            "full_graph",
        }:
            raise ValueError("Unknown retrieval scope")
        if self.answer_mode not in {"auto", "llm", "symbolic"}:
            raise ValueError("Unknown answer mode")
        for name in (
            "capsule_semantic_weight",
            "capsule_entity_weight",
            "capsule_seed_weight",
            "capsule_structural_weight",
            "capsule_proximity_weight",
            "capsule_source_weight",
            "exact_seed_semantic_weight",
            "relation_semantic_weight",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be non-negative")
        if not 0 <= self.snippet_dense_weight <= 1:
            raise ValueError("snippet_dense_weight must be between 0 and 1")
        if self.max_reserved_seed_capsules < 0:
            raise ValueError("max_reserved_seed_capsules must be non-negative")

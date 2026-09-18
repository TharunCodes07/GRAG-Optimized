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
    system_prompt: str = (
        "You answer questions using compact graph capsule evidence. "
        "Use only the supplied evidence and follow the requested answer format."
    )

    def __post_init__(self) -> None:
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

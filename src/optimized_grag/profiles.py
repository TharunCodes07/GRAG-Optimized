"""One domain-independent configuration for the planner-free framework."""
from src.optimized_grag.config import OptimizedGraphRAGConfig


def general_framework_config(*, context_chars: int = 6000) -> OptimizedGraphRAGConfig:
    """The same retrieval settings are used for every corpus/input schema.

    Answer cardinality is a caller-specified output contract, not a retrieval
    rule. Native graphs and text corpora use the same budgets and no planner.
    """
    return OptimizedGraphRAGConfig(
        chunk_size=850, chunk_overlap=100,
        max_region_nodes=1000, max_capsule_nodes=250, max_capsule_edges=900,
        anchors_per_region=5, max_capsules_per_region=5, max_hops=2,
        top_k_capsules=8, first_stage_candidate_capsules=100,
        max_merged_nodes=1200, max_candidate_paths=200, max_path_length=3,
        final_paths_to_llm=12, max_seed_neighbors=100,
        seed_expansion_depth=1, max_seed_expansion_nodes=600,
        direct_seed_path_search=False,
        relation_plan_artifact=None, semantic_routing=True,
        retrieval_scope="capsules_with_portals", answer_mode="llm",
        max_context_chars=context_chars, max_source_snippets=8,
        dense_source_candidates=24, snippets_per_capsule=3,
        snippet_dense_weight=0.0, source_fusion_mode="hybrid_rerank",
    )
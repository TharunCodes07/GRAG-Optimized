from __future__ import annotations

from dataclasses import replace

from src.optimized_grag.models.structural import StructuralEncoder, cosine_similarity
from src.optimized_grag.partitioning.types import CapsuleCandidate
from src.optimized_grag.retrieval.capsule_index import (
    CapsuleIndex,
    take_with_seed_coverage,
)
from src.optimized_grag.retrieval.scoring import CapsuleScoreWeights

# Capsules used as the structural reference set (R-GCN centroid).
_STRUCTURAL_REFERENCE_CAPSULES = 3


class CapsuleRouter:
    """Second-stage rerank: semantic + entity + seed + structure + proximity."""

    def __init__(
        self,
        *,
        capsule_index: CapsuleIndex,
        structural_encoder: StructuralEncoder,
        weights: CapsuleScoreWeights | None = None,
        max_reserved_seed_capsules: int = 3,
    ) -> None:
        self.capsule_index = capsule_index
        self.structural_encoder = structural_encoder
        self.weights = weights or CapsuleScoreWeights()
        self.max_reserved_seed_capsules = max(0, int(max_reserved_seed_capsules))

    def route(
        self,
        *,
        query: str,
        query_vector: list[float],
        query_entities: list[str],
        seed_node_ids: list[str] | None = None,
        first_stage_limit: int,
        top_k: int,
    ) -> list[CapsuleCandidate]:
        candidates = self.capsule_index.candidates(
            query=query,
            query_vector=query_vector,
            query_entities=query_entities,
            seed_node_ids=seed_node_ids,
            limit=first_stage_limit,
        )
        if not candidates:
            return []
        structural_scores = self._structural_scores(candidates, query_vector)
        has_semantic = any(
            candidate.metadata.get("semantic_available") for candidate in candidates
        )
        weights = self.weights.active(
            semantic=has_semantic,
            structural=structural_scores is not None,
            proximity=True,
        )
        selected_ids = {candidate.capsule.id for candidate in candidates[:top_k]}
        reranked: list[CapsuleCandidate] = []
        for index, candidate in enumerate(candidates):
            structural_score = structural_scores[index] if structural_scores else 0.0
            proximity_score = _proximity_score(
                candidate.capsule.id, selected_ids, self.capsule_index
            )
            final_score = (
                weights["semantic"] * candidate.text_score
                + weights["entity"] * candidate.entity_score
                + weights["seed"] * candidate.seed_score
                + weights["structural"] * structural_score
                + weights["source"] * candidate.source_score
                + weights["proximity"] * proximity_score
            )
            reranked.append(
                replace(
                    candidate,
                    score=final_score,
                    structural_score=structural_score,
                    proximity_score=proximity_score,
                    metadata={
                        **candidate.metadata,
                        "stage": "structural_rerank",
                        "structural_available": structural_scores is not None,
                    },
                )
            )
        reranked.sort(key=lambda candidate: (-candidate.score, candidate.capsule.id))
        return take_with_seed_coverage(
            reranked,
            seed_node_ids or [],
            top_k,
            max_reserved=self.max_reserved_seed_capsules,
        )

    def _structural_scores(
        self, candidates: list[CapsuleCandidate], query_vector: list[float]
    ) -> list[float] | None:
        # Preferred: R-GCN capsule-to-capsule similarity against the centroid
        # of the strongest first-stage capsules. Needs no query projector.
        if self.capsule_index.structural_space_enabled:
            return self.capsule_index.structural_similarity(
                [
                    candidate.capsule.id
                    for candidate in candidates[:_STRUCTURAL_REFERENCE_CAPSULES]
                ],
                [candidate.capsule.id for candidate in candidates],
            )
        # Legacy: a trained query->structure projector, when one is bound.
        project = getattr(self.structural_encoder, "project_structural_query", None)
        query_graph_vector = project(query_vector) if callable(project) else []
        if not query_graph_vector:
            return None
        return [
            max(
                0.0,
                cosine_similarity(
                    query_graph_vector,
                    self.capsule_index.structural_vector(candidate.capsule.id),
                ),
            )
            for candidate in candidates
        ]


def _proximity_score(
    capsule_id: str, selected_ids: set[str], index: CapsuleIndex
) -> float:
    neighbors = index.supergraph.neighbors(capsule_id)
    if not neighbors:
        return 0.0
    score = sum(
        weight for neighbor_id, weight in neighbors.items() if neighbor_id in selected_ids
    )
    total = sum(neighbors.values()) or 1.0
    return min(1.0, score / total)

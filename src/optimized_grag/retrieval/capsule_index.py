from __future__ import annotations

import re
from dataclasses import dataclass, replace
from heapq import heappop, heappush

import numpy as np

from src.adapters.embedding import EmbeddingAdapter
from src.optimized_grag.models.structural import StructuralEncoder
from src.optimized_grag.partitioning.supergraph import CapsuleSupergraph
from src.optimized_grag.partitioning.types import CapsuleCandidate, GraphCapsule
from src.optimized_grag.retrieval.scoring import CapsuleScoreWeights

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")
# Function words carry no entity evidence; without this filter "the"/"of" in
# entity names matched almost every question against almost every capsule.
_STOPWORDS = frozenset(
    """a an and are as at be been both but by can could did do does for from had
    has have he her his how i in into is it its me my of on or our she so than
    that the their them then there these they this those to us was we were what
    when where which who whom whose why will with would you your also about
    after before between during over under""".split()
)


@dataclass(slots=True)
class IndexedCapsule:
    capsule: GraphCapsule
    text_vector: list[float]
    structural_vector: list[float]
    entity_tokens: set[str]


class CapsuleIndex:
    """In-memory capsule index: semantic, entity, seed and structural signals."""

    def __init__(
        self,
        *,
        structural_encoder: StructuralEncoder,
        weights: CapsuleScoreWeights | None = None,
        max_reserved_seed_capsules: int = 3,
        exact_seed_semantic_weight: float | None = None,
    ) -> None:
        self.structural_encoder = structural_encoder
        self.weights = weights or CapsuleScoreWeights()
        self.exact_seed_weights = (
            self.weights
            if exact_seed_semantic_weight is None
            else replace(self.weights, semantic=exact_seed_semantic_weight)
        )
        self.max_reserved_seed_capsules = max(0, int(max_reserved_seed_capsules))
        self._items: dict[str, IndexedCapsule] = {}
        self._ordered_ids: list[str] = []
        self._position_by_id: dict[str, int] = {}
        self._retrieval_matrix: np.ndarray | None = None
        self._structural_matrix: np.ndarray | None = None
        self._entity_positions: dict[str, list[int]] = {}
        self._node_positions: dict[str, list[int]] = {}
        self._region_positions: dict[str, list[int]] = {}
        self._source_scores: np.ndarray = np.zeros(0, dtype=np.float32)
        self._sizes: np.ndarray = np.zeros(0, dtype=np.int64)
        self.retrieval_mode = "semantic_text"
        self.structural_space_enabled = False
        self.supergraph = CapsuleSupergraph()

    def build(
        self,
        *,
        capsules: list[GraphCapsule],
        embedding_adapter: EmbeddingAdapter,
        supergraph: CapsuleSupergraph,
        semantic_routing: bool = True,
    ) -> None:
        self.supergraph = supergraph
        structural_vectors = [
            self.structural_encoder.encode_capsule(capsule) for capsule in capsules
        ]
        # A matching R-GCN + query projector defines a learned retrieval space;
        # re-embedding every summary would then be redundant.
        use_trained_space = bool(
            getattr(self.structural_encoder, "trained_space_enabled", False)
        )
        if not semantic_routing:
            vectors: list[list[float]] = [[] for _ in capsules]
            self.retrieval_mode = "exact_entity_only"
        elif use_trained_space:
            encode_routing_capsule = getattr(
                self.structural_encoder, "encode_routing_capsule", None
            )
            vectors = (
                [encode_routing_capsule(capsule) for capsule in capsules]
                if callable(encode_routing_capsule)
                else structural_vectors
            )
            routing_kind = str(
                getattr(
                    self.structural_encoder, "routing_space_kind", "structural_rgcn"
                )
            )
            self.retrieval_mode = (
                "trained_semantic_projection"
                if routing_kind == "semantic_capsule_text"
                else "trained_structural"
            )
        else:
            summaries = [capsule.summary for capsule in capsules]
            vectors = (
                embedding_adapter.embed_documents(summaries).vectors
                if summaries
                else []
            )
            self.retrieval_mode = "semantic_text"

        # Capsule-to-capsule R-GCN similarity is meaningful only for trained
        # vectors bound to this exact capsule build, not for the 8 hand-made
        # size statistics of the fallback encoder.
        self.structural_space_enabled = bool(
            getattr(self.structural_encoder, "structural_vectors_enabled", False)
        )

        self._items = {}
        self._ordered_ids = []
        self._position_by_id = {}
        self._entity_positions = {}
        self._node_positions = {}
        self._region_positions = {}
        source_score_values: list[float] = []
        sizes: list[int] = []
        for position, (capsule, vector, structural_vector) in enumerate(
            zip(capsules, vectors, structural_vectors)
        ):
            entity_tokens = _capsule_entity_tokens(capsule)
            self._items[capsule.id] = IndexedCapsule(
                capsule=capsule,
                text_vector=vector,
                structural_vector=structural_vector,
                entity_tokens=entity_tokens,
            )
            self._ordered_ids.append(capsule.id)
            self._position_by_id[capsule.id] = position
            # Source breadth is a weak prior; scaling by node count keeps it
            # from rewarding sheer capsule size.
            source_score_values.append(
                min(
                    1.0,
                    len(capsule.source_document_ids)
                    / max(5.0, 0.1 * len(capsule.node_ids)),
                )
            )
            sizes.append(len(capsule.node_ids))
            for token in entity_tokens:
                self._entity_positions.setdefault(token, []).append(position)
            for node_id in capsule.node_ids:
                self._node_positions.setdefault(node_id, []).append(position)
            self._region_positions.setdefault(capsule.region_id, []).append(position)
        self._retrieval_matrix = _normalized_matrix(vectors)
        self._structural_matrix = (
            _normalized_matrix(structural_vectors)
            if self.structural_space_enabled
            else None
        )
        self._source_scores = np.asarray(source_score_values, dtype=np.float32)
        self._sizes = np.asarray(sizes, dtype=np.int64)

    # ------------------------------------------------------------------ scores
    def semantic_scores(self, query_vector: list[float]) -> np.ndarray | None:
        """Per-capsule query similarity rescaled to [0, 1], or None if unavailable.

        Embedding cosines cluster in a narrow band (nomic: ~0.4-0.7), so raw
        values carry little weight against [0, 1] symbolic signals. Rescaling
        against the per-query median maps below-median capsules to 0 and the
        best capsule to 1.
        """
        if self._retrieval_matrix is None or not query_vector:
            return None
        query = (
            self.structural_encoder.project_query(query_vector)
            if self.retrieval_mode.startswith("trained_")
            else query_vector
        )
        raw = _matrix_cosine_scores(self._retrieval_matrix, query)
        if raw is None:
            return None
        return _rescale_from_median(raw)

    def structural_similarity(
        self, reference_ids: list[str], candidate_ids: list[str]
    ) -> list[float] | None:
        """Cosine (mapped to [0, 1]) between candidates and the reference centroid."""
        if self._structural_matrix is None or not reference_ids:
            return None
        positions = [
            self._position_by_id[capsule_id]
            for capsule_id in reference_ids
            if capsule_id in self._position_by_id
        ]
        if not positions:
            return None
        centroid = self._structural_matrix[positions].mean(axis=0)
        norm = float(np.linalg.norm(centroid))
        if norm == 0.0:
            return None
        centroid = centroid / norm
        result = []
        for capsule_id in candidate_ids:
            position = self._position_by_id.get(capsule_id)
            if position is None:
                result.append(0.0)
                continue
            cosine = float(self._structural_matrix[position] @ centroid)
            result.append(max(0.0, min(1.0, (cosine + 1.0) / 2.0)))
        return result

    # ------------------------------------------------------------- first stage
    def candidates(
        self,
        *,
        query: str,
        query_vector: list[float],
        query_entities: list[str],
        seed_node_ids: list[str] | None = None,
        limit: int,
    ) -> list[CapsuleCandidate]:
        if not self._ordered_ids or limit <= 0:
            return []
        count = len(self._ordered_ids)
        query_tokens = {
            token
            for token in [
                *_tokenize(query),
                *(_normalize_token(entity) for entity in query_entities),
            ]
            if token and token not in _STOPWORDS
        }
        unique_seeds = list(dict.fromkeys(seed_node_ids or []))

        semantic = self.semantic_scores(query_vector)
        has_semantic = semantic is not None
        if semantic is None:
            semantic = np.zeros(count, dtype=np.float32)

        entity_matches = np.zeros(count, dtype=np.float32)
        for token in query_tokens:
            positions = self._entity_positions.get(token)
            if positions:
                entity_matches[np.asarray(positions, dtype=np.int64)] += 1.0
        entity_scores = entity_matches / float(max(len(query_tokens), 1))

        matched_seeds: dict[int, set[str]] = {}
        for seed_id in unique_seeds:
            for position in self._node_positions.get(seed_id, ()):
                matched_seeds.setdefault(position, set()).add(seed_id)
        seed_scores = np.zeros(count, dtype=np.float32)
        for position, seeds in matched_seeds.items():
            seed_scores[position] = len(seeds) / len(unique_seeds)

        weights = self.weights.active(
            semantic=has_semantic, structural=False, proximity=False
        )
        scores = (
            weights["semantic"] * semantic
            + weights["entity"] * entity_scores
            + weights["seed"] * seed_scores
            + weights["source"] * self._source_scores
        )

        pool = set(_top_positions(scores, limit))
        # Keep each seed's best capsules in the pool so seed coverage can be
        # reserved below, but bounded: a hub seed occurs in hundreds of
        # capsules and must not flood the first stage.
        per_seed = max(1, limit // max(len(unique_seeds), 1))
        for seed_id in unique_seeds:
            seed_positions = self._node_positions.get(seed_id, ())
            if seed_positions:
                pool.update(
                    sorted(
                        seed_positions,
                        key=lambda position: (-float(scores[position]), position),
                    )[:per_seed]
                )
        ranked_positions = sorted(
            pool,
            key=lambda position: (
                -float(scores[position]),
                self._ordered_ids[position],
            ),
        )
        # Ties at the cutoff can make the pool large (e.g. all-zero scores);
        # only the top ``limit`` plus seed capsules can ever be selected.
        ranked_positions = [
            *ranked_positions[:limit],
            *(p for p in ranked_positions[limit:] if p in matched_seeds),
        ]

        candidates = []
        for position in ranked_positions:
            item = self._items[self._ordered_ids[position]]
            matched_seed_ids = sorted(matched_seeds.get(position, ()))
            candidates.append(
                CapsuleCandidate(
                    capsule=item.capsule,
                    score=float(scores[position]),
                    text_score=float(semantic[position]),
                    entity_score=float(entity_scores[position]),
                    seed_score=float(seed_scores[position]),
                    source_score=float(self._source_scores[position]),
                    metadata={
                        "stage": "first_stage",
                        "retrieval_mode": self.retrieval_mode,
                        "semantic_available": has_semantic,
                        "exact_seed_match": bool(matched_seed_ids),
                        "matched_seed_ids": matched_seed_ids,
                    },
                )
            )
        return take_with_seed_coverage(
            candidates,
            unique_seeds,
            limit,
            max_reserved=self.max_reserved_seed_capsules,
        )

    def structural_vector(self, capsule_id: str) -> list[float]:
        item = self._items.get(capsule_id)
        return item.structural_vector if item else []

    # ------------------------------------------------------- exact-seed route
    def exact_seed_candidates(
        self,
        *,
        seed_node_ids: list[str],
        limit: int,
        query_vector: list[float] | None = None,
    ) -> list[CapsuleCandidate]:
        """Route exact linked entities through the inverted index + supergraph.

        One capsule is reserved per linked seed (native KB seeds are exact
        identifiers). Remaining slots are filled best-first over seed capsules
        and supergraph neighbours, scored by query/capsule semantic similarity,
        seed coverage and link strength.
        """
        if limit <= 0 or not self._ordered_ids:
            return []
        unique_seeds = list(dict.fromkeys(seed_node_ids))
        matched_by_position: dict[int, set[str]] = {}
        for seed_id in unique_seeds:
            for position in self._node_positions.get(seed_id, ()):
                matched_by_position.setdefault(position, set()).add(seed_id)
        if not matched_by_position:
            return []

        semantic = self.semantic_scores(query_vector or [])
        has_semantic = semantic is not None
        # R-GCN: similarity to the structural centroid of the seed capsules,
        # only when trained vectors are bound to this capsule build.
        structural = None
        if self._structural_matrix is not None:
            reference = sorted(matched_by_position)[:64]
            centroid = self._structural_matrix[reference].mean(axis=0)
            norm = float(np.linalg.norm(centroid))
            if norm > 0.0:
                structural = np.clip(
                    (self._structural_matrix @ (centroid / norm) + 1.0) / 2.0, 0.0, 1.0
                )
        weights = self.exact_seed_weights.active(
            semantic=has_semantic, structural=structural is not None, proximity=True
        )

        # Seed neighbourhood coverage: a capsule holding the seed as a leaf is
        # far less useful than one centred on it. Count capsule facts incident
        # to each seed, relative to the best capsule for that seed.
        incident: dict[tuple[int, str], int] = {}
        best_incident: dict[str, int] = {}
        for position, seeds in matched_by_position.items():
            capsule = self._items[self._ordered_ids[position]].capsule
            for seed_id in seeds:
                count = sum(
                    1
                    for edge in capsule.edges
                    if edge.source_id == seed_id or edge.target_id == seed_id
                )
                incident[(position, seed_id)] = count
                best_incident[seed_id] = max(best_incident.get(seed_id, 0), count)

        def seed_fraction(position: int) -> float:
            return len(matched_by_position.get(position, ())) / len(unique_seeds)

        def seed_coverage(position: int) -> float:
            total = 0.0
            for seed_id in matched_by_position.get(position, ()):
                best = best_incident.get(seed_id, 0)
                share = incident[(position, seed_id)] / best if best else 1.0
                total += 0.1 + 0.9 * share
            return total / len(unique_seeds)

        def priority(position: int, link: float = 0.0) -> float:
            value = (
                weights["seed"] * seed_coverage(position)
                + weights["proximity"] * link
                + weights["source"] * float(self._source_scores[position])
            )
            if has_semantic:
                value += weights["semantic"] * float(semantic[position])
            if structural is not None:
                value += weights["structural"] * float(structural[position])
            return value

        def tie_key(position: int) -> tuple[int, str]:
            return int(self._sizes[position]), self._ordered_ids[position]

        selected_positions: list[int] = []
        selected_set: set[int] = set()
        scores: dict[int, float] = {}

        def select(position: int, score: float) -> None:
            selected_positions.append(position)
            selected_set.add(position)
            scores[position] = score

        ordered_seed_positions = sorted(
            matched_by_position,
            key=lambda position: (-priority(position), *tie_key(position)),
        )
        for seed_id in unique_seeds:
            if len(selected_positions) >= limit:
                break
            position = next(
                (
                    value
                    for value in ordered_seed_positions
                    if seed_id in matched_by_position[value]
                    and value not in selected_set
                ),
                None,
            )
            if position is not None:
                select(position, priority(position))

        frontier: list[tuple[float, int, str, int]] = []

        def push(position: int, link: float) -> None:
            if position not in selected_set:
                heappush(
                    frontier, (-priority(position, link), *tie_key(position), position)
                )

        def push_neighbors(position: int) -> None:
            neighbors = self.supergraph.neighbors(self._ordered_ids[position])
            if not neighbors:
                return
            strongest = max(neighbors.values()) or 1.0
            for neighbor_id, weight in neighbors.items():
                neighbor_position = self._position_by_id.get(neighbor_id)
                if neighbor_position is not None:
                    push(neighbor_position, float(weight) / strongest)

        for position in ordered_seed_positions:
            push(position, 0.0)
        for position in list(selected_positions):
            push_neighbors(position)
        while frontier and len(selected_positions) < limit:
            negative_score, _, _, position = heappop(frontier)
            if position in selected_set:
                continue
            select(position, -negative_score)
            push_neighbors(position)

        if len(selected_positions) < limit:
            # A supergraph component can be disconnected; fill from the same
            # partition regions, then globally, by semantic similarity when
            # available (stable build order otherwise).
            region_ids = list(
                dict.fromkeys(
                    self._items[self._ordered_ids[position]].capsule.region_id
                    for position in selected_positions
                )
            )
            fallback = [
                position
                for region_id in region_ids
                for position in self._region_positions.get(region_id, ())
                if position not in selected_set
            ]
            if has_semantic:
                fallback.sort(
                    key=lambda position: (-float(semantic[position]), position)
                )
                remaining = np.argsort(-semantic, kind="stable").tolist()
            else:
                remaining = range(len(self._ordered_ids))
            for position in [*fallback, *remaining]:
                if len(selected_positions) >= limit:
                    break
                if position not in selected_set:
                    select(position, priority(position))

        candidates: list[CapsuleCandidate] = []
        for position in selected_positions:
            item = self._items[self._ordered_ids[position]]
            matched_seed_ids = sorted(matched_by_position.get(position, ()))
            candidates.append(
                CapsuleCandidate(
                    capsule=item.capsule,
                    score=scores[position],
                    text_score=float(semantic[position]) if has_semantic else 0.0,
                    entity_score=1.0 if matched_seed_ids else 0.0,
                    seed_score=seed_fraction(position),
                    structural_score=(
                        float(structural[position]) if structural is not None else 0.0
                    ),
                    source_score=float(self._source_scores[position]),
                    metadata={
                        "stage": "exact_seed_inverted_index",
                        "semantic_available": has_semantic,
                        "structural_available": structural is not None,
                        "exact_seed_match": bool(matched_seed_ids),
                        "matched_seed_ids": matched_seed_ids,
                    },
                )
            )
        return candidates

    def get(self, capsule_id: str) -> GraphCapsule | None:
        item = self._items.get(capsule_id)
        return item.capsule if item else None

    def capsules(self) -> list[GraphCapsule]:
        return [item.capsule for item in self._items.values()]


def take_with_seed_coverage(
    candidates: list[CapsuleCandidate],
    seed_node_ids: list[str],
    limit: int,
    *,
    max_reserved: int | None = None,
) -> list[CapsuleCandidate]:
    """Reserve the best capsule for the first ``max_reserved`` seeds, then fill.

    ``candidates`` must already be sorted best-first.
    """
    if limit <= 0:
        return []
    selected: list[CapsuleCandidate] = []
    selected_ids: set[str] = set()
    reserve_budget = limit if max_reserved is None else min(limit, max_reserved)
    for seed_id in dict.fromkeys(seed_node_ids):
        if len(selected) >= reserve_budget:
            break
        match = next(
            (
                candidate
                for candidate in candidates
                if seed_id in (candidate.metadata.get("matched_seed_ids") or [])
                and candidate.capsule.id not in selected_ids
            ),
            None,
        )
        if match is not None:
            selected.append(match)
            selected_ids.add(match.capsule.id)
    for candidate in candidates:
        if len(selected) >= limit:
            break
        if candidate.capsule.id in selected_ids:
            continue
        selected.append(candidate)
        selected_ids.add(candidate.capsule.id)
    return selected


def _capsule_entity_tokens(capsule: GraphCapsule) -> set[str]:
    tokens = set()
    for node in capsule.nodes:
        if "Chunk" in node.labels:
            # Chunk names ("Chunk doc:3") only contribute digit noise.
            continue
        tokens.add(_normalize_token(node.id))
        name = node.properties.get("name")
        if name:
            tokens.update(_tokenize(str(name)))
    return {token for token in tokens if token and token not in _STOPWORDS}


def _tokenize(text: str) -> list[str]:
    return [_normalize_token(match.group(0)) for match in _TOKEN_RE.finditer(text)]


def _normalize_token(text: str) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", text.lower()).strip("_")


def _normalized_matrix(vectors: list[list[float]]) -> np.ndarray | None:
    if not vectors or not any(len(vector) for vector in vectors):
        return None
    matrix = np.asarray(vectors, dtype=np.float32)
    if matrix.ndim != 2 or matrix.shape[1] == 0:
        return None
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0.0] = 1.0
    return np.ascontiguousarray(matrix / norms, dtype=np.float32)


def _matrix_cosine_scores(matrix: np.ndarray, query_vector: list[float]):
    query = np.asarray(query_vector, dtype=np.float32)
    if query.ndim != 1 or query.size == 0:
        return None
    dimension = min(matrix.shape[1], query.shape[0])
    if dimension <= 0:
        return None
    query = query[:dimension]
    norm = float(np.linalg.norm(query))
    if norm == 0.0:
        return None
    return matrix[:, :dimension] @ (query / norm)


def _rescale_from_median(scores: np.ndarray) -> np.ndarray:
    if scores.size == 0:
        return scores.astype(np.float32)
    top = float(scores.max())
    middle = float(np.median(scores))
    if top - middle <= 1e-9:
        # Degenerate (one capsule or identical vectors): fall back to the raw
        # cosine clipped to [0, 1] so a genuine match is not erased.
        return np.clip(scores, 0.0, 1.0).astype(np.float32)
    return np.clip((scores - middle) / (top - middle), 0.0, 1.0).astype(np.float32)


def _top_positions(scores: np.ndarray, limit: int) -> list[int]:
    length = int(scores.shape[0])
    if limit >= length:
        return list(range(length))
    count = max(limit, 1)
    partitioned = np.argpartition(scores, length - count)[length - count :]
    cutoff = float(scores[partitioned].min())
    # Include ties at the cutoff so ordering stays deterministic by ID.
    return np.flatnonzero(scores >= cutoff).tolist()

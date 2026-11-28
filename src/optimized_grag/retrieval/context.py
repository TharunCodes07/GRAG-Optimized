from __future__ import annotations

import math
import re
from collections.abc import Callable

from src.adapters.storage.vector_store import VectorDocument, VectorSearchResult
from src.g_rag.ranking import ProductionEvidenceRanker
from src.helpers.evidence_format import source_evidence_block
from src.optimized_grag.partitioning.types import CapsuleCandidate
from src.optimized_grag.retrieval.types import BuiltContext, EvidencePath, SourceSnippet

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "both",
    "by",
    "did",
    "do",
    "does",
    "for",
    "from",
    "had",
    "has",
    "have",
    "how",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "this",
    "to",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
}


class OptimizedContextBuilder:
    """Build evidence-first context and expose exactly which sources were rendered."""

    def __init__(
        self,
        *,
        max_chars: int = 12_000,
        snippets_per_capsule: int = 3,
        max_source_snippets: int = 24,
        dense_weight: float = 0.0,
        source_fusion_mode: str = "rrf",
    ) -> None:
        self.max_chars = max_chars
        self.snippets_per_capsule = snippets_per_capsule
        self.max_source_snippets = max_source_snippets
        self.dense_weight = dense_weight
        if source_fusion_mode not in {"rrf", "hybrid_rerank"}:
            raise ValueError("Unknown source_fusion_mode")
        self.source_fusion_mode = source_fusion_mode

    def build(
        self,
        *,
        query: str,
        candidates: list[CapsuleCandidate],
        paths: list[EvidencePath],
        extra_snippets: list[SourceSnippet] | None = None,
        dense_scorer: Callable[[list[str]], dict[str, float]] | None = None,
    ) -> BuiltContext:
        ranked_snippets = self.rank_source_snippets(
            query=query,
            candidates=candidates,
            paths=paths,
            dense_scorer=dense_scorer,
        )
        if extra_snippets:
            # Reciprocal rank fusion uses ranks, avoiding incompatible cosine/lexical scales.
            by_id, scores = {}, {}
            for ranking in (ranked_snippets, extra_snippets):
                for rank, snippet in enumerate(ranking, 1):
                    by_id.setdefault(snippet.id, snippet)
                    scores[snippet.id] = scores.get(snippet.id, 0) + 1 / (60 + rank)
            ranked_snippets = [
                by_id[key] for key in sorted(by_id, key=lambda k: (-scores[k], k))
            ]
            if self.source_fusion_mode == "rrf":
                ranked_snippets = ranked_snippets[: self.max_source_snippets]
        if self.source_fusion_mode == "hybrid_rerank" and (ranked_snippets or extra_snippets):
            # RRF can promote a weak capsule hit simply because it occurs in
            # both lists. Re-score the union in a common query/chunk space,
            # using the same dataset-independent ranker as the baseline.
            by_id = {s.id: s for s in [*ranked_snippets, *(extra_snippets or [])]}
            cosine = dense_scorer(list(by_id)) if dense_scorer else {}
            for snippet in extra_snippets or []:
                cosine.setdefault(snippet.id, snippet.score)
            candidates = [VectorSearchResult(
                document=VectorDocument(id=s.id, vector=[], text=s.text, metadata=s.metadata),
                score=cosine.get(s.id, 0.0),
            ) for s in by_id.values()]
            ranked = ProductionEvidenceRanker().rank_vectors(
                query=query, results=candidates, limit=self.max_source_snippets
            )
            ranked_snippets = [by_id[result.document.id] for result in ranked]
        lines, rendered_snippets, rendered_paths = [], [], []
        used_chars = 0

        def append(block):
            nonlocal used_chars
            size = len(block) + bool(lines)
            if used_chars + size > self.max_chars:
                return False
            lines.append(block)
            used_chars += size
            return True

        # Document evidence goes first; previews/overviews are never evidence.
        for snippet in ranked_snippets:
            block = source_evidence_block(
                snippet.text, source=str(snippet.document_id or snippet.id),
                title=snippet.metadata.get("title"),
            )
            if append(block):
                rendered_snippets.append(snippet)
        rendered_edges = set()
        for path in paths:
            facts = []
            for edge in path.edges:
                if edge.id in rendered_edges:
                    continue
                by_id = {n.id: n for n in path.nodes}
                left = by_id[edge.source_id].properties.get("name") or edge.source_id
                right = by_id[edge.target_id].properties.get("name") or edge.target_id
                facts.append(f"{left} -[{edge.type}]-> {right}")
            if not facts or append("\n".join(facts)):
                rendered_edges.update(e.id for e in path.edges)
                rendered_paths.append(path)
        return BuiltContext(
            text="\n".join(lines),
            source_snippets=rendered_snippets,
            paths=rendered_paths,
        )

    def rank_source_snippets(
        self,
        *,
        query: str,
        candidates: list[CapsuleCandidate],
        paths: list[EvidencePath],
        dense_scorer: Callable[[list[str]], dict[str, float]] | None = None,
    ) -> list[SourceSnippet]:
        """Rank capsule source chunks by dense, lexical, capsule and path evidence.

        With a ``dense_scorer`` (query/chunk cosine from the vector store), the
        semantic similarity of each chunk is fused in; scores are rescaled over
        the candidate chunks because raw cosines occupy a narrow band.
        """
        query_terms = _content_terms(query)
        path_node_ids = {node.id for path in paths for node in path.nodes}
        best_by_id: dict[str, SourceSnippet] = {}

        dense: dict[str, float] = {}
        if dense_scorer is not None and self.dense_weight > 0:
            chunk_ids = list(
                dict.fromkeys(
                    _chunk_id(node)
                    for candidate in candidates
                    for node in candidate.capsule.nodes
                    if node.properties.get("text")
                )
            )
            dense = _rescale(dense_scorer(chunk_ids) if chunk_ids else {})
        dense_weight = self.dense_weight if dense else 0.0
        # Remaining weight keeps the original lexical:capsule:path ratio.
        rest = 1.0 - dense_weight

        for candidate in candidates:
            capsule = candidate.capsule
            # Routed capsule scores are additive fusions already in [0, 1].
            candidate_score = max(0.0, min(1.0, candidate.score))
            for node in capsule.nodes:
                text = node.properties.get("text")
                if not text:
                    continue
                snippet_text = " ".join(str(text).split())
                snippet_terms = _content_terms(snippet_text)
                lexical_score = _cosine_token_overlap(query_terms, snippet_terms)
                path_bonus = 1.0 if node.id in path_node_ids else 0.0
                chunk_id = _chunk_id(node)
                score = dense_weight * dense.get(chunk_id, 0.0) + rest * (
                    0.65 * lexical_score + 0.20 * candidate_score + 0.15 * path_bonus
                )
                document_id_value = node.properties.get("source_document_id")
                document_id = (
                    str(document_id_value) if document_id_value is not None else None
                )
                snippet = SourceSnippet(
                    id=chunk_id,
                    text=snippet_text,
                    score=score,
                    capsule_id=capsule.id,
                    document_id=document_id,
                    chunk_id=chunk_id,
                    metadata={
                        "node_id": node.id,
                        "title": node.properties.get("title"),
                        "url": node.properties.get("url"),
                    },
                )
                existing = best_by_id.get(snippet.id)
                if existing is None or (snippet.score, snippet.capsule_id) > (
                    existing.score,
                    existing.capsule_id,
                ):
                    best_by_id[snippet.id] = snippet

        ranked = sorted(
            best_by_id.values(),
            key=lambda snippet: (-snippet.score, snippet.id, snippet.capsule_id),
        )
        selected: list[SourceSnippet] = []
        per_capsule: dict[str, int] = {}
        for snippet in ranked:
            if per_capsule.get(snippet.capsule_id, 0) >= self.snippets_per_capsule:
                continue
            selected.append(snippet)
            per_capsule[snippet.capsule_id] = per_capsule.get(snippet.capsule_id, 0) + 1
            if len(selected) >= self.max_source_snippets:
                break
        return selected


def _content_terms(text: str) -> set[str]:
    return {
        token for token in _TOKEN_RE.findall(text.lower()) if token not in _STOPWORDS
    }


def _cosine_token_overlap(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / math.sqrt(len(left) * len(right))


def _chunk_id(node) -> str:
    return str(node.properties.get("source_chunk_id") or node.id)


def _rescale(scores: dict[str, float]) -> dict[str, float]:
    if not scores:
        return {}
    low, high = min(scores.values()), max(scores.values())
    if high - low <= 1e-9:
        return {key: max(0.0, min(1.0, value)) for key, value in scores.items()}
    return {key: (value - low) / (high - low) for key, value in scores.items()}

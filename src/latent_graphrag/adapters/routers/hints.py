from __future__ import annotations

from collections import Counter

from latent_graphrag.core.entities import KnowledgeTriple, RouteRequest, RouteResult, SubgraphRef
from latent_graphrag.support.text import normalize_text, relation_hints, topic_entities


class EntityHintRouter:
    """Scores subgraphs by topic/entity overlap only."""

    name = "entity_hint_router"
    version = "entity_hint_router/v1"

    def __init__(self, subgraphs: list[SubgraphRef]) -> None:
        self.subgraphs = subgraphs
        self._entities_by_subgraph = {ref.id: set(ref.node_ids) for ref in subgraphs}
        self._all_entities = {entity for entities in self._entities_by_subgraph.values() for entity in entities}

    def route(self, request: RouteRequest) -> list[RouteResult]:
        topics = request.topic_entities or topic_entities(request.question, self._all_entities)
        question_tokens = set(normalize_text(request.question).split())
        topic_set = set(topics)
        scored: list[RouteResult] = []

        for ref in self.subgraphs:
            entities = self._entities_by_subgraph[ref.id]
            exact_overlap = len(topic_set.intersection(entities))
            lexical_overlap = _lexical_entity_overlap(question_tokens, entities)
            if exact_overlap == 0 and lexical_overlap == 0:
                continue
            score = min(1.0, exact_overlap + 0.15 * lexical_overlap)
            scored.append(
                RouteResult(
                    subgraph_id=ref.id,
                    score=float(score),
                    router_name=self.name,
                    debug={
                        "topic_entities": topics,
                        "exact_overlap": exact_overlap,
                        "lexical_overlap": lexical_overlap,
                    },
                )
            )

        return sorted(scored, key=lambda result: result.score, reverse=True)[: max(request.top_k, 1)]


class RelationHintRouter:
    """Scores subgraphs by relation hints only."""

    name = "relation_hint_router"
    version = "relation_hint_router/v1"

    def __init__(self, subgraphs: list[SubgraphRef], triples: list[KnowledgeTriple]) -> None:
        self.subgraphs = subgraphs
        edge_to_triple = {triple.edge_id: triple for triple in triples}
        self._relations_by_subgraph = {
            ref.id: _relations_for(ref, edge_to_triple)
            for ref in subgraphs
        }
        self._all_relations = {
            relation
            for relations in self._relations_by_subgraph.values()
            for relation in relations
        }

    def route(self, request: RouteRequest) -> list[RouteResult]:
        hints = relation_hints(request.question, self._all_relations)
        if not hints:
            return []
        hint_set = set(hints)
        scored: list[RouteResult] = []

        for ref in self.subgraphs:
            relations = self._relations_by_subgraph[ref.id]
            overlap = len(hint_set.intersection(relations))
            if overlap == 0:
                continue
            score = overlap / max(len(hint_set), 1)
            scored.append(
                RouteResult(
                    subgraph_id=ref.id,
                    score=float(score),
                    router_name=self.name,
                    debug={
                        "relation_hints": hints,
                        "relations": sorted(relations),
                        "relation_overlap": overlap,
                    },
                )
            )

        return sorted(scored, key=lambda result: result.score, reverse=True)[: max(request.top_k, 1)]


def _relations_for(ref: SubgraphRef, edge_to_triple: dict[str, KnowledgeTriple]) -> set[str]:
    relations = set(ref.metadata.get("relations", []))
    if "relation" in ref.metadata:
        relations.add(str(ref.metadata["relation"]))
    for edge_id in ref.edge_ids:
        triple = edge_to_triple.get(edge_id)
        if triple is not None:
            relations.add(triple.relation)
    return relations


def _lexical_entity_overlap(question_tokens: set[str], entities: set[str]) -> int:
    counter: Counter[str] = Counter()
    for entity in entities:
        counter.update(normalize_text(entity).split())
    return sum(1 for token in question_tokens if token in counter)

from __future__ import annotations

from collections import Counter

from latent_graphrag.core.entities import KnowledgeTriple, RouteRequest, RouteResult, SubgraphRef
from latent_graphrag.support.text import normalize_text, relation_hints, topic_entities


class RuleBasedSubgraphRouter:
    """Deterministic baseline router for fixture and small local graphs."""

    name = "rule_based_router"
    version = "rule_based_router/v1"

    def __init__(self, subgraphs: list[SubgraphRef], triples: list[KnowledgeTriple]) -> None:
        self.subgraphs = subgraphs
        self._edge_to_triple = {triple.edge_id: triple for triple in triples}
        self._relations_by_subgraph = {
            ref.id: self._relations_for(ref) for ref in self.subgraphs
        }
        self._entities_by_subgraph = {
            ref.id: set(ref.node_ids) for ref in self.subgraphs
        }

    def route(self, request: RouteRequest) -> list[RouteResult]:
        all_relations = {relation for relations in self._relations_by_subgraph.values() for relation in relations}
        all_entities = {entity for entities in self._entities_by_subgraph.values() for entity in entities}
        hints = relation_hints(request.question, all_relations)
        topics = request.topic_entities or topic_entities(request.question, all_entities)
        question_tokens = set(normalize_text(request.question).split())

        scored: list[RouteResult] = []
        for ref in self.subgraphs:
            relations = self._relations_by_subgraph[ref.id]
            entities = self._entities_by_subgraph[ref.id]
            relation_overlap = len(set(hints).intersection(relations))
            topic_overlap = len(set(topics).intersection(entities))
            lexical_overlap = _lexical_entity_overlap(question_tokens, entities)
            compactness = 1 / max(len(ref.edge_ids), 1)

            score = (
                2.5 * relation_overlap
                + 2.0 * topic_overlap
                + 0.25 * lexical_overlap
                + 0.05 * compactness
            )
            if score <= 0:
                score = 0.01 * compactness

            scored.append(
                RouteResult(
                    subgraph_id=ref.id,
                    score=float(score),
                    router_name=self.name,
                    debug={
                        "relation_hints": hints,
                        "topic_entities": topics,
                        "relations": sorted(relations),
                        "relation_overlap": relation_overlap,
                        "topic_overlap": topic_overlap,
                    },
                )
            )

        ranked = sorted(scored, key=lambda result: result.score, reverse=True)
        return ranked[: max(request.top_k, 1)]

    def _relations_for(self, ref: SubgraphRef) -> set[str]:
        relations = set(ref.metadata.get("relations", []))
        if "relation" in ref.metadata:
            relations.add(str(ref.metadata["relation"]))
        for edge_id in ref.edge_ids:
            triple = self._edge_to_triple.get(edge_id)
            if triple is not None:
                relations.add(triple.relation)
        return relations


def _lexical_entity_overlap(question_tokens: set[str], entities: set[str]) -> int:
    counter: Counter[str] = Counter()
    for entity in entities:
        counter.update(normalize_text(entity).split())
    return sum(1 for token in question_tokens if token in counter)

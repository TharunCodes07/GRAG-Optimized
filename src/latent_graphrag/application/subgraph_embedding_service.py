from __future__ import annotations

import math

from latent_graphrag.core.entities import KnowledgeTriple, SubgraphRef


class SubgraphFeatureEmbeddingService:
    """Graph-space subgraph features from relations and structure."""

    def __init__(self, triples: list[KnowledgeTriple]) -> None:
        self._edge_to_triple = {triple.edge_id: triple for triple in triples}
        self.relations = sorted({triple.relation for triple in triples})
        self._relation_index = {relation: idx for idx, relation in enumerate(self.relations)}

    def embed_subgraphs(self, subgraphs: list[SubgraphRef]) -> dict[str, list[float]]:
        return {ref.id: self.embed_one(ref) for ref in subgraphs}

    def embed_one(self, ref: SubgraphRef) -> list[float]:
        relation_counts = [0.0] * len(self.relations)
        nodes: set[str] = set()
        for edge_id in ref.edge_ids:
            triple = self._edge_to_triple.get(edge_id)
            if triple is None:
                continue
            relation_counts[self._relation_index[triple.relation]] += 1.0
            nodes.update([triple.subject, triple.object])
        relation_total = sum(relation_counts) or 1.0
        relation_features = [count / relation_total for count in relation_counts]
        node_count = len(nodes)
        edge_count = len(ref.edge_ids)
        structural = [
            math.log1p(node_count),
            math.log1p(edge_count),
            edge_count / max(node_count, 1),
            len([count for count in relation_counts if count > 0]) / max(len(relation_counts), 1),
        ]
        return _normalize([*relation_features, *structural])


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if not norm:
        return vector
    return [value / norm for value in vector]

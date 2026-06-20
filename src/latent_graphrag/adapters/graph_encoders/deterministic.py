from __future__ import annotations

import json
import math
from collections.abc import Sequence

from latent_graphrag.core.entities import GraphSnapshot, SubgraphRef


class DeterministicGraphEncoder:
    """Relation-histogram and structural graph-space baseline."""

    name = "deterministic_graph_features"
    version = "deterministic_graph_features/v1"

    def fit(self, graph: GraphSnapshot) -> dict[str, float]:
        self.relations = sorted({triple.relation for triple in graph.triples})
        self._relation_index = {relation: idx for idx, relation in enumerate(self.relations)}
        return {
            "relation_count": float(len(self.relations)),
            "node_count": float(graph.metadata.get("node_count", 0)),
            "edge_count": float(len(graph.triples)),
        }

    def encode_subgraphs(
        self,
        graph: GraphSnapshot,
        subgraphs: Sequence[SubgraphRef],
    ) -> dict[str, list[float]]:
        if not hasattr(self, "_relation_index"):
            self.fit(graph)
        edge_to_triple = {triple.edge_id: triple for triple in graph.triples}
        return {
            ref.id: self._encode_one(ref, edge_to_triple)
            for ref in subgraphs
        }

    def dump(self) -> bytes:
        payload = {
            "name": self.name,
            "version": self.version,
            "relations": getattr(self, "relations", []),
        }
        return json.dumps(payload, sort_keys=True).encode("utf-8")

    def _encode_one(self, ref: SubgraphRef, edge_to_triple: dict) -> list[float]:
        relation_counts = [0.0] * len(self.relations)
        nodes: set[str] = set()
        for edge_id in ref.edge_ids:
            triple = edge_to_triple.get(edge_id)
            if triple is None:
                continue
            relation_counts[self._relation_index[triple.relation]] += 1.0
            nodes.update((triple.subject, triple.object))
        relation_total = sum(relation_counts) or 1.0
        relation_features = [count / relation_total for count in relation_counts]
        node_count = len(nodes)
        edge_count = len(ref.edge_ids)
        structural = [
            math.log1p(node_count),
            math.log1p(edge_count),
            edge_count / max(node_count, 1),
            sum(count > 0 for count in relation_counts) / max(len(relation_counts), 1),
        ]
        return _normalize([*relation_features, *structural])


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    return vector if not norm else [value / norm for value in vector]

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from latent_graphrag.core.entities import GraphSnapshot, KnowledgeTriple, SubgraphRef
from latent_graphrag.support.hashing import edge_set_hash, slugify


class KHopEgoPartitioner:
    name = "k_hop_ego"

    def __init__(
        self,
        hops: int = 1,
        min_edges: int = 1,
        max_edges: int | None = None,
        seed_entities: Iterable[str] | None = None,
    ) -> None:
        self.hops = hops
        self.min_edges = min_edges
        self.max_edges = max_edges
        self.seed_entities = sorted(set(seed_entities)) if seed_entities is not None else None

    def partition(self, graph: GraphSnapshot) -> Iterable[SubgraphRef]:
        adjacency = _build_incident_adjacency(graph.triples)
        entities = self.seed_entities or sorted(adjacency)
        for entity in entities:
            if entity not in adjacency:
                continue
            node_ids, edge_ids = _collect_k_hop(entity, self.hops, adjacency)
            if len(edge_ids) < self.min_edges:
                continue
            if self.max_edges is not None and len(edge_ids) > self.max_edges:
                continue
            edge_hash = edge_set_hash(edge_ids)
            yield SubgraphRef(
                id=f"sg_ego_{slugify(entity)}_{self.hops}hop_{edge_hash}",
                type=f"entity_ego_{self.hops}hop",
                node_ids=sorted(node_ids),
                edge_ids=sorted(edge_ids),
                metadata={
                    "seed_entities": [entity],
                    "hops": self.hops,
                    "graph_snapshot_id": graph.id,
                    "node_count": len(node_ids),
                    "edge_count": len(edge_ids),
                    "edge_hash": edge_hash,
                },
            )


def _build_incident_adjacency(
    triples: list[KnowledgeTriple],
) -> dict[str, list[tuple[str, str]]]:
    adjacency: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for triple in triples:
        adjacency[triple.subject].append((triple.object, triple.edge_id))
        adjacency[triple.object].append((triple.subject, triple.edge_id))
    return adjacency


def _collect_k_hop(
    entity: str,
    hops: int,
    adjacency: dict[str, list[tuple[str, str]]],
) -> tuple[set[str], set[str]]:
    seen_nodes = {entity}
    frontier = {entity}
    edge_ids: set[str] = set()

    for _ in range(max(hops, 0)):
        next_frontier: set[str] = set()
        for node in frontier:
            for neighbor, edge_id in adjacency.get(node, []):
                edge_ids.add(edge_id)
                if neighbor not in seen_nodes:
                    next_frontier.add(neighbor)
        seen_nodes.update(next_frontier)
        frontier = next_frontier
        if not frontier:
            break

    return seen_nodes, edge_ids

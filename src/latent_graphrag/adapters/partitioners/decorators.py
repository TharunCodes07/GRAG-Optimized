from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from latent_graphrag.core.entities import GraphSnapshot, KnowledgeTriple, SubgraphRef
from latent_graphrag.core.ports import SubgraphPartitionerPort
from latent_graphrag.support.hashing import edge_set_hash


class BoundaryExpansionPartitioner:
    name = "boundary_expansion"

    def __init__(self, inner: SubgraphPartitionerPort, hops: int = 1) -> None:
        self.inner = inner
        self.hops = hops
        self.name = f"{inner.name}_boundary_{hops}hop"

    def partition(self, graph: GraphSnapshot) -> Iterable[SubgraphRef]:
        adjacency = _build_incident_adjacency(graph.triples)
        for ref in self.inner.partition(graph):
            node_ids = set(ref.node_ids)
            edge_ids = set(ref.edge_ids)
            frontier = set(ref.node_ids)
            for _ in range(max(self.hops, 0)):
                next_frontier: set[str] = set()
                for node in frontier:
                    for neighbor, edge_id in adjacency.get(node, []):
                        edge_ids.add(edge_id)
                        if neighbor not in node_ids:
                            next_frontier.add(neighbor)
                node_ids.update(next_frontier)
                frontier = next_frontier
                if not frontier:
                    break

            edge_hash = edge_set_hash(edge_ids)
            metadata = {
                **ref.metadata,
                "source_subgraph_id": ref.id,
                "source_type": ref.type,
                "boundary_hops": self.hops,
                "node_count": len(node_ids),
                "edge_count": len(edge_ids),
                "edge_hash": edge_hash,
            }
            yield SubgraphRef(
                id=f"{ref.id}_boundary_{self.hops}hop_{edge_hash}",
                type=f"{ref.type}_boundary_{self.hops}hop",
                node_ids=sorted(node_ids),
                edge_ids=sorted(edge_ids),
                metadata=metadata,
            )


def _build_incident_adjacency(
    triples: list[KnowledgeTriple],
) -> dict[str, list[tuple[str, str]]]:
    adjacency: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for triple in triples:
        adjacency[triple.subject].append((triple.object, triple.edge_id))
        adjacency[triple.object].append((triple.subject, triple.edge_id))
    return adjacency

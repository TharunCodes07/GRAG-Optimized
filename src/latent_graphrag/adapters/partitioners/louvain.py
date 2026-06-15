from __future__ import annotations

from collections.abc import Iterable

import networkx as nx

from latent_graphrag.core.entities import GraphSnapshot, SubgraphRef
from latent_graphrag.support.hashing import edge_set_hash


class LouvainPartitioner:
    name = "louvain"

    def __init__(self, seed: int = 42, min_edges: int = 1) -> None:
        self.seed = seed
        self.min_edges = min_edges

    def partition(self, graph: GraphSnapshot) -> Iterable[SubgraphRef]:
        nx_graph = nx.Graph()
        for triple in graph.triples:
            nx_graph.add_edge(triple.subject, triple.object)

        communities = self._communities(nx_graph)
        for idx, community in enumerate(communities):
            nodes = sorted(community)
            node_set = set(nodes)
            triples = [t for t in graph.triples if t.subject in node_set and t.object in node_set]
            if len(triples) < self.min_edges:
                continue
            edge_ids = [t.edge_id for t in triples]
            relations = sorted({t.relation for t in triples})
            edge_hash = edge_set_hash(edge_ids)
            yield SubgraphRef(
                id=f"sg_louvain_{idx}_{edge_hash}",
                type="louvain_community",
                node_ids=nodes,
                edge_ids=sorted(edge_ids),
                metadata={
                    "community_id": idx,
                    "relations": relations,
                    "graph_snapshot_id": graph.id,
                    "node_count": len(nodes),
                    "edge_count": len(edge_ids),
                    "edge_hash": edge_hash,
                },
            )

    def _communities(self, graph: nx.Graph) -> list[set[str]]:
        if graph.number_of_nodes() == 0:
            return []
        if hasattr(nx.community, "louvain_communities"):
            return [set(c) for c in nx.community.louvain_communities(graph, seed=self.seed)]
        return [set(c) for c in nx.connected_components(graph)]

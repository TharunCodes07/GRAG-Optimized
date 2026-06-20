from __future__ import annotations

from collections import deque
from collections.abc import Iterable

import networkx as nx

from latent_graphrag.core.entities import GraphSnapshot, KnowledgeTriple, Subgraph, SubgraphRef
from latent_graphrag.core.errors import SubgraphNotFoundError
from latent_graphrag.support.hashing import edge_set_hash, slugify


class NetworkXGraphStore:
    """Local graph store for experiments and tests.

    The application layer depends on GraphStorePort, so this adapter can later be
    swapped for Neo4j without changing query or labeling services.
    """

    name = "networkx"

    def __init__(self, snapshot_name: str = "local_graph") -> None:
        self.snapshot_name = snapshot_name
        self._graph = nx.MultiDiGraph()
        self._simple_graph = nx.Graph()
        self._triples: dict[str, KnowledgeTriple] = {}
        self._pair_to_edge_ids: dict[frozenset[str], list[str]] = {}
        self._subgraph_refs: dict[str, SubgraphRef] = {}

    def upsert_triples(self, triples: Iterable[KnowledgeTriple]) -> None:
        for triple in triples:
            self._triples[triple.edge_id] = triple
            self._graph.add_node(triple.subject)
            self._graph.add_node(triple.object)
            self._simple_graph.add_edge(triple.subject, triple.object)
            pair = frozenset((triple.subject, triple.object))
            self._pair_to_edge_ids.setdefault(pair, []).append(triple.edge_id)
            self._graph.add_edge(
                triple.subject,
                triple.object,
                key=triple.edge_id,
                relation=triple.relation,
                triple=triple,
            )

    def snapshot(self) -> GraphSnapshot:
        return GraphSnapshot(
            id=f"graph_snapshot/{self.snapshot_name}/v1+{edge_set_hash(self._triples)}",
            triples=list(self._triples.values()),
            metadata={
                "node_count": self._graph.number_of_nodes(),
                "edge_count": self._graph.number_of_edges(),
                "provider": self.name,
            },
        )

    def save_subgraph_refs(self, refs: Iterable[SubgraphRef]) -> None:
        for ref in refs:
            self._subgraph_refs[ref.id] = ref

    def fetch_subgraph(self, subgraph_id: str) -> Subgraph:
        ref = self._subgraph_refs.get(subgraph_id)
        if ref is None:
            raise SubgraphNotFoundError(f"Unknown subgraph: {subgraph_id}")
        triples = [self._triples[edge_id] for edge_id in ref.edge_ids if edge_id in self._triples]
        return Subgraph(ref=ref, triples=triples)

    def k_hop(self, entity_id: str, hops: int) -> Subgraph:
        if entity_id not in self._graph:
            ref = SubgraphRef(
                id=f"sg_ego_{slugify(entity_id)}_{hops}hop_empty",
                type=f"entity_ego_{hops}hop",
                node_ids=[],
                edge_ids=[],
                metadata={"entity": entity_id, "hops": hops, "missing": True},
            )
            return Subgraph(ref=ref, triples=[])

        node_ids, edge_ids = self._collect_k_hop(entity_id, hops)
        ref = SubgraphRef(
            id=f"sg_ego_{slugify(entity_id)}_{hops}hop_{edge_set_hash(edge_ids)}",
            type=f"entity_ego_{hops}hop",
            node_ids=sorted(node_ids),
            edge_ids=sorted(edge_ids),
            metadata={"entity": entity_id, "hops": hops, "edge_hash": edge_set_hash(edge_ids)},
        )
        triples = [self._triples[edge_id] for edge_id in ref.edge_ids]
        return Subgraph(ref=ref, triples=triples)

    def find_paths(self, source: str, target: str, max_hops: int) -> list[list[KnowledgeTriple]]:
        if source not in self._graph or target not in self._graph or max_hops < 1:
            return []
        shortest = self._shortest_path(source, target, max_hops)
        if shortest:
            return [shortest]

        queue: deque[tuple[str, list[str], set[str]]] = deque([(source, [], {source})])
        paths: list[list[KnowledgeTriple]] = []

        while queue:
            node, edge_path, visited = queue.popleft()
            if len(edge_path) >= max_hops:
                continue

            for neighbor, edge_id in self._incident_edges(node):
                if edge_id in edge_path:
                    continue
                next_path = [*edge_path, edge_id]
                if neighbor == target:
                    paths.append([self._triples[eid] for eid in next_path])
                    continue
                if neighbor not in visited:
                    queue.append((neighbor, next_path, {*visited, neighbor}))

        return sorted(paths, key=len)

    def _shortest_path(self, source: str, target: str, max_hops: int) -> list[KnowledgeTriple]:
        try:
            node_path = nx.shortest_path(self._simple_graph, source, target)
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return []
        if len(node_path) - 1 > max_hops:
            return []
        triples: list[KnowledgeTriple] = []
        for left, right in zip(node_path, node_path[1:]):
            edge_ids = self._pair_to_edge_ids.get(frozenset((left, right)), [])
            if not edge_ids:
                return []
            triples.append(self._triples[edge_ids[0]])
        return triples

    def _collect_k_hop(self, entity_id: str, hops: int) -> tuple[set[str], set[str]]:
        seen_nodes = {entity_id}
        frontier = {entity_id}
        edge_ids: set[str] = set()

        for _ in range(max(hops, 0)):
            next_frontier: set[str] = set()
            for node in frontier:
                for neighbor, edge_id in self._incident_edges(node):
                    edge_ids.add(edge_id)
                    if neighbor not in seen_nodes:
                        next_frontier.add(neighbor)
            seen_nodes.update(next_frontier)
            frontier = next_frontier
            if not frontier:
                break

        return seen_nodes, edge_ids

    def _incident_edges(self, node: str) -> Iterable[tuple[str, str]]:
        for _, dst, key in self._graph.out_edges(node, keys=True):
            yield dst, key
        for src, _, key in self._graph.in_edges(node, keys=True):
            yield src, key

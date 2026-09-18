from collections import deque
from dataclasses import dataclass, replace
from src.optimized_grag.partitioning.hubs import HubProfile
from src.optimized_grag.partitioning.types import CapsuleStats, GraphCapsule
from src.optimized_grag.graph import LocalGraph, graph_density


@dataclass(slots=True)
class CapsuleValidatorConfig:
    max_capsule_nodes: int = 300
    max_capsule_edges: int = 1000
    max_hub_ratio: float = 0.20  # Diagnostic only: deleting hubs breaks facts.
    max_overlap_ratio: float = 0.15
    min_connected_ratio: float = 0.85


class CapsuleValidator:
    def __init__(self, config: CapsuleValidatorConfig | None = None):
        self.config = config or CapsuleValidatorConfig()

    def repair(
        self, graph: LocalGraph, capsule: GraphCapsule, hubs: HubProfile
    ) -> GraphCapsule | None:
        if capsule.anchor_id not in graph.nodes or self.config.max_capsule_nodes < 1:
            return None
        allowed = set(capsule.node_ids) & graph.nodes.keys()
        adjacency = {n: [] for n in allowed}
        for eid in sorted(capsule.edge_ids):
            edge = graph.edges.get(eid)
            if edge and edge.source_id in allowed and edge.target_id in allowed:
                adjacency[edge.source_id].append((edge.target_id, eid))
                adjacency[edge.target_id].append((edge.source_id, eid))
        # Reserve an anchor-rooted spanning tree before adding surplus edges.
        nodes, edges = {capsule.anchor_id}, set()
        queue = deque([capsule.anchor_id])
        while queue:
            node = queue.popleft()
            for neighbor, eid in adjacency.get(node, []):
                if (
                    neighbor in nodes
                    or len(nodes) >= self.config.max_capsule_nodes
                    or len(edges) >= self.config.max_capsule_edges
                ):
                    continue
                nodes.add(neighbor)
                edges.add(eid)
                queue.append(neighbor)
        for eid in sorted(capsule.edge_ids):
            if len(edges) >= self.config.max_capsule_edges:
                break
            edge = graph.edges.get(eid)
            if edge and edge.source_id in nodes and edge.target_id in nodes:
                edges.add(eid)
        boundary = capsule.boundary_node_ids & nodes
        stats = CapsuleStats(
            node_count=len(nodes),
            edge_count=len(edges),
            hub_count=len(nodes & hubs.hub_node_ids),
            density=graph_density(len(nodes), len(edges)),
            connected_component_ratio=1.0,
            overlap_ratio=len(boundary) / len(nodes),
        )
        return replace(
            capsule,
            node_ids=nodes,
            edge_ids=edges,
            nodes=[graph.nodes[n] for n in sorted(nodes)],
            edges=[graph.edges[e] for e in sorted(edges)],
            boundary_node_ids=boundary,
            stats=stats,
            summary="",
            source_document_ids=set(),
            relation_types=set(),
        )

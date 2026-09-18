from collections import defaultdict, deque
from dataclasses import dataclass
from src.optimized_grag.partitioning.hubs import HubProfile
from src.optimized_grag.partitioning.types import GraphCapsule, Region
from src.optimized_grag.graph import LocalGraph


@dataclass(slots=True)
class CapsuleBuilderConfig:
    max_hops: int = 2
    max_capsule_nodes: int = 300
    max_capsule_edges: int = 1000
    max_hub_neighbors: int = 20
    max_overlap_ratio: float = 0.15
    max_capsules_per_region: int = 5


class CapsuleBuilder:
    def __init__(self, config: CapsuleBuilderConfig | None = None):
        self.config = config or CapsuleBuilderConfig()

    def build_for_region(self, graph, region, anchors, hubs):
        return [
            c
            for a in anchors[: self.config.max_capsules_per_region]
            if (c := self.build(graph, region, a, hubs)) is not None
        ]

    def build(
        self,
        graph: LocalGraph,
        region: Region,
        anchor_id: str,
        hubs: HubProfile,
        covered_node_ids: set[str] | None = None,
    ):
        if anchor_id not in graph.nodes or self.config.max_capsule_nodes < 1:
            return None
        nodes, edges, boundary = {anchor_id}, set(), set()
        outside_limit = int(
            self.config.max_capsule_nodes * self.config.max_overlap_ratio
        )
        queue = deque([(anchor_id, 0)])
        while (
            queue
            and len(nodes) < self.config.max_capsule_nodes
            and len(edges) < self.config.max_capsule_edges
        ):
            node, depth = queue.popleft()
            if depth >= self.config.max_hops:
                continue
            neighbors = self._ranked_neighbors(
                graph, node, region.node_ids, hubs, covered_node_ids
            )
            if hubs.is_hub(node):
                neighbors = neighbors[: self.config.max_hub_neighbors]
            for _, neighbor, eid in neighbors:
                if (
                    len(nodes) >= self.config.max_capsule_nodes
                    or len(edges) >= self.config.max_capsule_edges
                ):
                    break
                outside = neighbor not in region.node_ids
                if outside and neighbor not in nodes and len(boundary) >= outside_limit:
                    continue
                edges.add(eid)
                if neighbor not in nodes:
                    nodes.add(neighbor)
                    if outside:
                        boundary.add(neighbor)
                    queue.append((neighbor, depth + 1))
        # Complete available internal facts after preserving the spanning tree.
        for node in sorted(nodes):
            for neighbor, edge in graph.neighbors(node):
                if len(edges) >= self.config.max_capsule_edges:
                    break
                if neighbor in nodes:
                    edges.add(edge.id)
        return GraphCapsule(
            id=f"capsule:{region.id}:{anchor_id}",
            anchor_id=anchor_id,
            region_id=region.id,
            node_ids=nodes,
            edge_ids=edges,
            nodes=[graph.nodes[n] for n in sorted(nodes)],
            edges=[graph.edges[e] for e in sorted(edges)],
            level=region.level,
            boundary_node_ids=boundary,
            metadata={"partition_method": "bridge_coverage_v6"},
        )

    def _ranked_neighbors(
        self, graph, node_id, region_nodes, hubs, covered_node_ids=None
    ):
        # Round-robin relation/direction groups prevents ubiquitous relations
        # from consuming the whole fan-out. No fictitious frequency/source score.
        groups = defaultdict(list)
        for neighbor, edge in graph.neighbors(node_id):
            groups[(edge.type, edge.source_id == node_id)].append((neighbor, edge.id))
        for group in groups.values():
            group.sort(
                key=lambda item: (
                    item[0] in (covered_node_ids or ()),
                    item[0] not in region_nodes,
                    -hubs.betweenness.get(item[0], 0),
                    hubs.degrees.get(item[0], 0),
                    item,
                )
            )
        ranked = []
        queues = [deque(groups[k]) for k in sorted(groups)]
        while queues:
            active = []
            for queue in queues:
                neighbor, eid = queue.popleft()
                ranked.append((0.0, neighbor, eid))
                if queue:
                    active.append(queue)
            queues = active
        return ranked

    def _boundary_overlap(self, graph, node_ids, region_nodes, hubs):
        budget = int(len(node_ids) * self.config.max_overlap_ratio)
        if self.config.max_overlap_ratio > 0:
            budget = max(1, budget)
        candidates = {
            n
            for node in node_ids
            for n, _ in graph.neighbors(node)
            if n not in node_ids
        }
        return set(
            sorted(
                candidates,
                key=lambda n: (n in region_nodes, -hubs.betweenness.get(n, 0), n),
            )[:budget]
        )

from __future__ import annotations
from collections import deque
from dataclasses import dataclass
from src.optimized_grag.partitioning.types import Region
from src.optimized_grag.graph import LocalGraph


@dataclass(slots=True)
class RegionPartitionerConfig:
    max_region_nodes: int = 1000


class RegionPartitioner:
    """Custom bounded connected growth. Cut edges are preserved as portals."""

    def __init__(self, config: RegionPartitionerConfig | None = None):
        self.config = config or RegionPartitionerConfig()
        if self.config.max_region_nodes < 1:
            raise ValueError("max_region_nodes must be positive")

    def partition(self, graph: LocalGraph) -> list[Region]:
        adjacency = {n: {v for v, _ in graph.neighbors(n)} - {n} for n in graph.nodes}
        degrees = {n: len(v) for n, v in adjacency.items()}
        remaining = set(graph.nodes)
        live_neighbors = dict(degrees)
        regions = []
        cap = self.config.max_region_nodes

        def claim(node):
            remaining.remove(node)
            for neighbor in adjacency[node]:
                live_neighbors[neighbor] -= 1

        for seed in sorted(remaining, key=lambda n: (-degrees[n], n)):
            if seed not in remaining:
                continue
            members = {seed}
            claim(seed)
            bridges = 0
            queue = deque([seed])
            while queue and len(members) < cap:
                node = queue.popleft()
                neighbors = sorted(
                    adjacency[node] - members,
                    key=lambda n: (n not in remaining, -live_neighbors[n], n),
                )
                for neighbor in neighbors:
                    if len(members) >= cap:
                        break
                    if neighbor in remaining:
                        claim(neighbor)
                    elif (
                        live_neighbors[neighbor] > 0
                        and bridges < max(1, cap // 10)
                        and len(members) + 1 < cap
                    ):
                        # Reuse a boundary connector so its unassigned leaves do
                        # not each become a disconnected singleton region.
                        bridges += 1
                    else:
                        continue
                    members.add(neighbor)
                    queue.append(neighbor)
            regions.append(Region(id=f"region:{len(regions)}", node_ids=members))
        return regions

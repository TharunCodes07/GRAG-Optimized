from dataclasses import dataclass
from src.optimized_grag.partitioning.hubs import HubProfile
from src.optimized_grag.partitioning.types import Region
from src.optimized_grag.graph import LocalGraph


@dataclass(slots=True)
class AnchorSelectorConfig:
    anchors_per_region: int = 5
    strategy: str = "betweenness_coverage"


class AnchorSelector:
    def __init__(self, config: AnchorSelectorConfig | None = None):
        self.config = config or AnchorSelectorConfig()

    def select(self, graph: LocalGraph, region: Region, hubs: HubProfile) -> list[str]:
        neighborhoods = {
            n: {v for v, _ in graph.neighbors(n)} | {n} for n in region.node_ids
        }
        selected, covered = [], set()
        remaining = set(region.node_ids)
        while remaining and len(selected) < self.config.anchors_per_region:
            if self.config.strategy == "degree":
                anchor = min(remaining, key=lambda n: (-hubs.degrees[n], n))
            else:
                # First select a connector, then maximize marginal coverage.
                anchor = min(
                    remaining,
                    key=lambda n: (
                        -(
                            len(neighborhoods[n] - covered)
                            if selected
                            else hubs.betweenness.get(n, 0.0)
                        ),
                        -hubs.betweenness.get(n, 0.0),
                        -len(neighborhoods[n] - region.node_ids),
                        n,
                    ),
                )
            selected.append(anchor)
            covered.update(neighborhoods[anchor])
            remaining.remove(anchor)
        return selected

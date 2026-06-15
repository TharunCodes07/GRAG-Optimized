from __future__ import annotations

from collections import defaultdict

from latent_graphrag.core.entities import RouteRequest, RouteResult
from latent_graphrag.core.ports import RouterPort


class HybridRouter:
    name = "hybrid_router"
    version = "v1"

    def __init__(self, routers: list[tuple[RouterPort, float]]) -> None:
        self.routers = routers

    def route(self, request: RouteRequest) -> list[RouteResult]:
        scores: dict[str, float] = defaultdict(float)
        debug: dict[str, dict] = defaultdict(dict)

        for router, weight in self.routers:
            for hit in router.route(request):
                scores[hit.subgraph_id] += weight * hit.score
                debug[hit.subgraph_id][router.name] = hit.score

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[: request.top_k]
        return [
            RouteResult(subgraph_id=sg_id, score=score, router_name=self.name, debug=debug[sg_id])
            for sg_id, score in ranked
        ]

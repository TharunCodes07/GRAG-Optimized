from __future__ import annotations

from latent_graphrag.core.entities import RouteRequest, RouteResult
from latent_graphrag.core.ports import VectorStorePort


class VectorSimilarityRouter:
    name = "vector_similarity_router"
    version = "vector_similarity_router/v1"

    def __init__(self, vector_store: VectorStorePort, collection: str) -> None:
        self.vector_store = vector_store
        self.collection = collection

    def route(self, request: RouteRequest) -> list[RouteResult]:
        hits = self.vector_store.search(
            self.collection,
            request.question_embedding,
            top_k=max(request.top_k, 1),
            filters=request.filters or None,
        )
        results: list[RouteResult] = []
        for hit in hits:
            payload = hit.get("payload", {})
            subgraph_id = payload.get("subgraph_id") or payload.get("id")
            if not subgraph_id:
                continue
            results.append(
                RouteResult(
                    subgraph_id=str(subgraph_id),
                    score=float(hit.get("score", 0.0)),
                    router_name=self.name,
                    debug={"collection": self.collection, "payload": payload},
                )
            )
        return results

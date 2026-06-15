from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Any

from latent_graphrag.core.entities import AnswerEvidence, RouteRequest, RouteResult
from latent_graphrag.core.ports import AnswerGeneratorPort, GraphStorePort, RouterPort, TextEmbedderPort


@dataclass
class QueryResponse:
    answer: AnswerEvidence
    routes: list[RouteResult]
    latency_ms: float
    debug: dict[str, Any]


class QueryService:
    """Runtime use case. Depends only on ports, not concrete providers."""

    def __init__(
        self,
        embedder: TextEmbedderPort,
        router: RouterPort,
        graph_store: GraphStorePort,
        answerer: AnswerGeneratorPort,
    ) -> None:
        self.embedder = embedder
        self.router = router
        self.graph_store = graph_store
        self.answerer = answerer

    def ask(self, question: str, top_k: int = 3, topic_entities: list[str] | None = None) -> QueryResponse:
        started = perf_counter()
        if not question.strip():
            raise ValueError("question must not be empty")
        top_k = max(top_k, 1)

        vector = self.embedder.embed([question])[0]
        request = RouteRequest(
            question=question,
            question_embedding=vector,
            top_k=top_k,
            topic_entities=topic_entities or [],
        )
        routes = self.router.route(request)
        subgraphs = [self.graph_store.fetch_subgraph(r.subgraph_id) for r in routes]
        answer = self.answerer.answer(question, subgraphs)
        latency_ms = (perf_counter() - started) * 1000
        debug = {
            "embedder": getattr(self.embedder, "version", self.embedder.name),
            "router": getattr(self.router, "version", self.router.name),
            "graph_store": self.graph_store.name,
            "answerer": getattr(self.answerer, "version", self.answerer.name),
            "latency_ms": latency_ms,
        }
        return QueryResponse(answer=answer, routes=routes, latency_ms=latency_ms, debug=debug)

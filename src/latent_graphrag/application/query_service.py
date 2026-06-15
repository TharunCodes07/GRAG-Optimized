from __future__ import annotations

from dataclasses import dataclass

from latent_graphrag.core.entities import AnswerEvidence, RouteRequest
from latent_graphrag.core.ports import AnswerGeneratorPort, GraphStorePort, RouterPort, TextEmbedderPort


@dataclass
class QueryResponse:
    answer: AnswerEvidence
    routes: list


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

    def ask(self, question: str, top_k: int = 3) -> QueryResponse:
        vector = self.embedder.embed([question])[0]
        request = RouteRequest(question=question, question_embedding=vector, top_k=top_k)
        routes = self.router.route(request)
        subgraphs = [self.graph_store.fetch_subgraph(r.subgraph_id) for r in routes]
        answer = self.answerer.answer(question, subgraphs)
        return QueryResponse(answer=answer, routes=routes)

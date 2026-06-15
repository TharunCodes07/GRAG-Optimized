from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from latent_graphrag.core.entities import KnowledgeTriple
from latent_graphrag.core.errors import LatentGraphRagError
from latent_graphrag.infra.runtime import RuntimeContainer, build_runtime


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=3, ge=1, le=20)
    mode: str = "latent_router"
    debug: bool = True


class QueryResponse(BaseModel):
    answer: str
    confidence: float
    evidence: list[tuple[str, str, str]]
    subgraphs: list[dict[str, Any]]
    debug: dict[str, Any] = Field(default_factory=dict)


def create_app(runtime: RuntimeContainer | None = None) -> FastAPI:
    app = FastAPI(title="Latent Subgraph Router GraphRAG", version="0.1.0")
    app.state.runtime = runtime or build_runtime()

    @app.get("/api/v1/health")
    def health() -> dict[str, Any]:
        current: RuntimeContainer = app.state.runtime
        return {
            "status": "ok",
            "graph_snapshot_id": current.graph_snapshot.id,
            "subgraph_count": len(current.subgraphs),
            "question_count": len(current.questions),
        }

    @app.post("/api/v1/query", response_model=QueryResponse)
    def query(payload: QueryRequest) -> QueryResponse:
        try:
            response = app.state.runtime.query_service.ask(payload.question, top_k=payload.top_k)
        except (LatentGraphRagError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return QueryResponse(
            answer=response.answer.answer,
            confidence=response.answer.confidence,
            evidence=[_triple_tuple(triple) for triple in response.answer.triples],
            subgraphs=[
                {
                    "id": route.subgraph_id,
                    "score": route.score,
                    "router": route.router_name,
                    "debug": route.debug if payload.debug else {},
                }
                for route in response.routes
            ],
            debug=response.debug if payload.debug else {},
        )

    @app.get("/api/v1/subgraphs/{subgraph_id}")
    def subgraph(subgraph_id: str) -> dict[str, Any]:
        try:
            value = app.state.runtime.graph_store.fetch_subgraph(subgraph_id)
        except LatentGraphRagError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {
            "id": value.ref.id,
            "type": value.ref.type,
            "metadata": value.ref.metadata,
            "nodes": value.ref.node_ids,
            "triples": [_triple_tuple(triple) for triple in value.triples],
        }

    return app


def _triple_tuple(triple: KnowledgeTriple) -> tuple[str, str, str]:
    return (triple.subject, triple.relation, triple.object)


app = create_app()

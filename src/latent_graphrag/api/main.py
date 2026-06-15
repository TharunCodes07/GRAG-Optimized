from __future__ import annotations

import os
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from latent_graphrag.core.entities import KnowledgeTriple
from latent_graphrag.core.errors import LatentGraphRagError
from latent_graphrag.infra.config_loader import load_config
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
    app.state.runtime = runtime or _runtime_from_env()
    app.state.metrics = {"query_total": 0, "query_errors_total": 0, "last_query_latency_ms": 0.0}

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or f"req_{uuid.uuid4().hex}"
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["x-request-id"] = request_id
        return response

    @app.get("/api/v1/health")
    def health() -> dict[str, Any]:
        current: RuntimeContainer = app.state.runtime
        return {
            "status": "ok",
            "graph_snapshot_id": current.graph_snapshot.id,
            "subgraph_count": len(current.subgraphs),
            "question_count": len(current.questions),
        }

    @app.get("/api/v1/metrics", response_class=PlainTextResponse)
    def metrics() -> str:
        values = app.state.metrics
        return "\n".join(
            [
                f"graphrag_query_total {values['query_total']}",
                f"graphrag_query_errors_total {values['query_errors_total']}",
                f"graphrag_last_query_latency_ms {values['last_query_latency_ms']}",
                "",
            ]
        )

    @app.post("/api/v1/query", response_model=QueryResponse)
    def query(payload: QueryRequest, request: Request) -> QueryResponse:
        app.state.metrics["query_total"] += 1
        try:
            response = app.state.runtime.query_service.ask(payload.question, top_k=payload.top_k)
        except (LatentGraphRagError, ValueError) as exc:
            app.state.metrics["query_errors_total"] += 1
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        app.state.metrics["last_query_latency_ms"] = response.latency_ms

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
            debug={**response.debug, "request_id": request.state.request_id} if payload.debug else {},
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


def _runtime_from_env() -> RuntimeContainer:
    config_path = os.getenv("LATENT_GRAPHRAG_CONFIG")
    if not config_path:
        return build_runtime()
    return build_runtime(load_config(config_path))


app = create_app()

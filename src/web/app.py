from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

from dotenv import load_dotenv

from src.web.service import StudioService
from src.web.service import ROOT
from src.web.providers import discover, discover_all

load_dotenv(ROOT / ".env")


class HistoryMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=6000)


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=1200)
    mode: Literal["demo", "research"] = "demo"
    generate: bool = True
    provider: Literal["ollama", "groq", "gemini"] = "ollama"
    model: str = Field(default="", max_length=200, pattern=r"^[a-zA-Z0-9._:/-]*$")
    api_key: SecretStr | None = None
    history: list[HistoryMessage] = Field(default_factory=list, max_length=12)
    scope: Literal["capsules_with_portals", "capsules"] = "capsules_with_portals"

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Enter a question with at least 3 characters")
        return value

    @model_validator(mode="after")
    def bound_history(self):
        if sum(len(item.content) for item in self.history) > 24000:
            raise ValueError("Conversation history exceeds 24,000 characters")
        if self.api_key and len(self.api_key.get_secret_value()) > 1000:
            raise ValueError("API key is too long")
        return self


class DiscoverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    api_key: SecretStr | None = None


def create_app(service: StudioService | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.studio = service or StudioService()
        yield
        application.state.studio.close()

    application = FastAPI(title="MetaQA Studio", version="1.0.0", lifespan=lifespan,
                          description="Local demo and research API for this repository's MetaQA pipelines.")
    application.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
                               allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])

    @application.get("/api/health")
    def health(request: Request):
        return request.app.state.studio.health()

    @application.get("/api/catalog")
    def catalog(request: Request):
        return request.app.state.studio.catalog()

    @application.get("/api/providers")
    def providers():
        return {"providers": discover_all()}

    @application.post("/api/providers/{provider}/models")
    def models(provider: Literal["ollama", "groq", "gemini"], body: DiscoverRequest):
        return discover(provider, body.api_key.get_secret_value() if body.api_key else None)

    @application.get("/api/benchmarks")
    def benchmarks(request: Request, hop: int | None = Query(default=None, ge=1, le=3)):
        data = request.app.state.studio.catalog()
        return {"provenance": data["provenance"], "benchmarks": [row for row in data["benchmarks"] if hop is None or row["hop"] == hop]}

    @application.post("/api/runs", status_code=202)
    def run(body: RunRequest, request: Request):
        try:
            return request.app.state.studio.submit(body)
        except OverflowError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc

    @application.get("/api/runs/{job_id}")
    def get_run(job_id: str, request: Request):
        try:
            return request.app.state.studio.get_job(job_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Run not found in this server session") from exc

    @application.delete("/api/runs/{job_id}")
    def cancel_run(job_id: str, request: Request):
        try:
            return request.app.state.studio.cancel(job_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Run not found") from exc

    return application


app = create_app()

from __future__ import annotations

from typing import Any, Iterable, Protocol, Sequence

from latent_graphrag.core.entities import (
    AnswerEvidence,
    GraphSnapshot,
    KnowledgeTriple,
    QuestionExample,
    RouteRequest,
    RouteResult,
    Subgraph,
    SubgraphRef,
)
from latent_graphrag.core.versioning import ArtifactManifest


class DatasetPort(Protocol):
    name: str
    version: str
    def triples(self) -> Iterable[KnowledgeTriple]: ...
    def questions(self, split: str) -> Iterable[QuestionExample]: ...


class GraphStorePort(Protocol):
    name: str
    def upsert_triples(self, triples: Iterable[KnowledgeTriple]) -> None: ...
    def snapshot(self) -> GraphSnapshot: ...
    def fetch_subgraph(self, subgraph_id: str) -> Subgraph: ...
    def save_subgraph_refs(self, refs: Iterable[SubgraphRef]) -> None: ...
    def k_hop(self, entity_id: str, hops: int) -> Subgraph: ...
    def find_paths(self, source: str, target: str, max_hops: int) -> list[list[KnowledgeTriple]]: ...


class SubgraphPartitionerPort(Protocol):
    name: str
    def partition(self, graph: GraphSnapshot) -> Iterable[SubgraphRef]: ...


class TextEmbedderPort(Protocol):
    name: str
    version: str
    @property
    def dimension(self) -> int: ...
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class GraphEncoderPort(Protocol):
    name: str
    version: str
    def fit(self, graph: GraphSnapshot) -> dict[str, float]: ...
    def encode_subgraphs(
        self,
        graph: GraphSnapshot,
        subgraphs: Sequence[SubgraphRef],
    ) -> dict[str, list[float]]: ...
    def dump(self) -> bytes: ...


class RouterPort(Protocol):
    name: str
    version: str
    def route(self, request: RouteRequest) -> list[RouteResult]: ...


class VectorStorePort(Protocol):
    name: str
    def upsert(self, collection: str, vectors: list[list[float]], payloads: list[dict[str, Any]]) -> None: ...
    def search(self, collection: str, vector: list[float], top_k: int, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]: ...


class AnswerGeneratorPort(Protocol):
    name: str
    version: str
    def answer(self, question: str, subgraphs: Sequence[Subgraph]) -> AnswerEvidence: ...


class CachePort(Protocol):
    name: str
    def get(self, key: str) -> Any | None: ...
    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None: ...
    def delete(self, key: str) -> None: ...


class ArtifactStorePort(Protocol):
    name: str
    def write_json(self, artifact_type: str, name: str, payload: Any, metadata: dict[str, Any] | None = None) -> ArtifactManifest: ...
    def read_json(self, manifest: ArtifactManifest) -> Any: ...
    def write_bytes(self, artifact_type: str, name: str, payload: bytes, metadata: dict[str, Any] | None = None) -> ArtifactManifest: ...
    def read_bytes(self, manifest: ArtifactManifest) -> bytes: ...
    def find_by_signature(self, signature: str) -> ArtifactManifest | None: ...


class ModelRegistryPort(Protocol):
    name: str
    def register(self, manifest: ArtifactManifest, stage: str = "candidate") -> None: ...
    def get_active(self, model_name: str) -> ArtifactManifest | None: ...
    def promote(self, artifact_id: str, stage: str = "production") -> None: ...

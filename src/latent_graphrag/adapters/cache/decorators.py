from __future__ import annotations

from typing import Sequence

from latent_graphrag.core.entities import RouteRequest, RouteResult, Subgraph
from latent_graphrag.core.ports import CachePort, GraphStorePort, RouterPort, TextEmbedderPort
from latent_graphrag.core.versioning import CacheKeyBuilder


class CachedTextEmbedder:
    """Cache per-text embeddings while preserving output order."""

    def __init__(self, inner: TextEmbedderPort, cache: CachePort, ttl_seconds: int = 86400) -> None:
        self.inner = inner
        self.cache = cache
        self.ttl_seconds = ttl_seconds
        self.name = f"cached_{inner.name}"
        self.version = inner.version

    @property
    def dimension(self) -> int:
        return self.inner.dimension

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        results: list[list[float] | None] = [None] * len(texts)
        misses: list[tuple[int, str, str]] = []

        for idx, text in enumerate(texts):
            key = CacheKeyBuilder.question_embedding(self.version, text.strip().lower())
            cached = self.cache.get(key)
            if cached is None:
                misses.append((idx, text, key))
            else:
                results[idx] = cached

        if misses:
            vectors = self.inner.embed([m[1] for m in misses])
            if len(vectors) != len(misses):
                raise ValueError("cached embedder inner provider returned the wrong number of vectors")
            for (idx, _text, key), vector in zip(misses, vectors):
                self.cache.set(key, vector, ttl_seconds=self.ttl_seconds)
                results[idx] = vector

        if any(result is None for result in results):
            raise ValueError("cached embedder failed to fill all requested embeddings")
        return [result for result in results if result is not None]


class CachedGraphStore:
    """Cache read-heavy graph operations. Writes pass through and should invalidate externally."""

    def __init__(self, inner: GraphStorePort, cache: CachePort, graph_snapshot_id: str, registry_id: str) -> None:
        self.inner = inner
        self.cache = cache
        self.graph_snapshot_id = graph_snapshot_id
        self.registry_id = registry_id
        self.name = f"cached_{inner.name}"

    def __getattr__(self, name: str):
        return getattr(self.inner, name)

    def fetch_subgraph(self, subgraph_id: str) -> Subgraph:
        key = CacheKeyBuilder.subgraph(self.graph_snapshot_id, self.registry_id, subgraph_id)
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        value = self.inner.fetch_subgraph(subgraph_id)
        self.cache.set(key, value, ttl_seconds=3600)
        return value


class CachedRouter:
    def __init__(
        self,
        inner: RouterPort,
        cache: CachePort,
        embedder_version: str,
        graph_snapshot_id: str,
        registry_id: str,
        ttl_seconds: int = 300,
    ) -> None:
        self.inner = inner
        self.cache = cache
        self.embedder_version = embedder_version
        self.graph_snapshot_id = graph_snapshot_id
        self.registry_id = registry_id
        self.ttl_seconds = ttl_seconds
        self.name = f"cached_{inner.name}"
        self.version = inner.version

    def route(self, request: RouteRequest) -> list[RouteResult]:
        key = CacheKeyBuilder.route(
            router_version=self.version,
            embedder_version=self.embedder_version,
            graph_snapshot_id=self.graph_snapshot_id,
            subgraph_registry_id=self.registry_id,
            normalized_question=request.question.strip().lower(),
            top_k=request.top_k,
            topic_entities=request.topic_entities,
            filters=request.filters,
        )
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        value = self.inner.route(request)
        self.cache.set(key, value, ttl_seconds=self.ttl_seconds)
        return value

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from latent_graphrag.core.errors import ProviderUnavailableError


class ProviderFactory:
    """Registry-based provider creation.

    Keeps application services independent from concrete adapters.
    """

    def __init__(self) -> None:
        self._providers: dict[tuple[str, str], Callable[[dict[str, Any]], Any]] = {}

    def register(self, kind: str, name: str, builder: Callable[[dict[str, Any]], Any]) -> None:
        self._providers[(kind, name)] = builder

    def create(self, kind: str, cfg: dict[str, Any]) -> Any:
        provider_name = cfg.get("provider")
        key = (kind, provider_name)
        if key not in self._providers:
            available = sorted(name for k, name in self._providers if k == kind)
            raise ProviderUnavailableError(f"No provider registered for {kind}={provider_name}. Available: {available}")
        return self._providers[key](cfg)


def build_default_factory() -> ProviderFactory:
    from latent_graphrag.adapters.artifacts.local_artifact_store import LocalArtifactStore
    from latent_graphrag.adapters.cache.in_memory_cache import InMemoryCache
    from latent_graphrag.adapters.cache.redis_cache import RedisCache
    from latent_graphrag.adapters.datasets.fixture import TinyFixtureDatasetAdapter
    from latent_graphrag.adapters.datasets.metaqa import MetaQADatasetAdapter
    from latent_graphrag.adapters.embeddings.hashing import HashingTextEmbedder
    from latent_graphrag.adapters.embeddings.openai import OpenAICompatibleEmbedder
    from latent_graphrag.adapters.embeddings.sentence_transformers import SentenceTransformerEmbedder
    from latent_graphrag.adapters.graph_encoders.deterministic import DeterministicGraphEncoder
    from latent_graphrag.adapters.graph_stores.networkx_store import NetworkXGraphStore
    from latent_graphrag.adapters.graph_stores.neo4j_store import Neo4jGraphStore
    from latent_graphrag.adapters.llm.no_llm_answerer import NoLLMAnswerer
    from latent_graphrag.adapters.llm.openai_responses_answerer import OpenAIResponsesAnswerer
    from latent_graphrag.adapters.registries.json_model_registry import JsonModelRegistry
    from latent_graphrag.adapters.vector_store.in_memory import InMemoryVectorStore
    from latent_graphrag.adapters.vector_store.faiss_store import FaissVectorStore
    from latent_graphrag.adapters.vector_store.qdrant_store import QdrantVectorStore

    factory = ProviderFactory()
    factory.register("dataset", "fixture", lambda _cfg: TinyFixtureDatasetAdapter())
    factory.register(
        "dataset",
        "metaqa",
        lambda cfg: MetaQADatasetAdapter(
            cfg.get("path", "data/raw/metaqa"),
            component=cfg.get("component", "vanilla"),
            hop_counts=cfg.get("hop_counts"),
            max_questions_per_split=cfg.get("max_questions_per_split"),
        ),
    )
    factory.register("graph_store", "networkx", lambda cfg: NetworkXGraphStore(cfg.get("snapshot_name", "local_graph")))
    factory.register(
        "graph_store",
        "neo4j",
        lambda cfg: Neo4jGraphStore(
            uri=cfg.get("uri", "bolt://localhost:7687"),
            username=cfg.get("username", os.getenv("NEO4J_USERNAME", "neo4j")),
            password=cfg.get("password", os.getenv("NEO4J_PASSWORD", "password")),
            database=cfg.get("database"),
            snapshot_name=cfg.get("snapshot_name", "neo4j_graph"),
        ),
    )
    factory.register("vector_store", "in_memory", lambda _cfg: InMemoryVectorStore())
    factory.register("vector_store", "faiss", lambda cfg: FaissVectorStore(cfg.get("root", "artifacts/vector_indexes")))
    factory.register("vector_store", "qdrant", lambda cfg: QdrantVectorStore(cfg.get("url", "http://localhost:6333")))
    factory.register("embedder", "hashing", lambda cfg: HashingTextEmbedder(cfg.get("dimension", 64), cfg.get("normalize", True)))
    factory.register(
        "embedder",
        "openai",
        lambda cfg: OpenAICompatibleEmbedder(
            model_name=cfg.get("model_name", "text-embedding-3-small"),
            api_key=cfg.get("api_key"),
            api_key_env=cfg.get("api_key_env", "OPENAI_API_KEY"),
            base_url=cfg.get("base_url", "https://api.openai.com/v1"),
            dimensions=cfg.get("dimensions"),
            timeout_seconds=float(cfg.get("timeout_seconds", 60.0)),
        ),
    )
    factory.register("embedder", "openai_compatible", lambda cfg: factory.create("embedder", {**cfg, "provider": "openai"}))
    factory.register(
        "embedder",
        "sentence_transformers",
        lambda cfg: SentenceTransformerEmbedder(
            cfg["model_name"],
            model_revision=cfg.get("model_revision"),
            normalize=cfg.get("normalize", True),
        ),
    )
    factory.register("answerer", "no_llm", lambda _cfg: NoLLMAnswerer())
    factory.register(
        "answerer",
        "openai_responses",
        lambda cfg: OpenAIResponsesAnswerer(
            model_name=cfg.get("model_name", "gpt-5-mini"),
            api_key=cfg.get("api_key"),
            api_key_env=cfg.get("api_key_env", "OPENAI_API_KEY"),
            base_url=cfg.get("base_url", "https://api.openai.com/v1"),
            timeout_seconds=float(cfg.get("timeout_seconds", 60.0)),
        ),
    )
    factory.register("cache", "in_memory", lambda _cfg: InMemoryCache())
    factory.register("cache", "redis", lambda cfg: RedisCache(cfg.get("url", "redis://localhost:6379/0")))
    factory.register("graph_encoder", "deterministic", lambda _cfg: DeterministicGraphEncoder())
    factory.register("graph_encoder", "relation_features", lambda _cfg: DeterministicGraphEncoder())
    factory.register("graph_encoder", "rgcn", _build_rgcn_graph_encoder)
    factory.register("graph_encoder", "rgcn_gae", _build_rgcn_graph_encoder)
    factory.register("artifact_store", "local", lambda cfg: LocalArtifactStore(cfg.get("root", "artifacts")))
    factory.register("model_registry", "json", lambda cfg: JsonModelRegistry(cfg.get("path", "artifacts/registry/model_registry.json")))
    return factory


def _build_rgcn_graph_encoder(cfg: dict[str, Any]):
    from latent_graphrag.adapters.graph_encoders.rgcn import RGCNConfig, RGCNGraphEncoder

    return RGCNGraphEncoder(
        RGCNConfig(
            embedding_dim=int(cfg.get("embedding_dim", 64)),
            hidden_dim=int(cfg.get("hidden_dim", cfg.get("embedding_dim", 64))),
            dropout=float(cfg.get("dropout", 0.1)),
            epochs=int(cfg.get("epochs", 10)),
            learning_rate=float(cfg.get("learning_rate", 1e-3)),
            weight_decay=float(cfg.get("weight_decay", 0.0)),
            negative_samples_per_positive=int(cfg.get("negative_samples_per_positive", 1)),
            max_edges_per_epoch=cfg.get("max_edges_per_epoch", 50_000),
            seed=int(cfg.get("seed", 42)),
            device=cfg.get("device", "auto"),
        )
    )

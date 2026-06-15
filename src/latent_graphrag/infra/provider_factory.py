from __future__ import annotations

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
    from latent_graphrag.adapters.datasets.fixture import TinyFixtureDatasetAdapter
    from latent_graphrag.adapters.datasets.metaqa import MetaQADatasetAdapter
    from latent_graphrag.adapters.embeddings.hashing import HashingTextEmbedder
    from latent_graphrag.adapters.embeddings.sentence_transformers import SentenceTransformerEmbedder
    from latent_graphrag.adapters.graph_stores.networkx_store import NetworkXGraphStore
    from latent_graphrag.adapters.llm.no_llm_answerer import NoLLMAnswerer
    from latent_graphrag.adapters.registries.json_model_registry import JsonModelRegistry
    from latent_graphrag.adapters.vector_store.in_memory import InMemoryVectorStore

    factory = ProviderFactory()
    factory.register("dataset", "fixture", lambda _cfg: TinyFixtureDatasetAdapter())
    factory.register("dataset", "metaqa", lambda cfg: MetaQADatasetAdapter(cfg.get("path", "data/raw/metaqa")))
    factory.register("graph_store", "networkx", lambda cfg: NetworkXGraphStore(cfg.get("snapshot_name", "local_graph")))
    factory.register("vector_store", "in_memory", lambda _cfg: InMemoryVectorStore())
    factory.register("vector_store", "faiss", lambda _cfg: InMemoryVectorStore())
    factory.register("embedder", "hashing", lambda cfg: HashingTextEmbedder(cfg.get("dimension", 64), cfg.get("normalize", True)))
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
    factory.register("cache", "in_memory", lambda _cfg: InMemoryCache())
    factory.register("artifact_store", "local", lambda cfg: LocalArtifactStore(cfg.get("root", "artifacts")))
    factory.register("model_registry", "json", lambda cfg: JsonModelRegistry(cfg.get("path", "artifacts/registry/model_registry.json")))
    return factory

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from latent_graphrag.adapters.cache.decorators import CachedGraphStore, CachedRouter, CachedTextEmbedder
from latent_graphrag.adapters.partitioners.decorators import BoundaryExpansionPartitioner
from latent_graphrag.adapters.partitioners.k_hop_ego import KHopEgoPartitioner
from latent_graphrag.adapters.partitioners.louvain import LouvainPartitioner
from latent_graphrag.adapters.partitioners.relation_slice import RelationSlicePartitioner
from latent_graphrag.adapters.routers.hints import EntityHintRouter, RelationHintRouter
from latent_graphrag.adapters.routers.hybrid_router import HybridRouter
from latent_graphrag.adapters.routers.rule_based import RuleBasedSubgraphRouter
from latent_graphrag.adapters.routers.vector_similarity import VectorSimilarityRouter
from latent_graphrag.application.embedding_service import SubgraphTextEmbeddingService
from latent_graphrag.application.partition_service import PartitionService
from latent_graphrag.application.query_service import QueryService
from latent_graphrag.application.router_training_service import RouterTrainingService
from latent_graphrag.core.entities import GraphSnapshot, KnowledgeTriple, QuestionExample, SubgraphRef
from latent_graphrag.core.errors import ProviderConfigurationError
from latent_graphrag.core.ports import (
    ArtifactStorePort,
    CachePort,
    DatasetPort,
    GraphStorePort,
    ModelRegistryPort,
    RouterPort,
    TextEmbedderPort,
    VectorStorePort,
)
from latent_graphrag.core.versioning import ArtifactManifest, stable_json_hash
from latent_graphrag.infra.provider_factory import build_default_factory


@dataclass
class RuntimeContainer:
    query_service: QueryService
    graph_store: GraphStorePort
    subgraphs: list[SubgraphRef]
    graph_snapshot: GraphSnapshot
    questions: list[QuestionExample]


def build_runtime(config: dict[str, Any] | None = None) -> RuntimeContainer:
    cfg = config or _fixture_config()
    factory = build_default_factory()

    artifact_store = factory.create("artifact_store", _artifact_store_config(cfg))
    model_registry = factory.create("model_registry", _model_registry_config(cfg))
    cache = _create_cache(factory, cfg)

    dataset = factory.create("dataset", cfg.get("dataset", {"provider": "fixture"}))
    graph_store = factory.create("graph_store", cfg.get("graph_store", {"provider": "networkx"}))
    vector_store = factory.create("vector_store", cfg.get("vector_store", {"provider": "in_memory"}))
    embedder = factory.create("embedder", cfg.get("embedder", {"provider": "hashing"}))
    answerer = factory.create("answerer", cfg.get("answerer", {"provider": "no_llm"}))

    triples = list(dataset.triples())
    questions = list(_questions(dataset))
    graph_store.upsert_triples(triples)
    snapshot = graph_store.snapshot()
    partitioners = _partitioners_from_config(cfg, questions)
    subgraphs = PartitionService(partitioners, dedupe=cfg.get("partitioning", {}).get("dedupe", True)).partition(snapshot)
    graph_store.save_subgraph_refs(subgraphs)

    registry_id = _runtime_registry_id(cfg, snapshot, subgraphs)
    if cache is not None:
        embedder = CachedTextEmbedder(embedder, cache, ttl_seconds=_cache_ttl(cfg))
        graph_store = CachedGraphStore(graph_store, cache, snapshot.id, registry_id)

    router = _router_from_config(
        cfg,
        subgraphs,
        snapshot.triples,
        embedder,
        vector_store,
        artifact_store,
        model_registry,
    )
    if cache is not None:
        router = CachedRouter(
            router,
            cache,
            embedder_version=embedder.version,
            graph_snapshot_id=snapshot.id,
            registry_id=registry_id,
            ttl_seconds=_cache_ttl(cfg),
        )

    query_service = QueryService(embedder=embedder, router=router, graph_store=graph_store, answerer=answerer)
    return RuntimeContainer(query_service, graph_store, subgraphs, snapshot, questions)


def _questions(dataset: DatasetPort) -> list[QuestionExample]:
    questions: list[QuestionExample] = []
    for split in ("train", "dev", "valid", "test"):
        questions.extend(dataset.questions(split))
    if not questions:
        questions.extend(dataset.questions("all"))
    deduped: dict[str, QuestionExample] = {}
    for question in questions:
        deduped[question.id] = question
    return list(deduped.values())


def _partitioners_from_config(config: dict[str, Any], questions: list[QuestionExample] | None = None):
    partitioning = config.get("partitioning", {})
    enabled = partitioning.get("enabled", ["relation_slice", "k_hop_ego"])
    partitioners = []

    if "relation_slice" in enabled:
        partitioners.append(RelationSlicePartitioner())
    if "k_hop_ego" in enabled:
        seed_entities = None
        if partitioning.get("seed_entities_from_questions") and questions is not None:
            seed_entities = [entity for question in questions for entity in question.topic_entities]
        for hops in partitioning.get("k_hop_values", [1]):
            partitioners.append(
                KHopEgoPartitioner(
                    hops=int(hops),
                    min_edges=int(partitioning.get("min_edges", 1)),
                    max_edges=partitioning.get("max_edges"),
                    seed_entities=seed_entities,
                )
            )
    if "louvain" in enabled:
        louvain = LouvainPartitioner(seed=int(config.get("project", {}).get("seed", 42)))
        boundary_hops = int(partitioning.get("boundary_hops", 0) or 0)
        partitioners.append(BoundaryExpansionPartitioner(louvain, boundary_hops) if boundary_hops else louvain)
    return partitioners


def _router_from_config(
    config: dict[str, Any],
    subgraphs: list[SubgraphRef],
    triples: list[KnowledgeTriple],
    embedder: TextEmbedderPort,
    vector_store: VectorStorePort,
    artifact_store: ArtifactStorePort,
    model_registry: ModelRegistryPort,
) -> RouterPort:
    router_cfg = config.get("router", {"provider": "rule_based"})
    provider = router_cfg.get("provider", "rule_based")

    if provider == "rule_based":
        return RuleBasedSubgraphRouter(subgraphs, triples)

    if provider in {"vector", "vector_similarity"}:
        return _vector_router_from_runtime(config, subgraphs, triples, embedder, vector_store)

    if provider in {"trained", "router_model"}:
        return _load_router_component(
            router_cfg,
            artifact_store,
            model_registry,
            required=True,
            component_name="router_model",
        )

    if provider in {"classifier", "mlp_classifier"}:
        return _load_router_component(
            router_cfg,
            artifact_store,
            model_registry,
            required=True,
            component_name="classifier",
        )

    if provider in {"projector", "embedding_projector"}:
        return _load_router_component(
            router_cfg,
            artifact_store,
            model_registry,
            required=True,
            component_name="embedding_projector",
        )

    if provider == "hybrid":
        return _blueprint_hybrid_router(router_cfg, subgraphs, triples, artifact_store, model_registry)

    raise ProviderConfigurationError(f"Unsupported router provider: {provider}")


def _blueprint_hybrid_router(
    router_cfg: dict[str, Any],
    subgraphs: list[SubgraphRef],
    triples: list[KnowledgeTriple],
    artifact_store: ArtifactStorePort,
    model_registry: ModelRegistryPort,
) -> RouterPort:
    weights = router_cfg.get("weights", {})
    components: list[tuple[RouterPort, float]] = []

    classifier = _load_router_component(
        router_cfg.get("classifier", {}),
        artifact_store,
        model_registry,
        required=False,
        component_name="classifier",
    )
    if classifier is not None:
        components.append((classifier, float(weights.get("classifier", 0.55))))

    projector = _load_router_component(
        router_cfg.get("projector", {}),
        artifact_store,
        model_registry,
        required=False,
        component_name="embedding_projector",
    )
    if projector is not None:
        components.append((projector, float(weights.get("projector", 0.30))))

    entity_weight = float(weights.get("entity_hint", 0.10))
    if entity_weight > 0:
        components.append((EntityHintRouter(subgraphs), entity_weight))

    relation_weight = float(weights.get("relation_hint", 0.05))
    if relation_weight > 0:
        components.append((RelationHintRouter(subgraphs, triples), relation_weight))

    if not components:
        raise ProviderConfigurationError("Hybrid router needs at least one configured classifier, projector, or hint component.")
    return HybridRouter(components)


def _load_router_component(
    cfg: dict[str, Any],
    artifact_store: ArtifactStorePort,
    model_registry: ModelRegistryPort,
    required: bool,
    component_name: str,
) -> RouterPort | None:
    if cfg.get("enabled") is False:
        return None

    manifest = _router_manifest_from_config(cfg, artifact_store, model_registry)
    if manifest is None:
        if required:
            raise ProviderConfigurationError(
                f"Router component '{component_name}' needs manifest_path, artifact_id, or registry stage."
            )
        return None
    return RouterTrainingService(artifact_store).load_router(manifest)


def _router_manifest_from_config(
    cfg: dict[str, Any],
    artifact_store: ArtifactStorePort,
    model_registry: ModelRegistryPort,
) -> ArtifactManifest | None:
    manifest_path = cfg.get("manifest_path")
    if manifest_path:
        read_manifest = getattr(artifact_store, "read_manifest", None)
        if read_manifest is None:
            raise ProviderConfigurationError("Configured artifact store cannot read manifests by path.")
        return read_manifest(manifest_path)

    artifact_id = cfg.get("artifact_id")
    if artifact_id:
        manifest = model_registry.get(artifact_id)
        if manifest is not None:
            return manifest
        find_by_artifact_id = getattr(artifact_store, "find_by_artifact_id", None)
        if find_by_artifact_id is None:
            return None
        return find_by_artifact_id(artifact_id)

    stage = cfg.get("stage")
    if stage:
        return model_registry.get_active(stage)
    return None


def _vector_router_from_runtime(
    config: dict[str, Any],
    subgraphs: list[SubgraphRef],
    triples: list[KnowledgeTriple],
    embedder: TextEmbedderPort,
    vector_store: VectorStorePort,
) -> RouterPort:
    collection = config.get("vector_store", {}).get("collection", "subgraphs")
    subgraph_vectors = SubgraphTextEmbeddingService(embedder, triples).embed_subgraphs(subgraphs)
    vector_store.upsert(
        collection,
        subgraph_vectors,
        [
            {
                "subgraph_id": ref.id,
                "type": ref.type,
                "edge_count": len(ref.edge_ids),
                "relations": ref.metadata.get("relations", []),
            }
            for ref in subgraphs
        ],
    )
    return VectorSimilarityRouter(vector_store, collection)


def _artifact_store_config(config: dict[str, Any]) -> dict[str, Any]:
    return config.get("artifacts", {}).get("store", {"provider": "local", "root": "artifacts"})


def _model_registry_config(config: dict[str, Any]) -> dict[str, Any]:
    return config.get("artifacts", {}).get(
        "registry",
        {"provider": "json", "path": "artifacts/registry/model_registry.json"},
    )


def _create_cache(factory, config: dict[str, Any]) -> CachePort | None:
    cache_cfg = _cache_config(config)
    if not cache_cfg:
        return None
    return factory.create("cache", cache_cfg)


def _cache_config(config: dict[str, Any]) -> dict[str, Any] | None:
    cache = config.get("cache")
    if not cache:
        return None
    if "runtime" in cache:
        return cache["runtime"]
    if "provider" in cache:
        return cache
    return None


def _cache_ttl(config: dict[str, Any]) -> int:
    cache_cfg = _cache_config(config) or {}
    return int(cache_cfg.get("ttl_seconds", 3600))


def _runtime_registry_id(config: dict[str, Any], snapshot: GraphSnapshot, subgraphs: list[SubgraphRef]) -> str:
    registry_name = config.get("partitioning", {}).get("registry_name", "runtime")
    payload = {
        "graph_snapshot_id": snapshot.id,
        "registry_name": registry_name,
        "subgraphs": [
            {
                "id": ref.id,
                "edge_hash": ref.metadata.get("edge_hash"),
                "edge_count": len(ref.edge_ids),
            }
            for ref in subgraphs
        ],
    }
    return f"subgraph_registry/{registry_name}/v1+{stable_json_hash(payload)[:8]}"


def _fixture_config() -> dict[str, Any]:
    return {
        "project": {"seed": 42},
        "dataset": {"provider": "fixture"},
        "graph_store": {"provider": "networkx", "snapshot_name": "fixture_graph"},
        "vector_store": {"provider": "in_memory", "collection": "fixture_subgraphs"},
        "embedder": {"provider": "hashing", "dimension": 64, "normalize": True},
        "answerer": {"provider": "no_llm"},
        "router": {"provider": "rule_based", "top_k_default": 3},
        "partitioning": {
            "registry_name": "fixture_runtime",
            "enabled": ["relation_slice", "k_hop_ego", "louvain"],
            "k_hop_values": [1, 2],
            "boundary_hops": 1,
            "dedupe": True,
        },
    }

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from latent_graphrag.adapters.partitioners.decorators import BoundaryExpansionPartitioner
from latent_graphrag.adapters.partitioners.k_hop_ego import KHopEgoPartitioner
from latent_graphrag.adapters.partitioners.louvain import LouvainPartitioner
from latent_graphrag.adapters.partitioners.relation_slice import RelationSlicePartitioner
from latent_graphrag.adapters.routers.hybrid_router import HybridRouter
from latent_graphrag.adapters.routers.rule_based import RuleBasedSubgraphRouter
from latent_graphrag.adapters.routers.vector_similarity import VectorSimilarityRouter
from latent_graphrag.application.embedding_service import SubgraphTextEmbeddingService
from latent_graphrag.application.partition_service import PartitionService
from latent_graphrag.application.query_service import QueryService
from latent_graphrag.core.entities import GraphSnapshot, QuestionExample, SubgraphRef
from latent_graphrag.core.ports import DatasetPort, GraphStorePort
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

    router = _router_from_config(cfg, subgraphs, snapshot.triples, embedder, vector_store)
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


def _router_from_config(config, subgraphs, triples, embedder, vector_store):
    router_cfg = config.get("router", {"provider": "rule_based"})
    provider = router_cfg.get("provider", "rule_based")
    rule_router = RuleBasedSubgraphRouter(subgraphs, triples)

    if provider == "rule_based":
        return rule_router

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
    vector_router = VectorSimilarityRouter(vector_store, collection)

    if provider in {"vector", "vector_similarity"}:
        return vector_router
    if provider == "hybrid":
        weights = router_cfg.get("weights", {})
        rule_weight = float(weights.get("rule_based", weights.get("entity_hint", 0.35) + weights.get("relation_hint", 0.35)))
        vector_weight = float(weights.get("vector", weights.get("projector", 0.30)))
        return HybridRouter([(rule_router, rule_weight), (vector_router, vector_weight)])
    return rule_router


def _fixture_config() -> dict[str, Any]:
    return {
        "project": {"seed": 42},
        "dataset": {"provider": "fixture"},
        "graph_store": {"provider": "networkx", "snapshot_name": "fixture_graph"},
        "vector_store": {"provider": "in_memory", "collection": "fixture_subgraphs"},
        "embedder": {"provider": "hashing", "dimension": 64, "normalize": True},
        "answerer": {"provider": "no_llm"},
        "router": {"provider": "hybrid", "weights": {"rule_based": 0.70, "vector": 0.30}},
        "partitioning": {
            "enabled": ["relation_slice", "k_hop_ego", "louvain"],
            "k_hop_values": [1, 2],
            "boundary_hops": 1,
            "dedupe": True,
        },
    }

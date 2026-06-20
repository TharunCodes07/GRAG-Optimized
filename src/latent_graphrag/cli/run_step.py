from __future__ import annotations

import argparse
import json
import pickle
from dataclasses import asdict

from latent_graphrag.adapters.artifacts.local_artifact_store import LocalArtifactStore
from latent_graphrag.adapters.registries.json_model_registry import JsonModelRegistry
from latent_graphrag.adapters.routers.hybrid_router import HybridRouter
from latent_graphrag.application.embedding_service import SubgraphTextEmbeddingService
from latent_graphrag.application.graph_encoder_service import GraphEncoderTrainingService
from latent_graphrag.application.ingest_service import IngestService
from latent_graphrag.application.label_service import GoldSubgraphLabelService
from latent_graphrag.application.partition_service import PartitionService
from latent_graphrag.application.router_training_service import (
    QuestionEmbeddingService,
    RouterEvaluationService,
    RouterTrainingService,
)
from latent_graphrag.cli.common import load_yaml
from latent_graphrag.infra.provider_factory import build_default_factory
from latent_graphrag.infra.runtime import _partitioners_from_config


SUPPORTED_STEPS = {
    "ingest",
    "partition",
    "label",
    "encode_questions",
    "train_graph_encoder",
    "encode_subgraphs",
    "train_router",
    "evaluate",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one local workflow step.")
    parser.add_argument("--workflow", default="configs/workflow_metaqa_mvp.yaml")
    parser.add_argument("--config", default="configs/experiments_metaqa_mvp.yaml")
    parser.add_argument("--step", required=True, choices=sorted(SUPPORTED_STEPS))
    args = parser.parse_args(argv)

    _ = load_yaml(args.workflow)
    config = load_yaml(args.config)
    factory = build_default_factory()
    dataset = factory.create("dataset", config.get("dataset", {"provider": "fixture"}))
    graph_store = factory.create("graph_store", config.get("graph_store", {"provider": "networkx"}))
    embedder = factory.create("embedder", config.get("embedder", {"provider": "hashing"}))
    artifact_store = LocalArtifactStore(config.get("artifacts", {}).get("store", {}).get("root", "artifacts"))
    model_registry = JsonModelRegistry(config.get("artifacts", {}).get("registry", {}).get("path", "artifacts/registry/model_registry.json"))

    ingest = IngestService(dataset, graph_store).ingest()
    if args.step == "ingest":
        manifest = artifact_store.write_json(
            "graph_snapshot",
            dataset.name,
            {"id": ingest.graph_snapshot.id, "triples": [triple.as_tuple() for triple in ingest.triples]},
        )
        print(json.dumps(manifest.to_dict(), indent=2, sort_keys=True))
        return 0

    subgraphs = PartitionService(
        _partitioners_from_config(config, ingest.questions),
        dedupe=config.get("partitioning", {}).get("dedupe", True),
    ).partition(ingest.graph_snapshot)
    graph_store.save_subgraph_refs(subgraphs)
    if args.step == "partition":
        manifest = artifact_store.write_json("subgraph_registry", dataset.name, [asdict(ref) for ref in subgraphs])
        print(json.dumps(manifest.to_dict(), indent=2, sort_keys=True))
        return 0

    def build_graph_encoder_artifacts():
        graph_encoder_cfg = {
            **config.get("graph_encoder", {"provider": "deterministic"}),
            "provider": config.get("graph_encoder", {}).get("provider", "deterministic"),
            "seed": config.get("graph_encoder", {}).get("seed", config.get("project", {}).get("seed", 42)),
        }
        graph_encoder = factory.create("graph_encoder", graph_encoder_cfg)
        return GraphEncoderTrainingService(artifact_store).train_and_encode(
            graph_encoder,
            ingest.graph_snapshot,
            subgraphs,
            dataset.name,
        )

    if args.step == "encode_questions":
        question_embeddings = QuestionEmbeddingService(embedder, artifact_store).build(ingest.questions, dataset.name)
        print(json.dumps(question_embeddings.manifest.to_dict(), indent=2, sort_keys=True))
        return 0

    if args.step in {"train_graph_encoder", "encode_subgraphs"}:
        graph_encoder_artifacts = build_graph_encoder_artifacts()
        if args.step == "train_graph_encoder":
            print(json.dumps(graph_encoder_artifacts.model_manifest.to_dict(), indent=2, sort_keys=True))
            return 0
        subgraph_embedding_manifest = artifact_store.write_json(
            "subgraph_embeddings",
            f"{dataset.name}_text",
            [
                {"subgraph_id": ref.id, "embedding": vector}
                for ref, vector in zip(subgraphs, SubgraphTextEmbeddingService(embedder, ingest.triples).embed_subgraphs(subgraphs))
            ],
            metadata={"provider": embedder.name, "params": {"embedding_strategy": "subgraph_text"}},
        )
        print(
            json.dumps(
                {
                    "text": subgraph_embedding_manifest.to_dict(),
                    "graph": graph_encoder_artifacts.subgraph_embeddings_manifest.to_dict(),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    label_cfg = config.get("labeling", {})
    records = GoldSubgraphLabelService(
        min_coverage=float(label_cfg.get("min_positive_coverage_classifier", 1.0)),
        compactness_alpha=float(label_cfg.get("compactness_alpha", 0.0)),
    ).build_records(ingest.questions, subgraphs, graph_store, max_hops=int(label_cfg.get("max_path_hops", 3)))
    if args.step == "label":
        manifest = artifact_store.write_json("router_records", dataset.name, [asdict(record) for record in records])
        print(json.dumps(manifest.to_dict(), indent=2, sort_keys=True))
        return 0

    question_embeddings = QuestionEmbeddingService(embedder, artifact_store).build(ingest.questions, dataset.name)
    graph_encoder_artifacts = build_graph_encoder_artifacts()
    graph_space_embeddings = graph_encoder_artifacts.subgraph_embeddings

    labels = {record.positive_subgraph_ids[0] for record in records if record.positive_subgraph_ids}
    if not records or len(labels) < 2:
        manifest = artifact_store.write_json(
            "evaluation_reports",
            dataset.name,
            {
                "skipped": True,
                "reason": "Need at least two labeled subgraph classes to train classifier router.",
                "record_count": len(records),
                "class_count": len(labels),
            },
        )
        print(json.dumps(manifest.to_dict(), indent=2, sort_keys=True))
        return 0

    router_cfg = config.get("router", {}).get("classifier", {})
    trainer = RouterTrainingService(artifact_store, model_registry)
    trained = trainer.train_mlp_classifier(
        records,
        question_embeddings.vectors_by_question_id,
        dataset.name,
        hidden_layer_sizes=tuple(router_cfg.get("hidden_dims", [64])),
        random_state=int(config.get("project", {}).get("seed", 42)),
        max_iter=int(router_cfg.get("epochs", 100)),
    )
    if args.step == "train_router":
        projector = trainer.train_embedding_projector(
            records,
            question_embeddings.vectors_by_question_id,
            graph_space_embeddings,
            dataset.name,
        )
        weights = config.get("router", {}).get("weights", {})
        hybrid_router = HybridRouter(
            [
                (trained.router, float(weights.get("classifier", 0.55))),
                (projector.router, float(weights.get("projector", 0.30))),
            ]
        )
        hybrid_manifest = artifact_store.write_bytes(
            "router_models",
            f"{dataset.name}_hybrid_classifier_projector",
            pickle.dumps(hybrid_router),
            metadata={
                "provider": hybrid_router.name,
                "params": {
                    "classifier_weight": float(weights.get("classifier", 0.55)),
                    "projector_weight": float(weights.get("projector", 0.30)),
                },
            },
        )
        print(
            json.dumps(
                {
                    "classifier": trained.manifest.to_dict(),
                    "embedding_projector": projector.manifest.to_dict(),
                    "hybrid": hybrid_manifest.to_dict(),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    manifest, _metrics = RouterEvaluationService(artifact_store).evaluate(
        trained.router,
        records,
        question_embeddings.vectors_by_question_id,
        subgraphs,
        dataset.name,
        top_k=int(config.get("router", {}).get("top_k_default", 3)),
    )
    print(json.dumps(manifest.to_dict(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

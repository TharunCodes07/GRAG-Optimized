from __future__ import annotations

import pickle
from dataclasses import asdict
from typing import Any

from latent_graphrag.adapters.artifacts.local_artifact_store import LocalArtifactStore
from latent_graphrag.adapters.registries.json_model_registry import JsonModelRegistry
from latent_graphrag.adapters.routers.hints import EntityHintRouter, RelationHintRouter
from latent_graphrag.adapters.routers.hybrid_router import HybridRouter
from latent_graphrag.adapters.routers.trainers import RidgeEmbeddingProjectorTrainer, SklearnMLPClassifierTrainer
from latent_graphrag.application.embedding_service import SubgraphTextEmbeddingService
from latent_graphrag.application.graph_encoder_service import GraphEncoderArtifacts, GraphEncoderTrainingService
from latent_graphrag.application.ingest_service import IngestResult, IngestService
from latent_graphrag.application.label_service import GoldSubgraphLabelService, RouterTrainingRecord
from latent_graphrag.application.partition_service import PartitionService
from latent_graphrag.application.router_training_service import (
    QuestionEmbeddingArtifact,
    QuestionEmbeddingService,
    RouterEvaluationService,
    RouterTrainingService,
    TrainedRouterArtifact,
)
from latent_graphrag.core.entities import SubgraphRef
from latent_graphrag.core.versioning import ArtifactManifest, stable_json_hash
from latent_graphrag.infra.provider_factory import build_default_factory
from latent_graphrag.infra.runtime import _partitioners_from_config


SUPPORTED_STEPS = {
    "ingest",
    "partition",
    "label",
    "encode_questions",
    "train_graph_encoder",
    "encode_subgraphs",
    "build_vector_index",
    "train_router",
    "evaluate",
    "publish",
}


DEFAULT_SEQUENCE = [
    "ingest",
    "partition",
    "label",
    "encode_questions",
    "train_graph_encoder",
    "encode_subgraphs",
    "build_vector_index",
    "train_router",
    "evaluate",
    "publish",
]


class LocalWorkflowExecutor:
    """Shared implementation for local workflow CLIs.

    This keeps command entry points thin while still using concrete local
    adapters at the CLI boundary rather than inside application services.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.factory = build_default_factory()
        self.dataset = self.factory.create("dataset", config.get("dataset", {"provider": "fixture"}))
        self.graph_store = self.factory.create("graph_store", config.get("graph_store", {"provider": "networkx"}))
        self.vector_store = self.factory.create("vector_store", config.get("vector_store", {"provider": "faiss"}))
        self.embedder = self.factory.create("embedder", config.get("embedder", {"provider": "hashing"}))
        self.artifact_store = LocalArtifactStore(config.get("artifacts", {}).get("store", {}).get("root", "artifacts"))
        self.model_registry = JsonModelRegistry(
            config.get("artifacts", {}).get("registry", {}).get("path", "artifacts/registry/model_registry.json")
        )
        self._ingest: IngestResult | None = None
        self._subgraphs: list[SubgraphRef] | None = None
        self._records: list[RouterTrainingRecord] | None = None
        self._manifests: dict[str, ArtifactManifest] = {}
        self._question_embeddings: QuestionEmbeddingArtifact | None = None
        self._graph_encoder_artifacts: GraphEncoderArtifacts | None = None
        self._classifier: TrainedRouterArtifact | None = None
        self._projector: TrainedRouterArtifact | None = None
        self._hybrid_manifest: ArtifactManifest | None = None

    @property
    def manifests(self) -> dict[str, ArtifactManifest]:
        return dict(self._manifests)

    def ingest(self) -> ArtifactManifest:
        ingest = self._ingest_result()
        manifest = self._manifests.get("graph_snapshot")
        if manifest is None:
            manifest = self.artifact_store.write_json(
                "graph_snapshot",
                self.dataset.name,
                {
                    "id": ingest.graph_snapshot.id,
                    "metadata": ingest.graph_snapshot.metadata,
                    "triples": [triple.as_tuple() for triple in ingest.triples],
                },
                metadata={
                    "provider": self.graph_store.name,
                    "params": {"dataset": self.dataset.name, "dataset_version": self.dataset.version},
                    "config_hash": stable_json_hash(
                        {
                            "dataset": self.config.get("dataset", {}),
                            "graph_store": self.config.get("graph_store", {}),
                            "triple_count": len(ingest.triples),
                        }
                    ),
                },
            )
            self._manifests["graph_snapshot"] = manifest
        return manifest

    def partition(self) -> ArtifactManifest:
        subgraphs = self._subgraph_refs()
        manifest = self._manifests.get("subgraph_registry")
        if manifest is None:
            manifest = self.artifact_store.write_json(
                "subgraph_registry",
                self.dataset.name,
                [asdict(ref) for ref in subgraphs],
                metadata={
                    "provider": "partition_service",
                    "params": self.config.get("partitioning", {}),
                    "depends_on": _version_refs([self.ingest()]),
                    "config_hash": stable_json_hash(
                        {
                            "graph_snapshot": self.ingest().artifact_id,
                            "partitioning": self.config.get("partitioning", {}),
                        }
                    ),
                },
            )
            self._manifests["subgraph_registry"] = manifest
        return manifest

    def label(self) -> ArtifactManifest:
        records = self._router_records()
        manifest = self._manifests.get("router_records")
        if manifest is None:
            manifest = self.artifact_store.write_json(
                "router_records",
                self.dataset.name,
                [asdict(record) for record in records],
                metadata={
                    "provider": "gold_path_overlap",
                    "params": self.config.get("labeling", {}),
                    "depends_on": _version_refs([self.ingest(), self.partition()]),
                    "config_hash": stable_json_hash(
                        {
                            "questions": [question.id for question in self._ingest_result().questions],
                            "subgraph_registry": self.partition().artifact_id,
                            "labeling": self.config.get("labeling", {}),
                        }
                    ),
                },
            )
            self._manifests["router_records"] = manifest
        return manifest

    def encode_questions(self) -> ArtifactManifest:
        artifact = self._question_embedding_artifact()
        self._manifests["question_embeddings"] = artifact.manifest
        return artifact.manifest

    def train_graph_encoder(self) -> ArtifactManifest:
        artifacts = self._graph_encoder()
        self._manifests["graph_encoder_model"] = artifacts.model_manifest
        self._manifests["subgraph_graph_embeddings"] = artifacts.subgraph_embeddings_manifest
        return artifacts.model_manifest

    def encode_subgraphs(self) -> dict[str, ArtifactManifest]:
        graph_artifacts = self._graph_encoder()
        text_manifest = self._manifests.get("subgraph_text_embeddings")
        if text_manifest is None:
            ingest = self._ingest_result()
            subgraphs = self._subgraph_refs()
            text_manifest = self.artifact_store.write_json(
                "subgraph_embeddings",
                f"{self.dataset.name}_text",
                [
                    {"subgraph_id": ref.id, "embedding": vector}
                    for ref, vector in zip(subgraphs, SubgraphTextEmbeddingService(self.embedder, ingest.triples).embed_subgraphs(subgraphs))
                ],
                metadata={
                    "provider": self.embedder.name,
                    "params": {"embedding_strategy": "subgraph_text", "embedder_version": self.embedder.version},
                    "depends_on": _version_refs([self.partition()]),
                    "config_hash": stable_json_hash(
                        {
                            "subgraph_registry": self.partition().artifact_id,
                            "embedder": self.embedder.version,
                        }
                    ),
                },
            )
            self._manifests["subgraph_text_embeddings"] = text_manifest
        self._manifests["subgraph_graph_embeddings"] = graph_artifacts.subgraph_embeddings_manifest
        return {"text": text_manifest, "graph": graph_artifacts.subgraph_embeddings_manifest}

    def build_vector_index(self) -> ArtifactManifest:
        graph_artifacts = self._graph_encoder()
        subgraphs = self._subgraph_refs()
        collection = self.config.get("vector_store", {}).get("collection", f"{self.dataset.name}_subgraphs")
        rows = [
            (ref, graph_artifacts.subgraph_embeddings[ref.id])
            for ref in subgraphs
            if ref.id in graph_artifacts.subgraph_embeddings
        ]
        self.vector_store.upsert(
            collection,
            [vector for _ref, vector in rows],
            [
                {
                    "subgraph_id": ref.id,
                    "type": ref.type,
                    "edge_count": len(ref.edge_ids),
                    "relations": ref.metadata.get("relations", []),
                }
                for ref, _vector in rows
            ],
        )
        manifest = self.artifact_store.write_json(
            "vector_indexes",
            f"{self.dataset.name}_{collection}",
            {
                "collection": collection,
                "vector_store": self.vector_store.name,
                "subgraph_count": len(rows),
                "embedding_manifest": graph_artifacts.subgraph_embeddings_manifest.artifact_id,
            },
            metadata={
                "provider": self.vector_store.name,
                "depends_on": _version_refs([graph_artifacts.subgraph_embeddings_manifest]),
                "params": {"collection": collection},
                "config_hash": stable_json_hash(
                    {
                        "vector_store": self.config.get("vector_store", {}),
                        "subgraph_embeddings": graph_artifacts.subgraph_embeddings_manifest.artifact_id,
                    }
                ),
            },
        )
        self._manifests["vector_index"] = manifest
        return manifest

    def train_router(self) -> dict[str, ArtifactManifest]:
        records = self._router_records()
        labels = {record.positive_subgraph_ids[0] for record in records if record.positive_subgraph_ids}
        if not records or len(labels) < 2:
            manifest = self.artifact_store.write_json(
                "evaluation_reports",
                self.dataset.name,
                {
                    "skipped": True,
                    "reason": "Need at least two labeled subgraph classes to train classifier router.",
                    "record_count": len(records),
                    "class_count": len(labels),
                },
                metadata={"depends_on": _version_refs([self.label()])},
            )
            self._manifests["evaluation_report"] = manifest
            return {"evaluation_report": manifest}

        classifier = self._classifier_router()
        projector = self._projector_router()
        hybrid_manifest = self._hybrid_router_manifest(classifier.router, projector.router)
        return {
            "classifier": classifier.manifest,
            "embedding_projector": projector.manifest,
            "hybrid": hybrid_manifest,
        }

    def evaluate(self) -> dict[str, ArtifactManifest]:
        router_manifests = self.train_router()
        if "evaluation_report" in router_manifests:
            return {"evaluation_report": router_manifests["evaluation_report"]}

        question_embeddings = self._question_embedding_artifact()
        subgraphs = self._subgraph_refs()
        records = self._router_records()
        evaluator = RouterEvaluationService(self.artifact_store)
        top_k = int(self.config.get("router", {}).get("top_k_default", 3))

        classifier_manifest, _classifier_metrics = evaluator.evaluate(
            self._classifier_router().router,
            records,
            question_embeddings.vectors_by_question_id,
            subgraphs,
            self.dataset.name,
            top_k=top_k,
            depends_on=[self._classifier_router().manifest, self.label(), question_embeddings.manifest],
        )
        projector_manifest, _projector_metrics = evaluator.evaluate(
            self._projector_router().router,
            records,
            question_embeddings.vectors_by_question_id,
            subgraphs,
            f"{self.dataset.name}_embedding_projector",
            top_k=top_k,
            depends_on=[self._projector_router().manifest, self.label(), question_embeddings.manifest],
        )
        hybrid_router = _load_pickled_router(self.artifact_store, self._hybrid_router_manifest(self._classifier_router().router, self._projector_router().router))
        hybrid_manifest, _hybrid_metrics = evaluator.evaluate(
            hybrid_router,
            records,
            question_embeddings.vectors_by_question_id,
            subgraphs,
            f"{self.dataset.name}_hybrid_classifier_projector",
            top_k=top_k,
            depends_on=[
                self._hybrid_router_manifest(self._classifier_router().router, self._projector_router().router),
                self.label(),
                question_embeddings.manifest,
            ],
        )
        self._manifests["evaluation_report"] = classifier_manifest
        self._manifests["embedding_projector_evaluation_report"] = projector_manifest
        self._manifests["hybrid_evaluation_report"] = hybrid_manifest
        return {
            "classifier": classifier_manifest,
            "embedding_projector": projector_manifest,
            "hybrid": hybrid_manifest,
        }

    def publish(self) -> ArtifactManifest:
        self.evaluate()
        hybrid_manifest = self._hybrid_router_manifest(self._classifier_router().router, self._projector_router().router)
        stage = self.config.get("publish", {}).get("stage", "production")
        self.model_registry.register(hybrid_manifest, stage=stage)
        self._manifests["published_model_version"] = hybrid_manifest
        return hybrid_manifest

    def _ingest_result(self) -> IngestResult:
        if self._ingest is None:
            self._ingest = IngestService(self.dataset, self.graph_store).ingest()
        return self._ingest

    def _subgraph_refs(self) -> list[SubgraphRef]:
        if self._subgraphs is None:
            ingest = self._ingest_result()
            self._subgraphs = PartitionService(
                _partitioners_from_config(self.config, ingest.questions),
                dedupe=self.config.get("partitioning", {}).get("dedupe", True),
            ).partition(ingest.graph_snapshot)
            self.graph_store.save_subgraph_refs(self._subgraphs)
        return self._subgraphs

    def _router_records(self) -> list[RouterTrainingRecord]:
        if self._records is None:
            label_cfg = self.config.get("labeling", {})
            self._records = GoldSubgraphLabelService(
                min_coverage=float(label_cfg.get("min_positive_coverage_classifier", 1.0)),
                compactness_alpha=float(label_cfg.get("compactness_alpha", 0.0)),
            ).build_records(
                self._ingest_result().questions,
                self._subgraph_refs(),
                self.graph_store,
                max_hops=int(label_cfg.get("max_path_hops", 3)),
            )
        return self._records

    def _question_embedding_artifact(self) -> QuestionEmbeddingArtifact:
        if self._question_embeddings is None:
            self._question_embeddings = QuestionEmbeddingService(self.embedder, self.artifact_store).build(
                self._ingest_result().questions,
                self.dataset.name,
                depends_on=[self.ingest()],
            )
            self._manifests["question_embeddings"] = self._question_embeddings.manifest
        return self._question_embeddings

    def _graph_encoder(self) -> GraphEncoderArtifacts:
        if self._graph_encoder_artifacts is None:
            graph_encoder_cfg = {
                **self.config.get("graph_encoder", {"provider": "deterministic"}),
                "provider": self.config.get("graph_encoder", {}).get("provider", "deterministic"),
                "seed": self.config.get("graph_encoder", {}).get("seed", self.config.get("project", {}).get("seed", 42)),
            }
            graph_encoder = self.factory.create("graph_encoder", graph_encoder_cfg)
            self._graph_encoder_artifacts = GraphEncoderTrainingService(self.artifact_store).train_and_encode(
                graph_encoder,
                self._ingest_result().graph_snapshot,
                self._subgraph_refs(),
                self.dataset.name,
                depends_on=[self.ingest(), self.partition()],
            )
            self._manifests["graph_encoder_model"] = self._graph_encoder_artifacts.model_manifest
            self._manifests["subgraph_graph_embeddings"] = self._graph_encoder_artifacts.subgraph_embeddings_manifest
        return self._graph_encoder_artifacts

    def _classifier_router(self) -> TrainedRouterArtifact:
        if self._classifier is None:
            router_cfg = self.config.get("router", {}).get("classifier", {})
            trainer = SklearnMLPClassifierTrainer(
                hidden_layer_sizes=tuple(router_cfg.get("hidden_dims", [64])),
                random_state=int(self.config.get("project", {}).get("seed", 42)),
                max_iter=int(router_cfg.get("epochs", 100)),
                solver=router_cfg.get("solver", "lbfgs"),
            )
            self._classifier = RouterTrainingService(self.artifact_store, self.model_registry).train_mlp_classifier(
                self._router_records(),
                self._question_embedding_artifact().vectors_by_question_id,
                self.dataset.name,
                trainer=trainer,
                depends_on=[self.label(), self._question_embedding_artifact().manifest],
            )
            self._manifests["router_model"] = self._classifier.manifest
        return self._classifier

    def _projector_router(self) -> TrainedRouterArtifact:
        if self._projector is None:
            self._projector = RouterTrainingService(self.artifact_store, self.model_registry).train_embedding_projector(
                self._router_records(),
                self._question_embedding_artifact().vectors_by_question_id,
                self._graph_encoder().subgraph_embeddings,
                self.dataset.name,
                trainer=RidgeEmbeddingProjectorTrainer(),
                depends_on=[
                    self.label(),
                    self._question_embedding_artifact().manifest,
                    self._graph_encoder().subgraph_embeddings_manifest,
                ],
            )
            self._manifests["embedding_projector_model"] = self._projector.manifest
        return self._projector

    def _hybrid_router_manifest(self, classifier, projector) -> ArtifactManifest:
        if self._hybrid_manifest is None:
            weights = self.config.get("router", {}).get("weights", {})
            hybrid_router = HybridRouter(
                [
                    (classifier, float(weights.get("classifier", 0.55))),
                    (projector, float(weights.get("projector", 0.30))),
                    (EntityHintRouter(self._subgraph_refs()), float(weights.get("entity_hint", 0.10))),
                    (RelationHintRouter(self._subgraph_refs(), self._ingest_result().triples), float(weights.get("relation_hint", 0.05))),
                ]
            )
            self._hybrid_manifest = self.artifact_store.write_bytes(
                "router_models",
                f"{self.dataset.name}_hybrid_classifier_projector",
                pickle.dumps(hybrid_router),
                metadata={
                    "provider": hybrid_router.name,
                    "params": {
                        "classifier_weight": float(weights.get("classifier", 0.55)),
                        "projector_weight": float(weights.get("projector", 0.30)),
                        "entity_hint_weight": float(weights.get("entity_hint", 0.10)),
                        "relation_hint_weight": float(weights.get("relation_hint", 0.05)),
                    },
                    "depends_on": _version_refs([self._classifier_router().manifest, self._projector_router().manifest]),
                    "config_hash": stable_json_hash(
                        {
                            "classifier": self._classifier_router().manifest.artifact_id,
                            "projector": self._projector_router().manifest.artifact_id,
                            "weights": weights,
                        }
                    ),
                },
            )
            self.model_registry.register(self._hybrid_manifest)
            self._manifests["hybrid_router_model"] = self._hybrid_manifest
        return self._hybrid_manifest


def _load_pickled_router(artifact_store: LocalArtifactStore, manifest: ArtifactManifest):
    return pickle.loads(artifact_store.read_bytes(manifest))


def workflow_sequence(workflow: dict) -> list[str]:
    configured = [
        step.get("id")
        for step in workflow.get("workflow", {}).get("steps", [])
        if step.get("id") in SUPPORTED_STEPS
    ]
    return configured or list(DEFAULT_SEQUENCE)


def run_executor_step(executor: LocalWorkflowExecutor, step: str):
    if step == "ingest":
        return executor.ingest()
    if step == "partition":
        return executor.partition()
    if step == "label":
        return executor.label()
    if step == "encode_questions":
        return executor.encode_questions()
    if step == "train_graph_encoder":
        return executor.train_graph_encoder()
    if step == "encode_subgraphs":
        return executor.encode_subgraphs()
    if step == "build_vector_index":
        return executor.build_vector_index()
    if step == "train_router":
        return executor.train_router()
    if step == "evaluate":
        return executor.evaluate()
    if step == "publish":
        return executor.publish()
    raise ValueError(f"Unsupported workflow step: {step}")


def serializable(value):
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    return value


def _version_refs(manifests: list[ArtifactManifest]) -> list[dict[str, str | None]]:
    return [
        {
            "artifact_id": manifest.artifact_id,
            "artifact_type": manifest.artifact_type,
            "content_hash": manifest.content_hash,
        }
        for manifest in manifests
    ]

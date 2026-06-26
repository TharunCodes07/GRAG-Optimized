from __future__ import annotations

import pickle
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from latent_graphrag.application.evaluation_service import EvaluationService, RoutingEvaluation
from latent_graphrag.application.label_service import RouterTrainingRecord
from latent_graphrag.core.entities import QuestionExample, RouteRequest, SubgraphRef
from latent_graphrag.core.ports import ArtifactStorePort, ModelRegistryPort, RouterPort, TextEmbedderPort
from latent_graphrag.core.versioning import ArtifactManifest, stable_json_hash


class SupervisedRouterTrainerPort(Protocol):
    name: str
    params: dict[str, object]

    def train(
        self,
        question_embeddings: Sequence[Sequence[float]],
        records: Sequence[RouterTrainingRecord],
    ) -> RouterPort: ...


class GraphSpaceRouterTrainerPort(Protocol):
    name: str
    params: dict[str, object]

    def train(
        self,
        question_embeddings: Sequence[Sequence[float]],
        records: Sequence[RouterTrainingRecord],
        subgraph_embeddings: dict[str, list[float]],
    ) -> RouterPort: ...


@dataclass(frozen=True)
class QuestionEmbeddingArtifact:
    manifest: ArtifactManifest
    vectors_by_question_id: dict[str, list[float]]


@dataclass(frozen=True)
class TrainedRouterArtifact:
    manifest: ArtifactManifest
    router: RouterPort


class QuestionEmbeddingService:
    def __init__(self, embedder: TextEmbedderPort, artifact_store: ArtifactStorePort) -> None:
        self.embedder = embedder
        self.artifact_store = artifact_store

    def build(
        self,
        questions: list[QuestionExample],
        name: str,
        depends_on: list[ArtifactManifest] | None = None,
    ) -> QuestionEmbeddingArtifact:
        vectors = self.embedder.embed([question.question for question in questions])
        payload = [
            {
                "question_id": question.id,
                "question": question.question,
                "split": question.split,
                "embedding": vector,
            }
            for question, vector in zip(questions, vectors)
        ]
        question_signature = [
            {
                "id": question.id,
                "split": question.split,
                "question_hash": stable_json_hash(question.question),
            }
            for question in questions
        ]
        manifest = self.artifact_store.write_json(
            "question_embeddings",
            name,
            payload,
            metadata={
                "provider": self.embedder.name,
                "params": {"embedder_version": self.embedder.version},
                "depends_on": _version_refs(depends_on),
                "config_hash": stable_json_hash(
                    {
                        "embedder": self.embedder.version,
                        "questions": question_signature,
                    }
                ),
            },
        )
        return QuestionEmbeddingArtifact(
            manifest=manifest,
            vectors_by_question_id={item["question_id"]: item["embedding"] for item in payload},
        )


class RouterTrainingService:
    def __init__(
        self,
        artifact_store: ArtifactStorePort,
        model_registry: ModelRegistryPort | None = None,
    ) -> None:
        self.artifact_store = artifact_store
        self.model_registry = model_registry

    def train_mlp_classifier(
        self,
        records: list[RouterTrainingRecord],
        vectors_by_question_id: dict[str, list[float]],
        name: str,
        trainer: SupervisedRouterTrainerPort,
        depends_on: list[ArtifactManifest] | None = None,
    ) -> TrainedRouterArtifact:
        usable_records = [record for record in records if record.question_id in vectors_by_question_id]
        vectors = [vectors_by_question_id[record.question_id] for record in usable_records]
        router = trainer.train(vectors, usable_records)
        return self._persist_router(
            router=router,
            name=name,
            trainer_name=trainer.name,
            trainer_params={
                **trainer.params,
                "record_count": len(usable_records),
            },
            signature_payload={
                "records": _record_signature(usable_records),
                "trainer": trainer.name,
                "trainer_params": trainer.params,
            },
            depends_on=depends_on,
        )

    def train_embedding_projector(
        self,
        records: list[RouterTrainingRecord],
        vectors_by_question_id: dict[str, list[float]],
        subgraph_embeddings: dict[str, list[float]],
        name: str,
        trainer: GraphSpaceRouterTrainerPort,
        depends_on: list[ArtifactManifest] | None = None,
    ) -> TrainedRouterArtifact:
        usable_records = [record for record in records if record.question_id in vectors_by_question_id]
        vectors = [vectors_by_question_id[record.question_id] for record in usable_records]
        router = trainer.train(vectors, usable_records, subgraph_embeddings)
        return self._persist_router(
            router=router,
            name=f"{name}_embedding_projector",
            trainer_name=trainer.name,
            trainer_params={
                **trainer.params,
                "record_count": len(usable_records),
                "subgraph_count": len(subgraph_embeddings),
            },
            signature_payload={
                "records": _record_signature(usable_records),
                "subgraph_ids": sorted(subgraph_embeddings),
                "trainer": trainer.name,
                "trainer_params": trainer.params,
            },
            depends_on=depends_on,
        )

    def load_router(self, manifest: ArtifactManifest) -> RouterPort:
        return pickle.loads(self.artifact_store.read_bytes(manifest))

    def _persist_router(
        self,
        router: RouterPort,
        name: str,
        trainer_name: str,
        trainer_params: dict[str, object],
        signature_payload: dict[str, object],
        depends_on: list[ArtifactManifest] | None,
    ) -> TrainedRouterArtifact:
        blob = pickle.dumps(router)
        manifest = self.artifact_store.write_bytes(
            "router_models",
            name,
            blob,
            metadata={
                "provider": router.name,
                "params": trainer_params,
                "depends_on": _version_refs(depends_on),
                "trainer": trainer_name,
                "config_hash": stable_json_hash(signature_payload),
            },
        )
        if self.model_registry is not None:
            self.model_registry.register(manifest)
        return TrainedRouterArtifact(manifest=manifest, router=router)


class RouterEvaluationService:
    def __init__(self, artifact_store: ArtifactStorePort) -> None:
        self.artifact_store = artifact_store

    def evaluate(
        self,
        router: RouterPort,
        records: list[RouterTrainingRecord],
        vectors_by_question_id: dict[str, list[float]],
        subgraphs: list[SubgraphRef],
        name: str,
        top_k: int = 3,
        depends_on: list[ArtifactManifest] | None = None,
    ) -> tuple[ArtifactManifest, RoutingEvaluation]:
        routes_by_question_id = {}
        for record in records:
            vector = vectors_by_question_id.get(record.question_id)
            if vector is None:
                continue
            routes_by_question_id[record.question_id] = router.route(
                RouteRequest(question=record.question, question_embedding=vector, top_k=top_k)
            )
        edge_counts = {ref.id: len(ref.edge_ids) for ref in subgraphs}
        metrics = EvaluationService().routing_metrics(records, routes_by_question_id, edge_counts)
        payload = {
            "router": router.name,
            "router_version": router.version,
            "top_k": top_k,
            "metrics": metrics.__dict__,
            "evaluated_questions": len(routes_by_question_id),
        }
        manifest = self.artifact_store.write_json(
            "evaluation_reports",
            name,
            payload,
            metadata={
                "provider": "local_evaluator",
                "metrics": metrics.__dict__,
                "depends_on": _version_refs(depends_on),
                "config_hash": stable_json_hash(
                    {
                        "router": router.version,
                        "records": _record_signature(records),
                        "top_k": top_k,
                    }
                ),
            },
        )
        return manifest, metrics


def _record_signature(records: list[RouterTrainingRecord]) -> list[dict[str, object]]:
    return [
        {
            "question_id": record.question_id,
            "positive_subgraph_ids": record.positive_subgraph_ids,
            "gold_edge_ids": record.gold_edge_ids,
            "split": record.split,
        }
        for record in records
    ]


def _version_refs(manifests: list[ArtifactManifest] | None) -> list[dict[str, str | None]]:
    return [
        {
            "artifact_id": manifest.artifact_id,
            "artifact_type": manifest.artifact_type,
            "content_hash": manifest.content_hash,
        }
        for manifest in (manifests or [])
    ]

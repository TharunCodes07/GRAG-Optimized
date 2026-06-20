from __future__ import annotations

import pickle
from dataclasses import dataclass

from latent_graphrag.adapters.routers.embedding_projector import EmbeddingProjectorRouter
from latent_graphrag.adapters.routers.mlp_classifier import MLPClassifierRouter
from latent_graphrag.application.evaluation_service import EvaluationService, RoutingEvaluation
from latent_graphrag.application.label_service import RouterTrainingRecord
from latent_graphrag.core.entities import QuestionExample, RouteRequest, SubgraphRef
from latent_graphrag.core.ports import ArtifactStorePort, ModelRegistryPort, RouterPort, TextEmbedderPort
from latent_graphrag.core.versioning import ArtifactManifest, stable_json_hash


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

    def build(self, questions: list[QuestionExample], name: str) -> QuestionEmbeddingArtifact:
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
        manifest = self.artifact_store.write_json(
            "question_embeddings",
            name,
            payload,
            metadata={
                "provider": self.embedder.name,
                "params": {"embedder_version": self.embedder.version},
                "config_hash": stable_json_hash({"embedder": self.embedder.version, "questions": [q.id for q in questions]}),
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
        hidden_layer_sizes: tuple[int, ...] = (64,),
        random_state: int = 42,
        max_iter: int = 300,
        solver: str = "lbfgs",
    ) -> TrainedRouterArtifact:
        usable_records = [record for record in records if record.question_id in vectors_by_question_id]
        vectors = [vectors_by_question_id[record.question_id] for record in usable_records]
        router = MLPClassifierRouter.train(
            vectors,
            usable_records,
            hidden_layer_sizes=hidden_layer_sizes,
            random_state=random_state,
            max_iter=max_iter,
            solver=solver,
        )
        blob = pickle.dumps(router)
        manifest = self.artifact_store.write_bytes(
            "router_models",
            name,
            blob,
            metadata={
                "provider": router.name,
                "params": {
                    "hidden_layer_sizes": list(hidden_layer_sizes),
                    "random_state": random_state,
                    "max_iter": max_iter,
                    "solver": solver,
                    "record_count": len(usable_records),
                },
                "config_hash": stable_json_hash(
                    {
                        "records": [record.question_id for record in usable_records],
                        "hidden_layer_sizes": hidden_layer_sizes,
                        "random_state": random_state,
                        "solver": solver,
                    }
                ),
            },
        )
        if self.model_registry is not None:
            self.model_registry.register(manifest)
        return TrainedRouterArtifact(manifest=manifest, router=router)

    def train_embedding_projector(
        self,
        records: list[RouterTrainingRecord],
        vectors_by_question_id: dict[str, list[float]],
        subgraph_embeddings: dict[str, list[float]],
        name: str,
    ) -> TrainedRouterArtifact:
        usable_records = [record for record in records if record.question_id in vectors_by_question_id]
        vectors = [vectors_by_question_id[record.question_id] for record in usable_records]
        router = EmbeddingProjectorRouter.train(vectors, usable_records, subgraph_embeddings)
        blob = pickle.dumps(router)
        manifest = self.artifact_store.write_bytes(
            "router_models",
            f"{name}_embedding_projector",
            blob,
            metadata={
                "provider": router.name,
                "params": {"record_count": len(usable_records), "subgraph_count": len(subgraph_embeddings)},
                "config_hash": stable_json_hash(
                    {
                        "records": [record.question_id for record in usable_records],
                        "subgraph_ids": sorted(subgraph_embeddings),
                        "router": router.name,
                    }
                ),
            },
        )
        if self.model_registry is not None:
            self.model_registry.register(manifest)
        return TrainedRouterArtifact(manifest=manifest, router=router)

    def load_router(self, manifest: ArtifactManifest) -> RouterPort:
        return pickle.loads(self.artifact_store.read_bytes(manifest))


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
            metadata={"provider": "local_evaluator", "metrics": metrics.__dict__},
        )
        return manifest, metrics

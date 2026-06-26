from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from latent_graphrag.adapters.routers.embedding_projector import EmbeddingProjectorRouter
from latent_graphrag.adapters.routers.mlp_classifier import MLPClassifierRouter
from latent_graphrag.application.label_service import RouterTrainingRecord
from latent_graphrag.core.ports import RouterPort


@dataclass(frozen=True)
class SklearnMLPClassifierTrainer:
    hidden_layer_sizes: tuple[int, ...] = (64,)
    random_state: int = 42
    max_iter: int = 300
    solver: str = "lbfgs"

    name = "sklearn_mlp_classifier_trainer"

    @property
    def params(self) -> dict[str, object]:
        return {
            "hidden_layer_sizes": list(self.hidden_layer_sizes),
            "random_state": self.random_state,
            "max_iter": self.max_iter,
            "solver": self.solver,
        }

    def train(
        self,
        question_embeddings: Sequence[Sequence[float]],
        records: Sequence[RouterTrainingRecord],
    ) -> RouterPort:
        return MLPClassifierRouter.train(
            question_embeddings,
            records,
            hidden_layer_sizes=self.hidden_layer_sizes,
            random_state=self.random_state,
            max_iter=self.max_iter,
            solver=self.solver,
        )


@dataclass(frozen=True)
class RidgeEmbeddingProjectorTrainer:
    name = "ridge_embedding_projector_trainer"

    @property
    def params(self) -> dict[str, object]:
        return {"projector": "ridge_cosine"}

    def train(
        self,
        question_embeddings: Sequence[Sequence[float]],
        records: Sequence[RouterTrainingRecord],
        subgraph_embeddings: dict[str, list[float]],
    ) -> RouterPort:
        return EmbeddingProjectorRouter.train(question_embeddings, records, subgraph_embeddings)

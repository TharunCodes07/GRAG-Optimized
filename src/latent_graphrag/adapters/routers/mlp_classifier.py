from __future__ import annotations

from collections.abc import Sequence

from sklearn.neural_network import MLPClassifier

from latent_graphrag.application.label_service import RouterTrainingRecord
from latent_graphrag.core.entities import RouteRequest, RouteResult


class MLPClassifierRouter:
    """Question-embedding to subgraph-id classifier for the first learned router."""

    name = "mlp_classifier_router"

    def __init__(
        self,
        model: MLPClassifier,
        labels: list[str],
        version: str = "mlp_classifier_router/v1",
    ) -> None:
        self.model = model
        self.labels = labels
        self.version = version

    @classmethod
    def train(
        cls,
        question_embeddings: Sequence[Sequence[float]],
        records: Sequence[RouterTrainingRecord],
        hidden_layer_sizes: tuple[int, ...] = (64,),
        random_state: int = 42,
        max_iter: int = 300,
        solver: str = "lbfgs",
    ) -> "MLPClassifierRouter":
        if len(question_embeddings) != len(records):
            raise ValueError("question_embeddings and records must have the same length")
        labels = [record.positive_subgraph_ids[0] for record in records]
        if len(set(labels)) < 2:
            raise ValueError("MLPClassifierRouter requires at least two positive subgraph classes")
        model = MLPClassifier(
            hidden_layer_sizes=hidden_layer_sizes,
            random_state=random_state,
            max_iter=max_iter,
            solver=solver,
        )
        model.fit(list(question_embeddings), labels)
        return cls(model=model, labels=sorted(set(labels)))

    def route(self, request: RouteRequest) -> list[RouteResult]:
        probabilities = self.model.predict_proba([request.question_embedding])[0]
        classes = list(self.model.classes_)
        ranked = sorted(zip(classes, probabilities), key=lambda item: item[1], reverse=True)
        return [
            RouteResult(
                subgraph_id=str(subgraph_id),
                score=float(score),
                router_name=self.name,
                debug={"model": "sklearn.MLPClassifier"},
            )
            for subgraph_id, score in ranked[: max(request.top_k, 1)]
        ]

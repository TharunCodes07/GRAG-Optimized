from __future__ import annotations

import math
from collections.abc import Sequence

from sklearn.linear_model import Ridge

from latent_graphrag.application.label_service import RouterTrainingRecord
from latent_graphrag.core.entities import RouteRequest, RouteResult


class EmbeddingProjectorRouter:
    name = "embedding_projector_router"
    version = "embedding_projector_router/v1"

    def __init__(self, model: Ridge, subgraph_embeddings: dict[str, list[float]]) -> None:
        self.model = model
        self.subgraph_embeddings = subgraph_embeddings

    @classmethod
    def train(
        cls,
        question_embeddings: Sequence[Sequence[float]],
        records: Sequence[RouterTrainingRecord],
        subgraph_embeddings: dict[str, list[float]],
    ) -> "EmbeddingProjectorRouter":
        if len(question_embeddings) != len(records):
            raise ValueError("question_embeddings and records must have the same length")
        x_rows = []
        y_rows = []
        for vector, record in zip(question_embeddings, records):
            positive_id = record.positive_subgraph_ids[0]
            target = subgraph_embeddings.get(positive_id)
            if target is None:
                continue
            x_rows.append(list(vector))
            y_rows.append(target)
        if not x_rows:
            raise ValueError("No projector training rows have matching subgraph embeddings")
        model = Ridge(alpha=1.0)
        model.fit(x_rows, y_rows)
        return cls(model, subgraph_embeddings)

    def route(self, request: RouteRequest) -> list[RouteResult]:
        predicted = list(map(float, self.model.predict([request.question_embedding])[0]))
        scored = [
            (
                subgraph_id,
                _cosine(predicted, embedding),
            )
            for subgraph_id, embedding in self.subgraph_embeddings.items()
        ]
        ranked = sorted(scored, key=lambda item: item[1], reverse=True)[: max(request.top_k, 1)]
        return [
            RouteResult(
                subgraph_id=subgraph_id,
                score=float(score),
                router_name=self.name,
                debug={"projector": "ridge_cosine"},
            )
            for subgraph_id, score in ranked
        ]


def _cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return dot / (left_norm * right_norm)

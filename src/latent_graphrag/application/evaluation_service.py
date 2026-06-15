from __future__ import annotations

from dataclasses import dataclass

from latent_graphrag.application.label_service import RouterTrainingRecord
from latent_graphrag.core.entities import RouteResult


@dataclass(frozen=True)
class RoutingEvaluation:
    routing_top1_accuracy: float
    routing_top3_accuracy: float
    gold_path_coverage_at_3: float
    average_retrieved_edges: float


class EvaluationService:
    def routing_metrics(
        self,
        records: list[RouterTrainingRecord],
        routes_by_question_id: dict[str, list[RouteResult]],
        edge_counts_by_subgraph_id: dict[str, int],
    ) -> RoutingEvaluation:
        if not records:
            return RoutingEvaluation(0.0, 0.0, 0.0, 0.0)

        top1 = 0
        top3 = 0
        coverage_sum = 0.0
        retrieved_edges_sum = 0

        for record in records:
            positives = set(record.positive_subgraph_ids)
            routes = routes_by_question_id.get(record.question_id, [])
            route_ids = [route.subgraph_id for route in routes]
            if route_ids[:1] and route_ids[0] in positives:
                top1 += 1
            if positives.intersection(route_ids[:3]):
                top3 += 1
            retrieved_edges_sum += sum(edge_counts_by_subgraph_id.get(subgraph_id, 0) for subgraph_id in route_ids[:3])
            coverage_sum += 1.0 if positives.intersection(route_ids[:3]) else 0.0

        total = len(records)
        return RoutingEvaluation(
            routing_top1_accuracy=top1 / total,
            routing_top3_accuracy=top3 / total,
            gold_path_coverage_at_3=coverage_sum / total,
            average_retrieved_edges=retrieved_edges_sum / total,
        )

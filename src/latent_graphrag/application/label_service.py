from __future__ import annotations

from dataclasses import dataclass

from latent_graphrag.core.entities import QuestionExample, SubgraphRef


@dataclass(frozen=True)
class RouterTrainingRecord:
    question_id: str
    question: str
    positive_subgraph_ids: list[str]
    gold_edge_ids: list[str]
    split: str


class GoldSubgraphLabelService:
    """Maps gold reasoning paths to subgraphs using edge-overlap coverage."""

    def __init__(self, min_coverage: float = 1.0) -> None:
        self.min_coverage = min_coverage

    def label(self, question: QuestionExample, subgraphs: list[SubgraphRef]) -> RouterTrainingRecord | None:
        gold_edge_ids = [t.edge_id for t in question.gold_triples]
        if not gold_edge_ids:
            return None

        gold_set = set(gold_edge_ids)
        positives: list[str] = []

        for sg in subgraphs:
            overlap = len(gold_set.intersection(sg.edge_ids))
            coverage = overlap / max(len(gold_set), 1)
            if coverage >= self.min_coverage:
                positives.append(sg.id)

        if not positives:
            return None

        return RouterTrainingRecord(
            question_id=question.id,
            question=question.question,
            positive_subgraph_ids=positives,
            gold_edge_ids=gold_edge_ids,
            split=question.split,
        )

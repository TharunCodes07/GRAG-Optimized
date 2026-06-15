from __future__ import annotations

from dataclasses import dataclass
from math import log

from latent_graphrag.core.entities import KnowledgeTriple, QuestionExample, SubgraphRef
from latent_graphrag.core.ports import GraphStorePort


@dataclass(frozen=True)
class RouterTrainingRecord:
    question_id: str
    question: str
    positive_subgraph_ids: list[str]
    gold_edge_ids: list[str]
    split: str
    answers: list[str] | None = None
    hard_negative_subgraph_ids: list[str] | None = None
    scores: dict[str, float] | None = None


class GoldSubgraphLabelService:
    """Maps gold reasoning paths to subgraphs using edge-overlap coverage."""

    def __init__(self, min_coverage: float = 1.0, compactness_alpha: float = 0.0) -> None:
        self.min_coverage = min_coverage
        self.compactness_alpha = compactness_alpha

    def label(self, question: QuestionExample, subgraphs: list[SubgraphRef]) -> RouterTrainingRecord | None:
        gold_edge_ids = [t.edge_id for t in question.gold_triples]
        if not gold_edge_ids:
            return None

        gold_set = set(gold_edge_ids)
        positives: list[tuple[str, float]] = []
        scored_negatives: list[tuple[str, float]] = []

        for sg in subgraphs:
            overlap = len(gold_set.intersection(sg.edge_ids))
            coverage = overlap / max(len(gold_set), 1)
            score = coverage - self.compactness_alpha * log(1 + len(sg.edge_ids))
            if coverage >= self.min_coverage:
                positives.append((sg.id, score))
            elif overlap > 0:
                scored_negatives.append((sg.id, score))

        if not positives:
            return None

        positives = sorted(positives, key=lambda item: item[1], reverse=True)
        scored_negatives = sorted(scored_negatives, key=lambda item: item[1], reverse=True)
        scores = {sg_id: score for sg_id, score in [*positives, *scored_negatives]}
        return RouterTrainingRecord(
            question_id=question.id,
            question=question.question,
            positive_subgraph_ids=[sg_id for sg_id, _ in positives],
            gold_edge_ids=gold_edge_ids,
            split=question.split,
            answers=question.answers,
            hard_negative_subgraph_ids=[sg_id for sg_id, _ in scored_negatives[:10]],
            scores=scores,
        )

    def label_with_graph_paths(
        self,
        question: QuestionExample,
        subgraphs: list[SubgraphRef],
        graph_store: GraphStorePort,
        max_hops: int = 3,
    ) -> RouterTrainingRecord | None:
        if question.gold_triples:
            return self.label(question, subgraphs)

        gold_triples = self._find_gold_path_triples(question, graph_store, max_hops=max_hops)
        if not gold_triples:
            return None

        enriched = QuestionExample(
            id=question.id,
            question=question.question,
            answers=question.answers,
            topic_entities=question.topic_entities,
            gold_triples=gold_triples,
            program=question.program,
            split=question.split,
        )
        return self.label(enriched, subgraphs)

    def build_records(
        self,
        questions: list[QuestionExample],
        subgraphs: list[SubgraphRef],
        graph_store: GraphStorePort,
        max_hops: int = 3,
    ) -> list[RouterTrainingRecord]:
        records: list[RouterTrainingRecord] = []
        for question in questions:
            record = self.label_with_graph_paths(question, subgraphs, graph_store, max_hops=max_hops)
            if record is not None:
                records.append(record)
        return records

    def _find_gold_path_triples(
        self,
        question: QuestionExample,
        graph_store: GraphStorePort,
        max_hops: int,
    ) -> list[KnowledgeTriple]:
        for topic in question.topic_entities:
            for answer in question.answers:
                paths = graph_store.find_paths(topic, answer, max_hops=max_hops)
                if paths:
                    return paths[0]
        return []

from __future__ import annotations

from dataclasses import dataclass

from latent_graphrag.core.entities import GraphSnapshot, KnowledgeTriple, QuestionExample
from latent_graphrag.core.ports import DatasetPort, GraphStorePort


@dataclass(frozen=True)
class IngestResult:
    triples: list[KnowledgeTriple]
    questions: list[QuestionExample]
    graph_snapshot: GraphSnapshot


class IngestService:
    def __init__(self, dataset: DatasetPort, graph_store: GraphStorePort) -> None:
        self.dataset = dataset
        self.graph_store = graph_store

    def ingest(self, splits: list[str] | None = None) -> IngestResult:
        triples = list(self.dataset.triples())
        self.graph_store.upsert_triples(triples)
        split_names = splits or ["train", "dev", "valid", "test"]
        questions: list[QuestionExample] = []
        for split in split_names:
            questions.extend(self.dataset.questions(split))
        if not questions:
            questions.extend(self.dataset.questions("all"))
        return IngestResult(triples=triples, questions=questions, graph_snapshot=self.graph_store.snapshot())

from __future__ import annotations

from collections.abc import Iterable

from latent_graphrag.core.entities import KnowledgeTriple, QuestionExample


class TinyFixtureDatasetAdapter:
    """Deterministic graph fixture used to validate the vertical slice."""

    name = "tiny_fixture"
    version = "v1"

    def __init__(self) -> None:
        self._triples = [
            KnowledgeTriple("Titanic", "directed_by", "James Cameron", {"source_dataset": self.name}),
            KnowledgeTriple("Titanic", "starred_actor", "Leonardo DiCaprio", {"source_dataset": self.name}),
            KnowledgeTriple("Leonardo DiCaprio", "born_in", "Los Angeles", {"source_dataset": self.name}),
            KnowledgeTriple("James Cameron", "born_in", "Kapuskasing", {"source_dataset": self.name}),
        ]
        self._questions = [
            QuestionExample(
                id="fixture_q1",
                question="Who directed Titanic?",
                answers=["James Cameron"],
                topic_entities=["Titanic"],
                gold_triples=[self._triples[0]],
                split="train",
            ),
            QuestionExample(
                id="fixture_q2",
                question="Where was the actor of Titanic born?",
                answers=["Los Angeles"],
                topic_entities=["Titanic"],
                gold_triples=[self._triples[1], self._triples[2]],
                split="train",
            ),
        ]

    def triples(self) -> Iterable[KnowledgeTriple]:
        return list(self._triples)

    def questions(self, split: str = "train") -> Iterable[QuestionExample]:
        if split == "all":
            return list(self._questions)
        return [q for q in self._questions if q.split == split]

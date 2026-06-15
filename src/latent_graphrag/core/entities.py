from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class KnowledgeTriple:
    subject: str
    relation: str
    object: str
    properties: dict[str, Any] = field(default_factory=dict)

    @property
    def edge_id(self) -> str:
        return f"{self.subject}::{self.relation}::{self.object}"

    def as_tuple(self) -> tuple[str, str, str]:
        return (self.subject, self.relation, self.object)


@dataclass(frozen=True)
class QuestionExample:
    id: str
    question: str
    answers: list[str]
    topic_entities: list[str] = field(default_factory=list)
    gold_triples: list[KnowledgeTriple] = field(default_factory=list)
    program: dict[str, Any] = field(default_factory=dict)
    split: str = "train"


@dataclass(frozen=True)
class SubgraphRef:
    id: str
    type: str
    node_ids: list[str]
    edge_ids: list[str]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Subgraph:
    ref: SubgraphRef
    triples: list[KnowledgeTriple]


@dataclass(frozen=True)
class GraphSnapshot:
    id: str
    triples: list[KnowledgeTriple]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RouteRequest:
    question: str
    question_embedding: list[float]
    top_k: int = 3
    topic_entities: list[str] = field(default_factory=list)
    filters: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RouteResult:
    subgraph_id: str
    score: float
    router_name: str
    debug: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AnswerEvidence:
    answer: str
    triples: list[KnowledgeTriple]
    subgraph_ids: list[str]
    confidence: float


@dataclass(frozen=True)
class VectorPoint:
    id: str
    vector: list[float]
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class VectorHit:
    id: str
    score: float
    payload: dict[str, Any] = field(default_factory=dict)

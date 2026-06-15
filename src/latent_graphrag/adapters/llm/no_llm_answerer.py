from __future__ import annotations

import re
from collections import defaultdict, deque
from collections.abc import Iterable

from latent_graphrag.core.entities import AnswerEvidence, KnowledgeTriple, Subgraph


RELATION_HINTS: dict[str, tuple[str, ...]] = {
    "directed_by": ("directed", "director"),
    "starred_actor": ("actor", "actors", "starring", "starred", "stars", "cast"),
    "born_in": ("born", "birthplace", "place of birth"),
    "written_by": ("written", "writer", "wrote"),
    "produced_by": ("produced", "producer"),
    "release_year": ("released", "release year", "year"),
    "has_genre": ("genre",),
}


class NoLLMAnswerer:
    """Exact graph answerer that never fabricates beyond evidence triples."""

    name = "no_llm_answerer"
    version = "v1"

    def answer(self, question: str, subgraphs: list[Subgraph]) -> AnswerEvidence:
        triples = list({t.edge_id: t for sg in subgraphs for t in sg.triples}.values())
        if not triples:
            return AnswerEvidence(answer="I could not find a grounded answer.", triples=[], subgraph_ids=[], confidence=0.0)

        relation_hints = _relation_hints(question, triples)
        topic_entities = _topic_entities(question, triples)
        evidence = _path_evidence(topic_entities, relation_hints, triples, max_hops=3) if len(relation_hints) > 1 else []
        if not evidence:
            evidence = _direct_evidence(topic_entities, relation_hints, triples)
        if not evidence:
            evidence = _path_evidence(topic_entities, relation_hints, triples, max_hops=3)
        if not evidence:
            evidence = [triples[0]]

        answers = _answers_from_evidence(topic_entities, relation_hints, evidence)
        answer = ", ".join(dict.fromkeys(answers)) if answers else evidence[-1].object
        confidence = 0.9 if relation_hints and topic_entities and answers else 0.45

        return AnswerEvidence(
            answer=answer,
            triples=evidence,
            subgraph_ids=[sg.ref.id for sg in subgraphs],
            confidence=confidence,
        )


def _normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _relation_hints(question: str, triples: Iterable[KnowledgeTriple]) -> list[str]:
    normalized_question = _normalize(question)
    relations = {triple.relation for triple in triples}
    hints: list[str] = []
    for relation in sorted(relations):
        relation_tokens = _normalize(relation)
        if relation_tokens and relation_tokens in normalized_question:
            hints.append(relation)
            continue
        for canonical, phrases in RELATION_HINTS.items():
            if relation == canonical and any(phrase in normalized_question for phrase in phrases):
                hints.append(relation)
                break
    return hints


def _topic_entities(question: str, triples: Iterable[KnowledgeTriple]) -> list[str]:
    normalized_question = f" {_normalize(question)} "
    entities = sorted({value for triple in triples for value in (triple.subject, triple.object)}, key=len, reverse=True)
    return [entity for entity in entities if f" {_normalize(entity)} " in normalized_question]


def _direct_evidence(
    topic_entities: list[str],
    relation_hints: list[str],
    triples: list[KnowledgeTriple],
) -> list[KnowledgeTriple]:
    if not topic_entities or not relation_hints:
        return []
    topic_set = set(topic_entities)
    relation_set = set(relation_hints)
    return [
        triple
        for triple in triples
        if triple.relation in relation_set and (triple.subject in topic_set or triple.object in topic_set)
    ]


def _path_evidence(
    topic_entities: list[str],
    relation_hints: list[str],
    triples: list[KnowledgeTriple],
    max_hops: int,
) -> list[KnowledgeTriple]:
    if not topic_entities or not relation_hints:
        return []

    adjacency: dict[str, list[KnowledgeTriple]] = defaultdict(list)
    for triple in triples:
        adjacency[triple.subject].append(triple)

    final_relations = set(relation_hints)
    queue: deque[tuple[str, list[KnowledgeTriple], set[str]]] = deque(
        (entity, [], {entity}) for entity in topic_entities
    )
    best_path: list[KnowledgeTriple] = []

    while queue:
        node, path, visited = queue.popleft()
        if len(path) >= max_hops:
            continue
        for triple in adjacency.get(node, []):
            next_path = [*path, triple]
            if triple.relation in final_relations and path:
                return next_path
            if triple.object not in visited:
                queue.append((triple.object, next_path, {*visited, triple.object}))
                if not best_path:
                    best_path = next_path
    return best_path


def _answers_from_evidence(
    topic_entities: list[str],
    relation_hints: list[str],
    evidence: list[KnowledgeTriple],
) -> list[str]:
    if not evidence:
        return []
    if len(evidence) > 1:
        return [evidence[-1].object]
    topic_set = set(topic_entities)
    relation_set = set(relation_hints)
    answers: list[str] = []
    for triple in evidence:
        if relation_set and triple.relation not in relation_set:
            continue
        if triple.subject in topic_set:
            answers.append(triple.object)
        elif triple.object in topic_set:
            answers.append(triple.subject)
        else:
            answers.append(triple.object)
    if answers:
        return answers
    return [evidence[-1].object]

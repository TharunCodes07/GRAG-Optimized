from __future__ import annotations

import re
from collections.abc import Iterable


RELATION_HINTS: dict[str, tuple[str, ...]] = {
    "directed_by": ("directed", "director"),
    "starred_actor": ("actor", "actors", "starring", "starred", "stars", "cast"),
    "born_in": ("born", "birthplace", "place of birth"),
    "written_by": ("written", "writer", "wrote"),
    "produced_by": ("produced", "producer"),
    "release_year": ("released", "release year", "year"),
    "has_genre": ("genre",),
}


def normalize_text(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def relation_hints(question: str, relations: Iterable[str]) -> list[str]:
    normalized_question = normalize_text(question)
    hints: list[str] = []
    for relation in sorted(set(relations)):
        relation_tokens = normalize_text(relation)
        if relation_tokens and relation_tokens in normalized_question:
            hints.append(relation)
            continue
        phrases = RELATION_HINTS.get(relation, ())
        if any(phrase in normalized_question for phrase in phrases):
            hints.append(relation)
    return hints


def topic_entities(question: str, entities: Iterable[str]) -> list[str]:
    normalized_question = f" {normalize_text(question)} "
    candidates = sorted(set(entities), key=len, reverse=True)
    return [entity for entity in candidates if f" {normalize_text(entity)} " in normalized_question]

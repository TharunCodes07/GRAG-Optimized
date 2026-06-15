from __future__ import annotations

import math
from collections import defaultdict
from typing import Any


class InMemoryVectorStore:
    name = "in_memory_vector_store"

    def __init__(self) -> None:
        self._collections: dict[str, list[tuple[list[float], dict[str, Any]]]] = defaultdict(list)

    def upsert(self, collection: str, vectors: list[list[float]], payloads: list[dict[str, Any]]) -> None:
        if len(vectors) != len(payloads):
            raise ValueError("vectors and payloads must have the same length")
        self._collections[collection] = [(list(vector), dict(payload)) for vector, payload in zip(vectors, payloads)]

    def search(
        self,
        collection: str,
        vector: list[float],
        top_k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        hits: list[dict[str, Any]] = []
        for stored_vector, payload in self._collections.get(collection, []):
            if filters and any(payload.get(key) != value for key, value in filters.items()):
                continue
            hits.append({"score": _cosine(vector, stored_vector), "payload": payload})
        return sorted(hits, key=lambda hit: hit["score"], reverse=True)[:top_k]


def _cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return float(dot / (left_norm * right_norm))

"""Reproducible sampling before truncation; stable IDs survive selection."""

from __future__ import annotations

import hashlib
import random
from collections import defaultdict
from typing import Sequence, TypeVar, Callable

T = TypeVar("T")


def stratified_sample(
    values: Sequence[T], limit: int | None, *, key: Callable[[T], str], seed: int = 42
) -> list[T]:
    if limit is not None and limit < 1:
        raise ValueError("Sample limit must be positive")
    if limit is None or limit >= len(values):
        return list(values)
    groups: dict[str, list[T]] = defaultdict(list)
    for value in values:
        groups[str(key(value))].append(value)
    rng = random.Random(seed)
    groups = dict(sorted(groups.items()))
    for group in groups.values():
        rng.shuffle(group)
    # Largest-remainder proportional allocation preserves the split distribution.
    quotas = {k: int(limit * len(g) / len(values)) for k, g in groups.items()}
    remainder = limit - sum(quotas.values())
    order = sorted(
        groups, key=lambda k: (-(limit * len(groups[k]) / len(values) - quotas[k]), k)
    )
    for k in order[:remainder]:
        quotas[k] += 1
    selected = [v for k, g in groups.items() for v in g[: quotas[k]]]
    rng.shuffle(selected)
    return selected


def question_partition(question: str) -> str:
    """Stable 80/10/10 question split for corpora exposing only a train file.

    Identical normalized questions cannot appear in different partitions.
    """
    bucket = (
        int(
            hashlib.sha256(" ".join(question.casefold().split()).encode()).hexdigest()[
                :8
            ],
            16,
        )
        % 100
    )
    return "train" if bucket < 80 else "dev" if bucket < 90 else "test"

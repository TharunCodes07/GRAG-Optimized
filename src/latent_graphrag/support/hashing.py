from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable


def stable_hash(raw: str, length: int = 16) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:length]


def edge_set_hash(edge_ids: Iterable[str] | dict[str, object], length: int = 16) -> str:
    if isinstance(edge_ids, dict):
        values = edge_ids.keys()
    else:
        values = edge_ids
    return stable_hash("\n".join(sorted(values)), length=length)


def slugify(value: str, max_length: int = 64) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip().lower()).strip("_")
    return (slug or "item")[:max_length]

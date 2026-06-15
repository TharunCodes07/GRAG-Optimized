from __future__ import annotations

import time
from typing import Any


class InMemoryCache:
    """Simple local cache for tests and local experiments.

    Production can swap this with RedisCache without changing application services.
    """

    name = "in_memory_cache"

    def __init__(self) -> None:
        self._values: dict[str, tuple[Any, float | None]] = {}

    def get(self, key: str) -> Any | None:
        item = self._values.get(key)
        if item is None:
            return None
        value, expires_at = item
        if expires_at is not None and time.time() > expires_at:
            self._values.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        expires_at = time.time() + ttl_seconds if ttl_seconds else None
        self._values[key] = (value, expires_at)

    def delete(self, key: str) -> None:
        self._values.pop(key, None)

from __future__ import annotations

import json
from typing import Any

from latent_graphrag.core.errors import ProviderConfigurationError


class RedisCache:
    name = "redis_cache"

    def __init__(self, url: str = "redis://localhost:6379/0") -> None:
        try:
            import redis
        except ImportError as exc:
            raise ProviderConfigurationError("Install the prod extra to use RedisCache.") from exc
        self.client = redis.Redis.from_url(url)

    def get(self, key: str) -> Any | None:
        value = self.client.get(key)
        if value is None:
            return None
        return json.loads(value)

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        payload = json.dumps(value, default=str)
        self.client.set(key, payload, ex=ttl_seconds)

    def delete(self, key: str) -> None:
        self.client.delete(key)

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from latent_graphrag.core.errors import ProviderUnavailableError


class ProviderFactory:
    """Registry-based provider creation.

    Keeps application services independent from concrete adapters.
    """

    def __init__(self) -> None:
        self._providers: dict[tuple[str, str], Callable[[dict[str, Any]], Any]] = {}

    def register(self, kind: str, name: str, builder: Callable[[dict[str, Any]], Any]) -> None:
        self._providers[(kind, name)] = builder

    def create(self, kind: str, cfg: dict[str, Any]) -> Any:
        provider_name = cfg.get("provider")
        key = (kind, provider_name)
        if key not in self._providers:
            available = sorted(name for k, name in self._providers if k == kind)
            raise ProviderUnavailableError(f"No provider registered for {kind}={provider_name}. Available: {available}")
        return self._providers[key](cfg)

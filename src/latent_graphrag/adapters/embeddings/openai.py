from __future__ import annotations

from collections.abc import Sequence

from latent_graphrag.adapters.openai_compatible import OpenAICompatibleClient
from latent_graphrag.core.errors import ProviderRequestError


class OpenAICompatibleEmbedder:
    """Text embedder backed by OpenAI-compatible `/embeddings` APIs."""

    name = "openai_compatible"

    def __init__(
        self,
        model_name: str = "text-embedding-3-small",
        api_key: str | None = None,
        api_key_env: str = "OPENAI_API_KEY",
        base_url: str = "https://api.openai.com/v1",
        dimensions: int | None = None,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.model_name = model_name
        self.dimensions = dimensions
        self.version = f"{base_url.rstrip('/')}/embeddings:{model_name}:{dimensions or 'default'}"
        self._dimension = dimensions
        self._client = OpenAICompatibleClient(
            api_key=api_key,
            api_key_env=api_key_env,
            base_url=base_url,
            timeout_seconds=timeout_seconds,
        )

    @property
    def dimension(self) -> int:
        if self._dimension is None:
            raise ProviderRequestError("OpenAI embedding dimension is unknown until the first embed call.")
        return self._dimension

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        if any(not text.strip() for text in texts):
            raise ValueError("OpenAI embeddings do not accept empty input strings.")

        payload: dict[str, object] = {"model": self.model_name, "input": list(texts)}
        if self.dimensions is not None:
            payload["dimensions"] = self.dimensions
        response = self._client.post_json("embeddings", payload)
        data = response.get("data")
        if not isinstance(data, list):
            raise ProviderRequestError("Embedding response missing data list.")
        ordered = sorted(data, key=lambda item: item.get("index", 0))
        vectors = [list(map(float, item["embedding"])) for item in ordered]
        if vectors:
            self._dimension = len(vectors[0])
        return vectors

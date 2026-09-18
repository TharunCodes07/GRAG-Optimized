from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Sequence


@dataclass(slots=True)
class EmbeddingResult:
    vectors: list[list[float]]
    model: str
    raw: dict[str, Any] = field(default_factory=dict)
    usage: dict[str, Any] = field(default_factory=dict)


class EmbeddingAdapter(ABC):
    """Common interface for embedding providers."""

    @abstractmethod
    def embed_texts(self, texts: Sequence[str]) -> EmbeddingResult:
        raise NotImplementedError

    def embed_text(self, text: str) -> list[float]:
        result = self.embed_texts([text])
        if not result.vectors:
            raise ValueError("Embedding provider returned no vectors")
        return result.vectors[0]

    def _task_text(self, text: str, task: str) -> str:
        model = str(
            getattr(self, "model_name", "")
            or getattr(getattr(self, "config", None), "model", "")
        )
        if "nomic" in model.casefold():
            prefix = task + ": "
            return text if text.startswith(prefix) else prefix + text
        return text

    def embed_documents(self, texts: Sequence[str]) -> EmbeddingResult:
        return self.embed_texts(
            [self._task_text(str(t), "search_document") for t in texts]
        )

    def embed_queries(self, texts: Sequence[str]) -> EmbeddingResult:
        return self.embed_texts(
            [self._task_text(str(t), "search_query") for t in texts]
        )

    def embed_query(self, text: str) -> list[float]:
        return self.embed_queries([text]).vectors[0]

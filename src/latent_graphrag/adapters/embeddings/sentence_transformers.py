from __future__ import annotations

from collections.abc import Sequence


class SentenceTransformerEmbedder:
    """Optional production-style embedder loaded lazily to avoid import cost."""

    name = "sentence_transformers"

    def __init__(self, model_name: str, model_revision: str | None = None, normalize: bool = True) -> None:
        self.model_name = model_name
        self.model_revision = model_revision
        self.normalize = normalize
        self.version = f"{model_name}:{model_revision or 'default'}"
        self._model = None

    @property
    def dimension(self) -> int:
        model = self._load_model()
        return int(model.get_sentence_embedding_dimension())

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._load_model()
        vectors = model.encode(list(texts), normalize_embeddings=self.normalize)
        return [list(map(float, vector)) for vector in vectors]

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name, revision=self.model_revision)
        return self._model

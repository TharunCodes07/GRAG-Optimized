from __future__ import annotations

from typing import Any

from latent_graphrag.core.errors import ProviderConfigurationError


class QdrantVectorStore:
    name = "qdrant"

    def __init__(self, url: str, collection_distance: str = "Cosine") -> None:
        try:
            from qdrant_client import QdrantClient
            from qdrant_client.models import Distance
        except ImportError as exc:
            raise ProviderConfigurationError("Install the prod extra to use QdrantVectorStore.") from exc
        self.client = QdrantClient(url=url)
        self._distance = getattr(Distance, collection_distance.upper())

    def upsert(self, collection: str, vectors: list[list[float]], payloads: list[dict[str, Any]]) -> None:
        if not vectors:
            return
        from qdrant_client.models import PointStruct, VectorParams

        existing = [item.name for item in self.client.get_collections().collections]
        if collection not in existing:
            self.client.create_collection(
                collection_name=collection,
                vectors_config=VectorParams(size=len(vectors[0]), distance=self._distance),
            )
        points = [
            PointStruct(id=idx, vector=vector, payload=payload)
            for idx, (vector, payload) in enumerate(zip(vectors, payloads))
        ]
        self.client.upsert(collection_name=collection, points=points)

    def search(
        self,
        collection: str,
        vector: list[float],
        top_k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if filters:
            raise NotImplementedError("Qdrant metadata filters are not wired yet.")
        hits = self.client.search(collection_name=collection, query_vector=vector, limit=top_k)
        return [{"score": float(hit.score), "payload": hit.payload or {}} for hit in hits]

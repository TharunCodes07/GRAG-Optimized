from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np


class FaissVectorStore:
    """Persistent local vector index.

    Uses FAISS when available; otherwise falls back to exact NumPy search while
    preserving the same adapter boundary and on-disk collection files.
    """

    name = "faiss"

    def __init__(self, root: str | Path = "artifacts/vector_indexes") -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._collections: dict[str, tuple[np.ndarray, list[dict[str, Any]]]] = {}
        try:
            import faiss  # type: ignore
        except ImportError:
            faiss = None
        self._faiss = faiss
        self._indexes: dict[str, Any] = {}

    def upsert(self, collection: str, vectors: list[list[float]], payloads: list[dict[str, Any]]) -> None:
        if len(vectors) != len(payloads):
            raise ValueError("vectors and payloads must have the same length")
        matrix = np.asarray(vectors, dtype="float32")
        if matrix.size:
            matrix = _normalize_rows(matrix)
        self._collections[collection] = (matrix, [dict(payload) for payload in payloads])
        self._write_collection(collection)
        if self._faiss is not None and len(matrix):
            index = self._faiss.IndexFlatIP(matrix.shape[1])
            index.add(matrix)
            self._indexes[collection] = index

    def search(
        self,
        collection: str,
        vector: list[float],
        top_k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        matrix, payloads = self._load_collection(collection)
        if not len(matrix):
            return []
        query = _normalize_rows(np.asarray([vector], dtype="float32"))
        if self._faiss is not None and collection in self._indexes and not filters:
            scores, indexes = self._indexes[collection].search(query, top_k)
            return [
                {"score": float(score), "payload": payloads[int(idx)]}
                for score, idx in zip(scores[0], indexes[0])
                if idx >= 0
            ]
        scores = matrix @ query[0]
        ranked = np.argsort(-scores)
        hits: list[dict[str, Any]] = []
        for idx in ranked:
            payload = payloads[int(idx)]
            if filters and any(payload.get(key) != value for key, value in filters.items()):
                continue
            hits.append({"score": float(scores[int(idx)]), "payload": payload})
            if len(hits) >= top_k:
                break
        return hits

    def _write_collection(self, collection: str) -> None:
        matrix, payloads = self._collections[collection]
        path = self._collection_dir(collection)
        path.mkdir(parents=True, exist_ok=True)
        np.save(path / "vectors.npy", matrix)
        (path / "payloads.json").write_text(json.dumps(payloads, indent=2, sort_keys=True), encoding="utf-8")

    def _load_collection(self, collection: str) -> tuple[np.ndarray, list[dict[str, Any]]]:
        if collection in self._collections:
            return self._collections[collection]
        path = self._collection_dir(collection)
        vectors_path = path / "vectors.npy"
        payloads_path = path / "payloads.json"
        if not vectors_path.exists() or not payloads_path.exists():
            return np.asarray([], dtype="float32"), []
        matrix = np.load(vectors_path)
        payloads = json.loads(payloads_path.read_text(encoding="utf-8"))
        self._collections[collection] = (matrix, payloads)
        if self._faiss is not None and len(matrix):
            index = self._faiss.IndexFlatIP(matrix.shape[1])
            index.add(matrix)
            self._indexes[collection] = index
        return self._collections[collection]

    def _collection_dir(self, collection: str) -> Path:
        safe = "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in collection)
        return self.root / safe


def _normalize_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def stable_json_hash(value: Any) -> str:
    """Return a deterministic sha256 hash for JSON-serializable values."""
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(frozen=True)
class VersionRef:
    """Small reference to a versioned dependency."""

    artifact_id: str
    artifact_type: str
    content_hash: str | None = None


@dataclass(frozen=True)
class ArtifactManifest:
    """Manifest stored beside every expensive/reproducible artifact."""

    artifact_id: str
    artifact_type: str
    version: str
    path: str
    created_at: str = field(default_factory=utc_now_iso)
    code_version: str = "git:unknown"
    config_hash: str = ""
    content_hash: str = ""
    depends_on: list[VersionRef] = field(default_factory=list)
    provider: str | None = None
    params: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CacheEntry:
    key: str
    value: Any
    expires_at_epoch: float | None = None


class CacheKeyBuilder:
    """Centralized key builder so cache invalidation is consistent."""

    @staticmethod
    def question_embedding(embedder_version: str, normalized_question: str) -> str:
        return f"qemb:{embedder_version}:{stable_json_hash(normalized_question)}"

    @staticmethod
    def route(
        router_version: str,
        embedder_version: str,
        graph_snapshot_id: str,
        subgraph_registry_id: str,
        normalized_question: str,
        top_k: int,
        topic_entities: list[str] | None = None,
        filters: dict[str, Any] | None = None,
    ) -> str:
        payload = {
            "q": normalized_question,
            "top_k": top_k,
            "router": router_version,
            "embedder": embedder_version,
            "graph": graph_snapshot_id,
            "registry": subgraph_registry_id,
            "topic_entities": topic_entities or [],
            "filters": filters or {},
        }
        return f"route:{stable_json_hash(payload)}"

    @staticmethod
    def subgraph(graph_snapshot_id: str, subgraph_registry_id: str, subgraph_id: str) -> str:
        return f"subgraph:{graph_snapshot_id}:{subgraph_registry_id}:{subgraph_id}"

    @staticmethod
    def artifact_signature(step_name: str, inputs: dict[str, Any]) -> str:
        return f"artifact_sig:{step_name}:{stable_json_hash(inputs)}"

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.adapters.storage.graph_store import GraphEdge, GraphNode


@dataclass(slots=True)
class Region:
    id: str
    node_ids: set[str]
    level: int = 0
    parent_id: str | None = None


@dataclass(slots=True)
class CapsuleStats:
    node_count: int = 0
    edge_count: int = 0
    hub_count: int = 0
    density: float = 0.0
    connected_component_ratio: float = 1.0
    overlap_ratio: float = 0.0


@dataclass(slots=True)
class GraphCapsule:
    id: str
    anchor_id: str
    region_id: str
    node_ids: set[str]
    edge_ids: set[str]
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    level: int = 0
    boundary_node_ids: set[str] = field(default_factory=set)
    relation_types: set[str] = field(default_factory=set)
    source_document_ids: set[str] = field(default_factory=set)
    summary: str = ""
    stats: CapsuleStats = field(default_factory=CapsuleStats)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.relation_types:
            self.relation_types = {edge.type for edge in self.edges}
        if not self.source_document_ids:
            source_ids = set()
            for edge in self.edges:
                source_id = edge.properties.get("source_document_id") or edge.properties.get("document_id")
                if source_id:
                    source_ids.add(str(source_id))
            for node in self.nodes:
                source_id = node.properties.get("source_document_id") or node.properties.get("document_id")
                if source_id:
                    source_ids.add(str(source_id))
            self.source_document_ids = source_ids
        if not self.summary:
            self.summary = capsule_summary(self)


@dataclass(slots=True)
class CapsuleCandidate:
    capsule: GraphCapsule
    score: float
    text_score: float = 0.0
    entity_score: float = 0.0
    structural_score: float = 0.0
    source_score: float = 0.0
    proximity_score: float = 0.0
    seed_score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


def relation_label(relation_type: str) -> str:
    """Readable relation text for embedding: ``STARRED_ACTORS`` -> ``starred actors``."""
    return " ".join(str(relation_type).replace("_", " ").replace("-", " ").lower().split())


_SUMMARY_MAX_ENTITIES = 40
_SUMMARY_MAX_CHARS = 1800


def capsule_summary(capsule: GraphCapsule) -> str:
    """Embedding text describing what a capsule is about.

    Entities are ordered by connectivity inside the capsule (the anchor
    first), not by ID, and relation labels are written as words; capsule/node
    IDs are left out because they carry no meaning for the text encoder.
    """
    degree: dict[str, int] = {}
    relation_counts: dict[str, int] = {}
    for edge in capsule.edges:
        degree[edge.source_id] = degree.get(edge.source_id, 0) + 1
        degree[edge.target_id] = degree.get(edge.target_id, 0) + 1
        relation_counts[edge.type] = relation_counts.get(edge.type, 0) + 1
    if not relation_counts:
        relation_counts = {relation: 0 for relation in capsule.relation_types}

    def display(node: GraphNode) -> str:
        return " ".join(str(node.properties.get("name") or node.id).split())

    by_id = {node.id: node for node in capsule.nodes}
    entities = [node for node in capsule.nodes if "Chunk" not in node.labels]
    entities.sort(
        key=lambda node: (
            node.id != capsule.anchor_id,
            -degree.get(node.id, 0),
            display(node).lower(),
        )
    )
    names = list(dict.fromkeys(display(node) for node in entities))[
        :_SUMMARY_MAX_ENTITIES
    ]
    relations = [
        relation_label(relation)
        for relation, _ in sorted(
            relation_counts.items(), key=lambda item: (-item[1], item[0])
        )[:12]
    ]
    anchor = by_id.get(capsule.anchor_id)
    anchor_name = display(anchor) if anchor is not None else str(capsule.anchor_id)

    parts = [f"About {anchor_name}."]
    if names:
        parts.append(f"Entities: {', '.join(names)}.")
    if relations:
        parts.append(f"Relations: {', '.join(relations)}.")
    chunks = sorted(
        (node for node in capsule.nodes if node.properties.get("text")),
        key=lambda node: (-degree.get(node.id, 0), node.id),
    )[:3]
    if chunks:
        parts.append(
            "Source text: "
            + " | ".join(
                " ".join(str(node.properties["text"]).split())[:350] for node in chunks
            )
        )
    return " ".join(parts)[:_SUMMARY_MAX_CHARS]

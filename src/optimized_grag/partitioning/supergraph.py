from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations

from src.optimized_grag.partitioning.types import GraphCapsule

_MAX_MEMBERSHIPS_PER_NODE = 8
_MAX_PORTAL_ENDPOINTS = 4


@dataclass(slots=True)
class CapsuleSupergraph:
    adjacency: dict[str, dict[str, float]] = field(default_factory=dict)

    portal_edge_ids: set[str] = field(default_factory=set)
    node_owner: dict[str, str] = field(default_factory=dict)

    def neighbors(self, capsule_id: str) -> dict[str, float]:
        return self.adjacency.get(capsule_id, {})


def build_capsule_supergraph(
    capsules: list[GraphCapsule], *, graph=None
) -> CapsuleSupergraph:
    """Build only real capsule links via inverted membership indexes.

    With ``graph``: two capsules are linked by every node they share and by
    every portal fact (an edge contained in no capsule) joining them. Node
    memberships are capped per node so a hub that sits in hundreds of
    capsules cannot create a quadratic number of links. Without ``graph``
    the legacy shared-node/shared-source overlap score is used.
    """
    if graph is not None:
        capsules_by_node: dict[str, list[GraphCapsule]] = defaultdict(list)
        covered_edges: set[str] = set()
        for capsule in sorted(capsules, key=lambda c: c.id):
            for node in capsule.node_ids:
                capsules_by_node[node].append(capsule)
            covered_edges.update(capsule.edge_ids)
        # Smallest (most specific) capsules first; ID keeps it deterministic.
        members: dict[str, list[str]] = {
            node: [
                capsule.id
                for capsule in sorted(
                    owners, key=lambda c: (len(c.node_ids), c.id)
                )[:_MAX_MEMBERSHIPS_PER_NODE]
            ]
            for node, owners in capsules_by_node.items()
        }
        pair_scores: dict[tuple[str, str], float] = defaultdict(float)
        for capsule_ids in members.values():
            for left_id, right_id in combinations(sorted(capsule_ids), 2):
                pair_scores[(left_id, right_id)] += 1.0
        portal_edge_ids = set(graph.edges) - covered_edges
        for edge_id in sorted(portal_edge_ids):
            edge = graph.edges[edge_id]
            left_ids = members.get(edge.source_id, [])[:_MAX_PORTAL_ENDPOINTS]
            right_ids = members.get(edge.target_id, [])[:_MAX_PORTAL_ENDPOINTS]
            for left_id in left_ids:
                for right_id in right_ids:
                    if left_id != right_id:
                        key = (min(left_id, right_id), max(left_id, right_id))
                        pair_scores[key] += 1.0
        adjacency: dict[str, dict[str, float]] = defaultdict(dict)
        for (left_id, right_id), score in sorted(pair_scores.items()):
            adjacency[left_id][right_id] = score
            adjacency[right_id][left_id] = score
        return CapsuleSupergraph(
            adjacency=dict(adjacency),
            portal_edge_ids=portal_edge_ids,
            node_owner={node: ids[0] for node, ids in members.items() if ids},
        )
    capsules_by_node: dict[str, list[str]] = defaultdict(list)
    capsules_by_source: dict[str, list[str]] = defaultdict(list)
    for capsule in capsules:
        for node_id in capsule.node_ids:
            capsules_by_node[node_id].append(capsule.id)
        for source_id in capsule.source_document_ids:
            capsules_by_source[source_id].append(capsule.id)

    pair_scores: dict[tuple[str, str], float] = defaultdict(float)
    for capsule_ids in capsules_by_node.values():
        for left_id, right_id in combinations(sorted(set(capsule_ids)), 2):
            pair_scores[(left_id, right_id)] += 1.0
    for capsule_ids in capsules_by_source.values():
        for left_id, right_id in combinations(sorted(set(capsule_ids)), 2):
            pair_scores[(left_id, right_id)] += 0.5

    adjacency: dict[str, dict[str, float]] = defaultdict(dict)
    for (left_id, right_id), score in sorted(pair_scores.items()):
        adjacency[left_id][right_id] = score
        adjacency[right_id][left_id] = score
    return CapsuleSupergraph(adjacency=dict(adjacency))

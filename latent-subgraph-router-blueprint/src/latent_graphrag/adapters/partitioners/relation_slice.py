from __future__ import annotations

import hashlib
from collections import defaultdict
from typing import Iterable

from latent_graphrag.core.entities import GraphSnapshot, SubgraphRef


def _stable_hash(values: list[str]) -> str:
    joined = "\n".join(sorted(values))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]


class RelationSlicePartitioner:
    name = "relation_slice"

    def partition(self, graph: GraphSnapshot) -> Iterable[SubgraphRef]:
        by_relation: dict[str, list] = defaultdict(list)
        for t in graph.triples:
            by_relation[t.relation].append(t)

        for relation, triples in by_relation.items():
            edge_ids = [t.edge_id for t in triples]
            nodes = sorted({x for t in triples for x in (t.subject, t.object)})
            sg_id = f"sg_rel_{relation}_{_stable_hash(edge_ids)}"
            yield SubgraphRef(
                id=sg_id,
                type="relation_slice",
                node_ids=nodes,
                edge_ids=edge_ids,
                metadata={"relation": relation, "graph_snapshot_id": graph.id},
            )

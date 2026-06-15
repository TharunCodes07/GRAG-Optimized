from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from latent_graphrag.core.entities import GraphSnapshot, SubgraphRef
from latent_graphrag.support.hashing import edge_set_hash, slugify


class RelationSlicePartitioner:
    name = "relation_slice"

    def partition(self, graph: GraphSnapshot) -> Iterable[SubgraphRef]:
        by_relation: dict[str, list] = defaultdict(list)
        for t in graph.triples:
            by_relation[t.relation].append(t)

        for relation, triples in by_relation.items():
            edge_ids = [t.edge_id for t in triples]
            nodes = sorted({x for t in triples for x in (t.subject, t.object)})
            sg_id = f"sg_rel_{slugify(relation)}_{edge_set_hash(edge_ids)}"
            yield SubgraphRef(
                id=sg_id,
                type="relation_slice",
                node_ids=nodes,
                edge_ids=edge_ids,
                metadata={
                    "relation": relation,
                    "relations": [relation],
                    "graph_snapshot_id": graph.id,
                    "node_count": len(nodes),
                    "edge_count": len(edge_ids),
                    "edge_hash": edge_set_hash(edge_ids),
                },
            )

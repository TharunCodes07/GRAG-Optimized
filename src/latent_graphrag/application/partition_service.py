from __future__ import annotations

from collections.abc import Iterable

from latent_graphrag.core.entities import GraphSnapshot, SubgraphRef
from latent_graphrag.core.ports import SubgraphPartitionerPort
from latent_graphrag.support.hashing import edge_set_hash


class SubgraphDeduplicationService:
    """Deduplicate subgraphs by edge set while preserving useful metadata."""

    def deduplicate(self, refs: Iterable[SubgraphRef]) -> list[SubgraphRef]:
        by_hash: dict[str, SubgraphRef] = {}
        for ref in refs:
            digest = edge_set_hash(ref.edge_ids)
            existing = by_hash.get(digest)
            if existing is None:
                by_hash[digest] = self._with_hash(ref, digest)
                continue
            by_hash[digest] = self._merge(existing, ref, digest)
        return sorted(by_hash.values(), key=lambda ref: (ref.type, ref.id))

    def _with_hash(self, ref: SubgraphRef, digest: str) -> SubgraphRef:
        metadata = {**ref.metadata, "edge_hash": digest}
        return SubgraphRef(
            id=ref.id,
            type=ref.type,
            node_ids=sorted(set(ref.node_ids)),
            edge_ids=sorted(set(ref.edge_ids)),
            metadata=metadata,
        )

    def _merge(self, existing: SubgraphRef, duplicate: SubgraphRef, digest: str) -> SubgraphRef:
        merged_types = sorted(
            {
                existing.type,
                duplicate.type,
                *existing.metadata.get("merged_types", []),
                *duplicate.metadata.get("merged_types", []),
            }
        )
        source_ids = sorted(
            {
                existing.id,
                duplicate.id,
                *existing.metadata.get("source_ids", []),
                *duplicate.metadata.get("source_ids", []),
            }
        )
        metadata = {
            **existing.metadata,
            "edge_hash": digest,
            "merged_types": merged_types,
            "source_ids": source_ids,
        }
        return SubgraphRef(
            id=existing.id,
            type=existing.type,
            node_ids=sorted(set(existing.node_ids).union(duplicate.node_ids)),
            edge_ids=sorted(set(existing.edge_ids).union(duplicate.edge_ids)),
            metadata=metadata,
        )


class PartitionService:
    def __init__(
        self,
        partitioners: Iterable[SubgraphPartitionerPort],
        dedupe: bool = True,
    ) -> None:
        self.partitioners = list(partitioners)
        self.dedupe = dedupe
        self.deduper = SubgraphDeduplicationService()

    def partition(self, graph: GraphSnapshot) -> list[SubgraphRef]:
        refs: list[SubgraphRef] = []
        for partitioner in self.partitioners:
            refs.extend(partitioner.partition(graph))
        if not self.dedupe:
            return sorted(refs, key=lambda ref: (ref.type, ref.id))
        return self.deduper.deduplicate(refs)

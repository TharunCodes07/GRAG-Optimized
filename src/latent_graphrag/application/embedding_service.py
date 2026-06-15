from __future__ import annotations

from latent_graphrag.core.entities import KnowledgeTriple, SubgraphRef
from latent_graphrag.core.ports import TextEmbedderPort


class SubgraphTextEmbeddingService:
    def __init__(self, embedder: TextEmbedderPort, triples: list[KnowledgeTriple]) -> None:
        self.embedder = embedder
        self._edge_to_triple = {triple.edge_id: triple for triple in triples}

    def embed_subgraphs(self, subgraphs: list[SubgraphRef]) -> list[list[float]]:
        texts = [self.subgraph_text(ref) for ref in subgraphs]
        return self.embedder.embed(texts)

    def subgraph_text(self, ref: SubgraphRef) -> str:
        triples = [self._edge_to_triple[edge_id] for edge_id in ref.edge_ids if edge_id in self._edge_to_triple]
        if not triples:
            return "empty subgraph"
        relation_text = ", ".join(sorted({triple.relation for triple in triples}))
        evidence = "; ".join(f"{t.subject} {t.relation} {t.object}" for t in triples[:200])
        return f"type={ref.type}; relations={relation_text}; evidence={evidence}"

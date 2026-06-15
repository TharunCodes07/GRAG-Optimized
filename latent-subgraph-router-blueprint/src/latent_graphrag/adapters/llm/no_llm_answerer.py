from __future__ import annotations

from latent_graphrag.core.entities import AnswerEvidence, Subgraph


class NoLLMAnswerer:
    """Safe fallback answerer. Returns evidence-only response."""

    name = "no_llm_answerer"
    version = "v1"

    def answer(self, question: str, subgraphs: list[Subgraph]) -> AnswerEvidence:
        triples = [t for sg in subgraphs for t in sg.triples]
        if not triples:
            return AnswerEvidence(answer="I could not find a grounded answer.", triples=[], subgraph_ids=[], confidence=0.0)
        # MVP placeholder: real implementation should use relation/entity intent.
        first = triples[0]
        return AnswerEvidence(
            answer=first.object,
            triples=[first],
            subgraph_ids=[sg.ref.id for sg in subgraphs],
            confidence=0.3,
        )

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from latent_graphrag.adapters.openai_compatible import OpenAICompatibleClient
from latent_graphrag.core.entities import AnswerEvidence, KnowledgeTriple, Subgraph
from latent_graphrag.core.errors import ProviderRequestError


class OpenAIResponsesAnswerer:
    """Grounded answer generator backed by OpenAI-compatible `/responses` APIs."""

    name = "openai_responses_answerer"

    def __init__(
        self,
        model_name: str = "gpt-5-mini",
        api_key: str | None = None,
        api_key_env: str = "OPENAI_API_KEY",
        base_url: str = "https://api.openai.com/v1",
        timeout_seconds: float = 60.0,
    ) -> None:
        self.model_name = model_name
        self.version = f"{base_url.rstrip('/')}/responses:{model_name}"
        self._client = OpenAICompatibleClient(
            api_key=api_key,
            api_key_env=api_key_env,
            base_url=base_url,
            timeout_seconds=timeout_seconds,
        )

    def answer(self, question: str, subgraphs: Sequence[Subgraph]) -> AnswerEvidence:
        triples = list({triple.edge_id: triple for sg in subgraphs for triple in sg.triples}.values())
        if not triples:
            return AnswerEvidence(answer="I could not find a grounded answer.", triples=[], subgraph_ids=[], confidence=0.0)

        response = self._client.post_json(
            "responses",
            {
                "model": self.model_name,
                "input": _prompt(question, triples),
            },
        )
        text = _extract_output_text(response).strip()
        if not text:
            raise ProviderRequestError("Responses API returned no output text.")
        return AnswerEvidence(
            answer=text,
            triples=triples,
            subgraph_ids=[sg.ref.id for sg in subgraphs],
            confidence=0.75,
        )


def _prompt(question: str, triples: list[KnowledgeTriple]) -> str:
    evidence_lines = "\n".join(f"- ({t.subject}, {t.relation}, {t.object})" for t in triples)
    return (
        "Answer the question using only the evidence triples. "
        "If the answer is not supported, say: I could not find a grounded answer.\n\n"
        f"Question: {question}\n\nEvidence triples:\n{evidence_lines}\n\nAnswer:"
    )


def _extract_output_text(response: dict[str, Any]) -> str:
    output_text = response.get("output_text")
    if isinstance(output_text, str):
        return output_text

    parts: list[str] = []
    for item in response.get("output", []):
        if item.get("type") != "message":
            continue
        for content in item.get("content", []):
            if content.get("type") in {"output_text", "text"} and isinstance(content.get("text"), str):
                parts.append(content["text"])
    return "\n".join(parts)

from latent_graphrag.adapters.embeddings.openai import OpenAICompatibleEmbedder
from latent_graphrag.adapters.llm.openai_responses_answerer import OpenAIResponsesAnswerer
from latent_graphrag.core.entities import KnowledgeTriple, Subgraph, SubgraphRef


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def post_json(self, path, payload):
        self.calls.append((path, payload))
        return self.response


def test_openai_compatible_embedder_posts_embedding_request():
    embedder = OpenAICompatibleEmbedder(api_key="test-key", model_name="text-embedding-3-small")
    embedder._client = FakeClient(
        {
            "data": [
                {"index": 1, "embedding": [0.0, 1.0]},
                {"index": 0, "embedding": [1.0, 0.0]},
            ]
        }
    )

    vectors = embedder.embed(["a", "b"])

    assert vectors == [[1.0, 0.0], [0.0, 1.0]]
    assert embedder.dimension == 2
    assert embedder._client.calls[0][0] == "embeddings"
    assert embedder._client.calls[0][1]["model"] == "text-embedding-3-small"


def test_openai_responses_answerer_uses_evidence_prompt():
    triple = KnowledgeTriple("Titanic", "directed_by", "James Cameron")
    subgraph = Subgraph(
        ref=SubgraphRef("sg1", "fixture", ["Titanic", "James Cameron"], [triple.edge_id]),
        triples=[triple],
    )
    answerer = OpenAIResponsesAnswerer(api_key="test-key", model_name="gpt-5-mini")
    answerer._client = FakeClient({"output_text": "James Cameron"})

    answer = answerer.answer("Who directed Titanic?", [subgraph])

    assert answer.answer == "James Cameron"
    assert answer.triples == [triple]
    path, payload = answerer._client.calls[0]
    assert path == "responses"
    assert payload["model"] == "gpt-5-mini"
    assert "(Titanic, directed_by, James Cameron)" in payload["input"]

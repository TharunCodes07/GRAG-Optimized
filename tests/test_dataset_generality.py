"""Shared retrieval must work without MetaQA annotations or relation names."""

import json

import numpy as np
import pytest

from src.adapters.embedding import EmbeddingAdapter, EmbeddingResult
from src.adapters.storage.graph_store import InMemoryGraphStore
from src.adapters.storage.vector_store import InMemoryVectorStore
from src.optimized_grag import OptimizedGraphRAG, OptimizedGraphRAGConfig
from src.optimized_grag.models.relation_plan import RelationPlanModel


def test_answer_contract_is_explicit_and_independent_of_question_labels():
    from src.helpers.qa_prompt import evidence_qa_prompt
    from scripts.run_grag_evaluation import DATASETS
    from src.g_rag.types import GraphRAGConfig

    for config_type in (GraphRAGConfig, OptimizedGraphRAGConfig):
        assert config_type().answer_cardinality == "auto"
        with pytest.raises(ValueError, match="answer_cardinality"):
            config_type(answer_cardinality="from_gold")
    for key in ("normal_config", "optimized_config"):
        assert DATASETS["metaqa_3hop"][key].answer_cardinality == "set"
        assert DATASETS["2wiki"][key].answer_cardinality == "auto"
        assert DATASETS["multihop_rag"][key].answer_cardinality == "auto"
    # The same singular-looking question can have several valid KB answers.
    question = "Who works at Aurora Observatory?"
    context = "Alice and Bob work at Aurora Observatory."
    prompt = evidence_qa_prompt(question, context, answer_cardinality="set")
    assert question in prompt and context in prompt
    assert "Include all distinct supported answers" in prompt
    assert "return one concise answer" not in prompt


def test_generic_plan_runtime_uses_artifact_ontology(tmp_path):
    artifact = tmp_path / "geography.npz"
    np.savez(artifact, weights=np.array([[3.0]]), bias=np.zeros(1), idf=np.ones(1))
    metadata = {
        "vocabulary": {"located": 0},
        "classes": ["country_lookup"],
        "class_plans": {"country_lookup": [["LOCATED_IN", "out"]]},
    }
    artifact.with_suffix(".json").write_text(json.dumps(metadata), encoding="utf8")
    model = RelationPlanModel(artifact)
    assert model.predict("Where is the museum located?") == [
        ([("LOCATED_IN", "out")], 1.0)
    ]
    assert model.predict("Unknown vocabulary") == []
    metadata["class_plans"]["country_lookup"][0][1] = "sideways"
    artifact.with_suffix(".json").write_text(json.dumps(metadata), encoding="utf8")
    with pytest.raises(ValueError, match="invalid directed plan"):
        RelationPlanModel(artifact)


@pytest.mark.parametrize(
    "question",
    [
        "Where is the observatory located?",
        "Where is Aurora Observatory located?",
    ],
)
def test_documents_use_shared_semantic_retrieval_with_or_without_entity_matches(
    question,
):
    class FixedEmbedding(EmbeddingAdapter):
        query_calls = 0

        def embed_texts(self, texts):
            return EmbeddingResult(vectors=[[1.0, 0.0] for _ in texts], model="test")

        def embed_query(self, text):
            self.query_calls += 1
            return [1.0, 0.0]

    embedding = FixedEmbedding()
    config = OptimizedGraphRAGConfig()
    assert config.relation_plan_artifact is None
    pipeline = OptimizedGraphRAG(
        graph_store=InMemoryGraphStore(),
        vector_store=InMemoryVectorStore(),
        embedding_adapter=embedding,
        llm=None,
        config=config,
    )
    pipeline.index_documents(
        [
            {
                "id": "astronomy-1",
                "text": "Aurora Observatory is located in Chile. It studies the night sky.",
                "metadata": {"title": "Aurora Observatory"},
            }
        ]
    )
    result = pipeline.retrieve(question)
    assert pipeline.relation_planner is None
    assert embedding.query_calls == 1
    assert result.details["capsule_route_mode"] == "semantic_text"
    assert result.details["path_search_mode"] == "document_sources"
    assert not result.evidence_paths
    assert result.source_snippets
    assert "Chile" in result.context_text
    assert result.source_snippets[0].document_id == "astronomy-1"
    assert len(result.context_text) <= config.max_context_chars
